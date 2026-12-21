"""Transactional email API (Resend-style): single send, batch send, list, schedule, reschedule, cancel, resend.

Supports:
  * `cc`, `bcc`, `reply_to`, custom `headers`, `tags`
  * Base64 `attachments` (standard + inline `content_id`)
  * `template_id` rendering with `variables`
  * Future `scheduled_at` delivery + `PATCH /emails/{id}` reschedule + `POST /emails/{id}/cancel`
  * `POST /emails/batch` (up to 100 emails per request)
  * `GET /emails` (API-key-scoped list with pagination & filters)
  * `POST /emails/{id}/resend` (re-queue a copy of an existing email)
  * `Idempotency-Key` protection against duplicate sends
"""

import base64
import html as html_lib
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple, Union
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import async_session, get_db
from app.middleware.api_key_auth import APIKeyContext, require_scope
from app.models.models import Email, EmailEvent, EmailStatus, EmailTemplate, SuppressionList
from app.services import bulk_sender
from app.services import send_providers as sp
from app.services.domain_service import domain_of, verified_domain_for

router = APIRouter(prefix="/emails", tags=["Transactional Email API"])

TRANSACTIONAL_PRIORITY = 10
MAX_RECIPIENTS = 50
MAX_CC_BCC = 25
MAX_BATCH_SIZE = 100
MAX_ATTACHMENTS = 10
MAX_ATTACHMENT_TOTAL_BYTES = 5 * 1024 * 1024  # 5 MB decoded total per message
MAX_HEADERS = 20
MAX_TAGS = 20
_EMAIL_RE = re.compile(r"^[^@\s<>]+@[^@\s<>]+\.[^@\s<>]{2,}$")
_VAR_RE = re.compile(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}")
_TAG_RE = re.compile(r"<[^>]+>")


class EmailTag(BaseModel):
    name: str = Field(..., min_length=1, max_length=256)
    value: str = Field(..., min_length=1, max_length=256)


class EmailAttachment(BaseModel):
    filename: str = Field(..., min_length=1, max_length=255)
    content: str = Field(..., description="Base64-encoded file content")
    content_type: Optional[str] = Field("application/octet-stream", max_length=120)
    content_id: Optional[str] = Field(None, max_length=120, description="Optional CID for inline HTML images")


class SendEmailRequest(BaseModel):
    from_: str = Field(..., alias="from", description='"Name <you@yourdomain.com>" or "you@yourdomain.com"')
    to: Union[str, List[str]]
    cc: Optional[Union[str, List[str]]] = None
    bcc: Optional[Union[str, List[str]]] = None
    subject: Optional[str] = Field(None, max_length=512)
    html: Optional[str] = None
    text: Optional[str] = None
    template_id: Optional[UUID] = None
    reply_to: Optional[str] = None
    headers: Optional[Dict[str, str]] = None
    tags: Optional[List[EmailTag]] = None
    attachments: Optional[List[EmailAttachment]] = None
    scheduled_at: Optional[datetime] = Field(None, description="ISO 8601 timestamp for future delivery (UTC if naive)")
    variables: Dict[str, Any] = Field(default_factory=dict, description="Replaces {{name}} placeholders in subject, html and text")
    track_opens: bool = False   # off by default: OTP / reset mail should not be tracked
    track_clicks: bool = False

    model_config = {"populate_by_name": True}


class RescheduleEmailRequest(BaseModel):
    scheduled_at: datetime


def _split_from(value: str) -> Tuple[str, str]:
    value = value.strip()
    if "<" in value and value.endswith(">"):
        name, addr = value.rsplit("<", 1)
        return name.strip().strip('"'), addr.rstrip(">").strip()
    return "", value


def _normalize_addr_list(raw: Optional[Union[str, List[str]]], field_name: str, max_count: int) -> List[str]:
    if raw is None:
        return []
    items = [raw] if isinstance(raw, str) else list(raw)
    cleaned = [a.strip() for a in items if a and a.strip()]
    if len(cleaned) > max_count:
        raise HTTPException(status_code=422, detail=f"Too many addresses in '{field_name}' (max {max_count}).")
    for addr in cleaned:
        _, bare = _split_from(addr)
        if not _EMAIL_RE.match(bare):
            raise HTTPException(status_code=422, detail=f"Invalid address in '{field_name}': {addr}")
    return cleaned


def _to_naive_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def _validate_headers(headers: Optional[Dict[str, str]]) -> Optional[Dict[str, str]]:
    if not headers:
        return None
    if len(headers) > MAX_HEADERS:
        raise HTTPException(status_code=422, detail=f"Too many custom headers (max {MAX_HEADERS}).")
    clean: Dict[str, str] = {}
    for k, v in headers.items():
        ks, vs = str(k).strip(), str(v)
        if not ks or "\r" in ks or "\n" in ks or "\r" in vs or "\n" in vs or ":" in ks:
            raise HTTPException(status_code=422, detail=f"Invalid custom header name or value: {ks}")
        clean[ks] = vs
    return clean


def _validate_tags(tags: Optional[List[EmailTag]]) -> Optional[List[Dict[str, str]]]:
    if not tags:
        return None
    if len(tags) > MAX_TAGS:
        raise HTTPException(status_code=422, detail=f"Too many tags (max {MAX_TAGS}).")
    return [{"name": t.name.strip(), "value": t.value.strip()} for t in tags]


def _validate_attachments(attachments: Optional[List[EmailAttachment]]) -> Optional[List[Dict[str, Any]]]:
    if not attachments:
        return None
    if len(attachments) > MAX_ATTACHMENTS:
        raise HTTPException(status_code=422, detail=f"Too many attachments (max {MAX_ATTACHMENTS}).")
    total_bytes = 0
    out: List[Dict[str, Any]] = []
    for att in attachments:
        try:
            raw = base64.b64decode(att.content, validate=True)
        except Exception:
            raise HTTPException(status_code=422, detail=f"Attachment '{att.filename}' has invalid base64 content.")
        total_bytes += len(raw)
        if total_bytes > MAX_ATTACHMENT_TOTAL_BYTES:
            raise HTTPException(status_code=422, detail="Total attachment size exceeds 5 MB limit.")
        out.append({
            "filename": att.filename.strip(),
            "content": att.content,
            "content_type": (att.content_type or "application/octet-stream").strip(),
            "content_id": att.content_id.strip() if att.content_id else None,
        })
    return out


def _render(template: str, variables: Dict[str, Any], escape: bool) -> str:
    def sub(m):
        val = variables.get(m.group(1))
        if val is None:
            return m.group(0)
        return html_lib.escape(str(val)) if escape else str(val)

    return _VAR_RE.sub(sub, template)


def _display_status(e: Email) -> str:
    if e.cancelled_at is not None or e.failure_code == "CANCELLED":
        return "CANCELLED"
    if e.status == EmailStatus.QUEUED and e.scheduled_at and e.scheduled_at > datetime.utcnow():
        return "SCHEDULED"
    return e.status.value


def _present(e: Email) -> Dict[str, Any]:
    return {
        "id": str(e.id),
        "status": _display_status(e),
        "to": e.to_email,
        "from": e.from_email,
        "cc": e.cc_emails or [],
        "bcc": e.bcc_emails or [],
        "reply_to": e.reply_to,
        "subject": e.subject,
        "category": e.category,
        "tags": e.tags or [],
        "has_attachments": bool(e.attachments_json),
        "template_id": str(e.template_id) if e.template_id else None,
        "scheduled_at": e.scheduled_at.isoformat() if e.scheduled_at else None,
        "created_at": e.created_at.isoformat() if e.created_at else None,
        "sent_at": e.sent_at.isoformat() if e.sent_at else None,
        "cancelled_at": e.cancelled_at.isoformat() if e.cancelled_at else None,
        "attempts": e.attempt_count,
        "error": e.failure_message,
        "error_code": e.failure_code,
        "opens": e.open_count or 0,
        "clicks": e.click_count or 0,
    }


async def _enforce_monthly_limit(db: AsyncSession, workspace_id, adding: int) -> None:
    """Plan quota: monthly email sends for the workspace's organization (all mail, API and campaigns)."""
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


async def _prepare_email_rows(
    db: AsyncSession,
    workspace_id: UUID,
    payload: SendEmailRequest,
    idempotency_key: Optional[str],
    now: datetime,
) -> Tuple[List[Email], bool, bool]:
    """Validate & build Email rows for one SendEmailRequest. Returns (rows, idempotent_replay, is_future_scheduled)."""
    settings = get_settings()
    recipients = [payload.to] if isinstance(payload.to, str) else list(payload.to)
    recipients = [r.strip() for r in recipients if r and r.strip()]
    if not recipients or len(recipients) > MAX_RECIPIENTS:
        raise HTTPException(status_code=422, detail=f"Provide between 1 and {MAX_RECIPIENTS} recipients in 'to'.")
    bad = [r for r in recipients if not _EMAIL_RE.match(r)]
    if bad:
        raise HTTPException(status_code=422, detail=f"Invalid recipient address: {bad[0]}")

    cc_list = _normalize_addr_list(payload.cc, "cc", MAX_CC_BCC)
    bcc_list = _normalize_addr_list(payload.bcc, "bcc", MAX_CC_BCC)
    if payload.reply_to:
        _, rt_bare = _split_from(payload.reply_to)
        if not _EMAIL_RE.match(rt_bare):
            raise HTTPException(status_code=422, detail="Invalid 'reply_to' address.")
    headers_clean = _validate_headers(payload.headers)
    tags_clean = _validate_tags(payload.tags)
    attachments_clean = _validate_attachments(payload.attachments)

    subject_raw = payload.subject
    html_raw = payload.html
    text_raw = payload.text
    if payload.template_id:
        tmpl = (await db.execute(
            select(EmailTemplate).where(
                EmailTemplate.id == payload.template_id,
                (EmailTemplate.workspace_id == workspace_id) | (EmailTemplate.is_system.is_(True)),
            )
        )).scalar_one_or_none()
        if not tmpl:
            raise HTTPException(status_code=404, detail="Template not found in this workspace.")
        subject_raw = subject_raw or tmpl.subject
        if not html_raw and not text_raw:
            text_raw = tmpl.body

    if not subject_raw or not subject_raw.strip():
        raise HTTPException(status_code=422, detail="Provide 'subject' (or a template_id with a subject).")
    if not (html_raw or text_raw):
        raise HTTPException(status_code=422, detail="Provide 'html' and/or 'text' (or a template_id).")

    from_name, from_addr = _split_from(payload.from_)
    if not _EMAIL_RE.match(from_addr):
        raise HTTPException(status_code=422, detail="Invalid 'from' address.")

    if settings.mail_require_verified_domain and not sp.is_development_mode():
        if not await verified_domain_for(db, workspace_id, from_addr):
            raise HTTPException(status_code=403, detail=f"The domain '{domain_of(from_addr)}' is not verified for this workspace. "
                                                        "Add it under Domains and publish the DNS records first.")

    keys = [f"api:{workspace_id}:{idempotency_key}:{i}" if idempotency_key else None for i in range(len(recipients))]
    if idempotency_key:
        found = (await db.execute(select(Email).where(Email.idempotency_key.in_([k for k in keys if k])))).scalars().all()
        if found:
            by_key = {e.idempotency_key: e for e in found}
            if len(by_key) == len(recipients):
                return [by_key[k] for k in keys], True, False

    suppressed = {a for (a,) in (await db.execute(select(SuppressionList.email).where(
        SuppressionList.workspace_id == workspace_id, SuppressionList.email.in_([r.lower() for r in recipients]))))}

    sched_dt = _to_naive_utc(payload.scheduled_at)
    is_future = bool(sched_dt and sched_dt > now)
    effective_sched = sched_dt if is_future else now

    subject = _render(subject_raw, payload.variables, escape=False)
    html_body = _render(html_raw, payload.variables, escape=True) if html_raw else None
    text_body = _render(text_raw, payload.variables, escape=False) if text_raw else re.sub(r"\s+", " ", html_lib.unescape(_TAG_RE.sub(" ", html_body or ""))).strip()

    rows: List[Email] = []
    for rcpt, key in zip(recipients, keys):
        is_supp = rcpt.lower() in suppressed
        rows.append(Email(
            workspace_id=workspace_id,
            to_email=rcpt,
            from_email=from_addr,
            from_name=from_name or None,
            reply_to=payload.reply_to,
            cc_emails=cc_list or None,
            bcc_emails=bcc_list or None,
            custom_headers=headers_clean,
            tags=tags_clean,
            attachments_json=attachments_clean,
            template_id=payload.template_id,
            subject=subject,
            body=text_body,
            body_html=html_body,
            category="transactional",
            priority=TRANSACTIONAL_PRIORITY,
            track_opens=payload.track_opens and bool(html_body),
            track_clicks=payload.track_clicks and bool(html_body),
            status=EmailStatus.FAILED if is_supp else EmailStatus.QUEUED,
            idempotency_key=key,
            scheduled_at=effective_sched,
            queued_at=now,
            failed_at=now if is_supp else None,
            failure_code="SUPPRESSED" if is_supp else None,
            failure_message="Recipient is on the suppression list (previous bounce, complaint or unsubscribe)." if is_supp else None,
        ))
    return rows, False, is_future


@router.get("", response_model=List[dict])
async def list_emails(
    status_filter: Optional[str] = Query(None, alias="status"),
    category: Optional[str] = None,
    tag: Optional[str] = Query(None, description="Filter by tag name or name:value"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    ctx: APIKeyContext = Depends(require_scope("emails:read")),
    db: AsyncSession = Depends(get_db),
):
    """List emails for the authenticated API key's workspace."""
    stmt = select(Email).where(Email.workspace_id == ctx.workspace_id)
    if category:
        stmt = stmt.where(Email.category == category)
    if status_filter:
        sf = status_filter.upper()
        now = datetime.utcnow()
        if sf == "CANCELLED":
            stmt = stmt.where((Email.cancelled_at.is_not(None)) | (Email.failure_code == "CANCELLED"))
        elif sf == "SCHEDULED":
            stmt = stmt.where(Email.status == EmailStatus.QUEUED, Email.scheduled_at > now)
        else:
            try:
                stmt = stmt.where(Email.status == EmailStatus(sf))
            except ValueError:
                raise HTTPException(status_code=422, detail="Unknown status filter.")
    rows = (await db.execute(stmt.order_by(Email.created_at.desc()).limit(limit).offset(offset))).scalars().all()
    if tag:
        want_name, _, want_val = tag.partition(":")
        rows = [
            e for e in rows
            if any(
                t.get("name") == want_name and (not want_val or t.get("value") == want_val)
                for t in (e.tags or [])
            )
        ]
    return [_present(e) for e in rows]


@router.post("", response_model=dict, status_code=status.HTTP_202_ACCEPTED)
async def send_email(
    payload: SendEmailRequest,
    background: BackgroundTasks,
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
    ctx: APIKeyContext = Depends(require_scope("emails:send")),
    db: AsyncSession = Depends(get_db),
):
    now = datetime.utcnow()
    recipients_count = 1 if isinstance(payload.to, str) else len([r for r in payload.to if r and r.strip()])
    await _enforce_monthly_limit(db, ctx.workspace_id, max(1, recipients_count))

    rows, replayed, is_future = await _prepare_email_rows(db, ctx.workspace_id, payload, idempotency_key, now)
    if replayed:
        return {"id": str(rows[0].id), "ids": [str(e.id) for e in rows], "status": "queued", "idempotent_replay": True}

    db.add_all(rows)
    await db.commit()

    to_send = [e.id for e in rows if e.status == EmailStatus.QUEUED]
    if to_send and not is_future:
        background.add_task(bulk_sender.send_now, async_session, to_send)

    resp_status = "scheduled" if (to_send and is_future) else ("queued" if to_send else "suppressed")
    out: Dict[str, Any] = {
        "id": str(rows[0].id),
        "ids": [str(e.id) for e in rows],
        "status": resp_status,
        "suppressed": [e.to_email for e in rows if e.status == EmailStatus.FAILED],
    }
    if is_future and rows[0].scheduled_at:
        out["scheduled_at"] = rows[0].scheduled_at.isoformat()
    return out


@router.post("/batch", response_model=dict, status_code=status.HTTP_202_ACCEPTED)
async def send_batch_emails(
    payloads: List[SendEmailRequest],
    background: BackgroundTasks,
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
    ctx: APIKeyContext = Depends(require_scope("emails:send")),
    db: AsyncSession = Depends(get_db),
):
    """Send up to 100 emails in a single API call (Resend-style batch endpoint)."""
    if not payloads or len(payloads) > MAX_BATCH_SIZE:
        raise HTTPException(status_code=422, detail=f"Provide between 1 and {MAX_BATCH_SIZE} emails in batch.")

    total_recipients = sum(1 if isinstance(p.to, str) else len([r for r in p.to if r and r.strip()]) for p in payloads)
    await _enforce_monthly_limit(db, ctx.workspace_id, max(1, total_recipients))

    now = datetime.utcnow()
    all_rows: List[Email] = []
    immediate_ids: List[UUID] = []
    results: List[Dict[str, Any]] = []

    for idx, p in enumerate(payloads):
        item_key = f"{idempotency_key}:{idx}" if idempotency_key else None
        rows, replayed, is_future = await _prepare_email_rows(db, ctx.workspace_id, p, item_key, now)
        if not replayed:
            all_rows.extend(rows)
            for e in rows:
                if e.status == EmailStatus.QUEUED and not is_future:
                    immediate_ids.append(e.id)
        results.append({
            "id": str(rows[0].id),
            "ids": [str(e.id) for e in rows],
            "status": "scheduled" if is_future else ("queued" if any(e.status == EmailStatus.QUEUED for e in rows) else "suppressed"),
            "idempotent_replay": replayed,
        })

    if all_rows:
        db.add_all(all_rows)
        await db.commit()
    if immediate_ids:
        background.add_task(bulk_sender.send_now, async_session, immediate_ids)

    return {"data": results, "count": len(results)}


@router.get("/{email_id}", response_model=dict)
async def get_email(email_id: UUID, ctx: APIKeyContext = Depends(require_scope("emails:read")), db: AsyncSession = Depends(get_db)):
    e = (await db.execute(select(Email).where(Email.id == email_id, Email.workspace_id == ctx.workspace_id))).scalar_one_or_none()
    if not e:
        raise HTTPException(status_code=404, detail="Email not found")
    return _present(e)


@router.patch("/{email_id}", response_model=dict)
async def reschedule_email(
    email_id: UUID,
    body: RescheduleEmailRequest,
    ctx: APIKeyContext = Depends(require_scope("emails:send")),
    db: AsyncSession = Depends(get_db),
):
    """Reschedule a queued/scheduled email before it starts sending."""
    e = (await db.execute(select(Email).where(Email.id == email_id, Email.workspace_id == ctx.workspace_id))).scalar_one_or_none()
    if not e:
        raise HTTPException(status_code=404, detail="Email not found")
    if e.status != EmailStatus.QUEUED:
        raise HTTPException(status_code=409, detail=f"Cannot reschedule email in status '{_display_status(e)}'.")
    e.scheduled_at = _to_naive_utc(body.scheduled_at)
    await db.commit()
    return _present(e)


@router.post("/{email_id}/cancel", response_model=dict)
async def cancel_email(
    email_id: UUID,
    ctx: APIKeyContext = Depends(require_scope("emails:send")),
    db: AsyncSession = Depends(get_db),
):
    """Cancel a queued or scheduled email before it is sent."""
    e = (await db.execute(select(Email).where(Email.id == email_id, Email.workspace_id == ctx.workspace_id))).scalar_one_or_none()
    if not e:
        raise HTTPException(status_code=404, detail="Email not found")
    if e.status != EmailStatus.QUEUED:
        raise HTTPException(status_code=409, detail=f"Cannot cancel email in status '{_display_status(e)}'.")
    now = datetime.utcnow()
    e.status = EmailStatus.FAILED
    e.failed_at = now
    e.cancelled_at = now
    e.failure_code = "CANCELLED"
    e.failure_message = "Cancelled via API before sending."
    await db.commit()
    return _present(e)


@router.post("/{email_id}/resend", response_model=dict, status_code=status.HTTP_202_ACCEPTED)
async def resend_email(
    email_id: UUID,
    background: BackgroundTasks,
    ctx: APIKeyContext = Depends(require_scope("emails:send")),
    db: AsyncSession = Depends(get_db),
):
    """Queue a fresh copy of a previously sent, failed, bounced, or cancelled email."""
    orig = (await db.execute(select(Email).where(Email.id == email_id, Email.workspace_id == ctx.workspace_id))).scalar_one_or_none()
    if not orig:
        raise HTTPException(status_code=404, detail="Email not found")
    await _enforce_monthly_limit(db, ctx.workspace_id, 1)
    now = datetime.utcnow()
    copy = Email(
        workspace_id=orig.workspace_id,
        to_email=orig.to_email,
        from_email=orig.from_email,
        from_name=orig.from_name,
        reply_to=orig.reply_to,
        cc_emails=orig.cc_emails,
        bcc_emails=orig.bcc_emails,
        custom_headers=orig.custom_headers,
        tags=orig.tags,
        attachments_json=orig.attachments_json,
        template_id=orig.template_id,
        subject=orig.subject,
        body=orig.body,
        body_html=orig.body_html,
        category=orig.category or "transactional",
        priority=TRANSACTIONAL_PRIORITY,
        track_opens=orig.track_opens,
        track_clicks=orig.track_clicks,
        status=EmailStatus.QUEUED,
        scheduled_at=now,
        queued_at=now,
    )
    db.add(copy)
    await db.commit()
    background.add_task(bulk_sender.send_now, async_session, [copy.id])
    return {"id": str(copy.id), "resend_of": str(orig.id), "status": "queued"}


@router.get("/{email_id}/events", response_model=List[dict])
async def get_email_events(email_id: UUID, ctx: APIKeyContext = Depends(require_scope("emails:read")), db: AsyncSession = Depends(get_db)):
    """Timeline for one email: sent, delivered, bounced, complained, opened, clicked."""
    e = (await db.execute(select(Email.id).where(Email.id == email_id, Email.workspace_id == ctx.workspace_id))).scalar_one_or_none()
    if not e:
        raise HTTPException(status_code=404, detail="Email not found")
    rows = (await db.execute(select(EmailEvent).where(EmailEvent.email_id == email_id, EmailEvent.workspace_id == ctx.workspace_id)
                             .order_by(EmailEvent.created_at.asc()))).scalars().all()
    return [{"id": str(r.id), "type": r.type, "created_at": r.created_at.isoformat(), "data": r.data} for r in rows]
