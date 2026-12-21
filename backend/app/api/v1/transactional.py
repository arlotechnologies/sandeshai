"""Transactional email API (Resend-style): POST /emails with an API key.

For one-to-one mail triggered by a user action: sign-in links, OTP codes, password resets, receipts.
Queued with top priority and sent immediately, ahead of any bulk campaign mail.
"""

import html as html_lib
import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Union
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import async_session, get_db
from app.middleware.api_key_auth import APIKeyContext, require_scope
from app.models.models import Email, EmailEvent, EmailStatus, SuppressionList
from app.services import bulk_sender
from app.services import send_providers as sp
from app.services.domain_service import domain_of, verified_domain_for

router = APIRouter(prefix="/emails", tags=["Transactional Email API"])

TRANSACTIONAL_PRIORITY = 10
MAX_RECIPIENTS = 50
_EMAIL_RE = re.compile(r"^[^@\s<>]+@[^@\s<>]+\.[^@\s<>]{2,}$")
_VAR_RE = re.compile(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}")
_TAG_RE = re.compile(r"<[^>]+>")


class SendEmailRequest(BaseModel):
    from_: str = Field(..., alias="from", description='"Name <you@yourdomain.com>" or "you@yourdomain.com"')
    to: Union[str, List[str]]
    subject: str = Field(..., min_length=1, max_length=512)
    html: Optional[str] = None
    text: Optional[str] = None
    reply_to: Optional[str] = None
    variables: Dict[str, Any] = Field(default_factory=dict, description="Replaces {{name}} placeholders in subject, html and text")
    track_opens: bool = False   # off by default: OTP / reset mail should not be tracked
    track_clicks: bool = False

    model_config = {"populate_by_name": True}


def _split_from(value: str):
    value = value.strip()
    if "<" in value and value.endswith(">"):
        name, addr = value.rsplit("<", 1)
        return name.strip().strip('"'), addr.rstrip(">").strip()
    return "", value


def _render(template: str, variables: Dict[str, Any], escape: bool) -> str:
    def sub(m):
        val = variables.get(m.group(1))
        if val is None:
            return m.group(0)
        return html_lib.escape(str(val)) if escape else str(val)

    return _VAR_RE.sub(sub, template)


def _present(e: Email) -> Dict[str, Any]:
    return {
        "id": str(e.id), "status": e.status.value, "to": e.to_email, "from": e.from_email, "subject": e.subject,
        "category": e.category, "created_at": e.created_at.isoformat() if e.created_at else None,
        "sent_at": e.sent_at.isoformat() if e.sent_at else None, "attempts": e.attempt_count,
        "error": e.failure_message, "error_code": e.failure_code,
        "opens": e.open_count or 0, "clicks": e.click_count or 0,
    }


async def _enforce_monthly_limit(db: AsyncSession, workspace_id, adding: int) -> None:
    """Plan quota: monthly email sends for the workspace's organization (all mail, API and campaigns)."""
    from sqlalchemy import func
    from app.models.models import Workspace
    from app.services.entitlement_service import EntitlementService

    org_id = (await db.execute(select(Workspace.organization_id).where(Workspace.id == workspace_id))).scalar_one_or_none()
    if org_id is None:
        return
    month_start = datetime.utcnow().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    used = (await db.execute(
        select(func.count(Email.id)).join(Workspace, Workspace.id == Email.workspace_id)
        .where(Workspace.organization_id == org_id, Email.created_at >= month_start, Email.status != EmailStatus.FAILED))).scalar() or 0
    allowed, _, limit = await EntitlementService.check_limit(db, org_id, "monthly_email_sends", used + adding - 1)
    if not allowed:
        raise HTTPException(status_code=429, detail=f"Monthly email limit reached ({used}/{limit}). Upgrade your plan to send more.")


@router.post("", response_model=dict, status_code=status.HTTP_202_ACCEPTED)
async def send_email(
    payload: SendEmailRequest,
    background: BackgroundTasks,
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
    ctx: APIKeyContext = Depends(require_scope("emails:send")),
    db: AsyncSession = Depends(get_db),
):
    settings = get_settings()
    recipients = [payload.to] if isinstance(payload.to, str) else list(payload.to)
    recipients = [r.strip() for r in recipients if r and r.strip()]
    if not recipients or len(recipients) > MAX_RECIPIENTS:
        raise HTTPException(status_code=422, detail=f"Provide between 1 and {MAX_RECIPIENTS} recipients in 'to'.")
    bad = [r for r in recipients if not _EMAIL_RE.match(r)]
    if bad:
        raise HTTPException(status_code=422, detail=f"Invalid recipient address: {bad[0]}")
    if not (payload.html or payload.text):
        raise HTTPException(status_code=422, detail="Provide 'html' and/or 'text'.")

    from_name, from_addr = _split_from(payload.from_)
    if not _EMAIL_RE.match(from_addr):
        raise HTTPException(status_code=422, detail="Invalid 'from' address.")

    # Only domains the customer proved they own may send. In development mail never leaves the machine (Mailpit).
    if settings.mail_require_verified_domain and not sp.is_development_mode():
        if not await verified_domain_for(db, ctx.workspace_id, from_addr):
            raise HTTPException(status_code=403, detail=f"The domain '{domain_of(from_addr)}' is not verified for this workspace. "
                                                        "Add it under Domains and publish the DNS records first.")

    await _enforce_monthly_limit(db, ctx.workspace_id, len(recipients))

    keys = [f"api:{ctx.workspace_id}:{idempotency_key}:{i}" if idempotency_key else None for i in range(len(recipients))]
    if idempotency_key:  # a retried request must not send twice
        found = (await db.execute(select(Email).where(Email.idempotency_key.in_([k for k in keys if k])))).scalars().all()
        if found:
            by_key = {e.idempotency_key: e for e in found}
            if len(by_key) == len(recipients):
                return {"id": str(by_key[keys[0]].id), "ids": [str(by_key[k].id) for k in keys], "status": "queued", "idempotent_replay": True}

    suppressed = {a for (a,) in (await db.execute(select(SuppressionList.email).where(
        SuppressionList.workspace_id == ctx.workspace_id, SuppressionList.email.in_([r.lower() for r in recipients]))))}

    now = datetime.utcnow()
    subject = _render(payload.subject, payload.variables, escape=False)
    html_body = _render(payload.html, payload.variables, escape=True) if payload.html else None
    text_body = _render(payload.text, payload.variables, escape=False) if payload.text else re.sub(r"\s+", " ", html_lib.unescape(_TAG_RE.sub(" ", html_body or ""))).strip()

    rows: List[Email] = []
    for rcpt, key in zip(recipients, keys):
        is_supp = rcpt.lower() in suppressed
        rows.append(Email(
            workspace_id=ctx.workspace_id, to_email=rcpt, from_email=from_addr, from_name=from_name or None, reply_to=payload.reply_to,
            subject=subject, body=text_body, body_html=html_body, category="transactional", priority=TRANSACTIONAL_PRIORITY,
            track_opens=payload.track_opens and bool(html_body), track_clicks=payload.track_clicks and bool(html_body),
            status=EmailStatus.FAILED if is_supp else EmailStatus.QUEUED, idempotency_key=key, scheduled_at=now, queued_at=now,
            failed_at=now if is_supp else None, failure_code="SUPPRESSED" if is_supp else None,
            failure_message="Recipient is on the suppression list (previous bounce, complaint or unsubscribe)." if is_supp else None,
        ))
    db.add_all(rows)
    await db.commit()

    to_send = [e.id for e in rows if e.status == EmailStatus.QUEUED]
    if to_send:
        background.add_task(bulk_sender.send_now, async_session, to_send)  # immediate; the regular cycle is the safety net
    return {"id": str(rows[0].id), "ids": [str(e.id) for e in rows], "status": "queued" if to_send else "suppressed",
            "suppressed": [e.to_email for e in rows if e.status == EmailStatus.FAILED]}


@router.get("/{email_id}", response_model=dict)
async def get_email(email_id: UUID, ctx: APIKeyContext = Depends(require_scope("emails:read")), db: AsyncSession = Depends(get_db)):
    e = (await db.execute(select(Email).where(Email.id == email_id, Email.workspace_id == ctx.workspace_id))).scalar_one_or_none()
    if not e:
        raise HTTPException(status_code=404, detail="Email not found")
    return _present(e)


@router.get("/{email_id}/events", response_model=List[dict])
async def get_email_events(email_id: UUID, ctx: APIKeyContext = Depends(require_scope("emails:read")), db: AsyncSession = Depends(get_db)):
    """Timeline for one email: sent, delivered, bounced, complained, opened, clicked."""
    e = (await db.execute(select(Email.id).where(Email.id == email_id, Email.workspace_id == ctx.workspace_id))).scalar_one_or_none()
    if not e:
        raise HTTPException(status_code=404, detail="Email not found")
    rows = (await db.execute(select(EmailEvent).where(EmailEvent.email_id == email_id, EmailEvent.workspace_id == ctx.workspace_id)
                             .order_by(EmailEvent.created_at.asc()))).scalars().all()
    return [{"id": str(r.id), "type": r.type, "created_at": r.created_at.isoformat(), "data": r.data} for r in rows]
