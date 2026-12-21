"""Broadcast Engine — Resend-style one-off mass email blasts to Audiences or Smart Lists.

Reuses the durable `emails` queue and `bulk_sender`, honoring suppressions, contact-level unsubscribes,
DKIM domain verification, template variables, tags, open/click tracking, and RFC 8058 one-click unsubscribe.
"""

import html as html_lib
import logging
import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.models import (
    AudienceContact,
    Broadcast,
    Email,
    EmailStatus,
    EmailTemplate,
    Lead,
    SmartList,
    SuppressionList,
)
from app.utils.unsubscribe import generate_unsubscribe_token

logger = logging.getLogger(__name__)

_VAR_RE = re.compile(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}")
_TAG_RE = re.compile(r"<[^>]+>")
BROADCAST_PRIORITY = 2  # above cold campaign bulk (0), below transactional OTPs (10)
BROADCAST_CHUNK = 1000


def _public_unsub_base() -> str:
    s = get_settings()
    base = (s.public_api_url or s.backend_url or s.app_url).rstrip("/")
    if base.endswith("/api/v1"):
        base = base[: -len("/api/v1")]
    return base


def _render(text: str, vars_map: Dict[str, Any], escape_html: bool) -> str:
    def sub(m):
        val = vars_map.get(m.group(1))
        if val is None:
            return ""
        return html_lib.escape(str(val)) if escape_html else str(val)

    return _VAR_RE.sub(sub, text or "")


def _html_to_text(html_body: str) -> str:
    return re.sub(r"\s+", " ", html_lib.unescape(_TAG_RE.sub(" ", html_body or ""))).strip()


async def _resolve_recipients(db: AsyncSession, broadcast: Broadcast) -> Tuple[List[Dict[str, Any]], int]:
    """Return (recipients, pre_unsubscribed_count) from the broadcast's Audience or SmartList."""
    recipients: List[Dict[str, Any]] = []
    seen = set()
    pre_unsub = 0

    if broadcast.audience_id:
        rows = (
            await db.execute(
                select(AudienceContact).where(
                    AudienceContact.audience_id == broadcast.audience_id,
                    AudienceContact.workspace_id == broadcast.workspace_id,
                )
            )
        ).scalars().all()
        for c in rows:
            norm = (c.email or "").strip().lower()
            if not norm or norm in seen:
                continue
            seen.add(norm)
            if c.unsubscribed:
                pre_unsub += 1
                continue
            props = dict(c.properties or {})
            recipients.append({
                "email": norm,
                "lead_id": None,
                "vars": {
                    "email": norm,
                    "first_name": c.first_name or "there",
                    "last_name": c.last_name or "",
                    "full_name": f"{c.first_name or ''} {c.last_name or ''}".strip() or c.first_name or "there",
                    **props,
                },
            })

    if broadcast.smart_list_id:
        sl = (
            await db.execute(
                select(SmartList).where(
                    SmartList.id == broadcast.smart_list_id,
                    SmartList.workspace_id == broadcast.workspace_id,
                )
            )
        ).scalar_one_or_none()
        if sl:
            rules = sl.rules or {}
            stmt = select(Lead).where(Lead.workspace_id == broadcast.workspace_id)
            if rules.get("min_fit_score") is not None:
                stmt = stmt.where(Lead.ai_score >= int(rules["min_fit_score"]))
            if rules.get("status"):
                stmt = stmt.where(Lead.status == str(rules["status"]).upper())
            for lead in (await db.execute(stmt)).scalars().all():
                norm = (lead.email or "").strip().lower()
                if not norm or norm in seen:
                    continue
                seen.add(norm)
                status_val = lead.status.value if hasattr(lead.status, "value") else str(lead.status)
                if status_val == "UNSUBSCRIBED":
                    pre_unsub += 1
                    continue
                recipients.append({
                    "email": norm,
                    "lead_id": lead.id,
                    "vars": {
                        "email": norm,
                        "first_name": lead.first_name or "there",
                        "last_name": lead.last_name or "",
                        "full_name": lead.full_name or lead.first_name or "there",
                        "job_title": lead.job_title or "",
                    },
                })

    return recipients, pre_unsub


async def enqueue_broadcast(db: AsyncSession, broadcast: Broadcast, now: Optional[datetime] = None) -> Dict[str, int]:
    """Expand a Broadcast into durable QUEUED Email rows in chunks. Idempotent per (broadcast, recipient)."""
    now = now or datetime.utcnow()
    if broadcast.status not in ("DRAFT", "SCHEDULED"):
        return {"queued": 0, "suppressed": 0, "skipped": 1}

    subject_tpl = broadcast.subject
    html_tpl = broadcast.body_html
    text_tpl = broadcast.body_text
    if broadcast.template_id and not (html_tpl or text_tpl):
        tmpl = (
            await db.execute(select(EmailTemplate).where(EmailTemplate.id == broadcast.template_id))
        ).scalar_one_or_none()
        if tmpl:
            subject_tpl = subject_tpl or tmpl.subject
            text_tpl = text_tpl or tmpl.body

    if not (html_tpl or text_tpl):
        raise ValueError("Broadcast requires html or text content (or a valid template_id).")

    recipients, pre_unsub = await _resolve_recipients(db, broadcast)
    emails_lower = [r["email"] for r in recipients]

    suppressed = set()
    if emails_lower:
        for i in range(0, len(emails_lower), BROADCAST_CHUNK):
            chunk = emails_lower[i : i + BROADCAST_CHUNK]
            suppressed.update(
                a
                for (a,) in (
                    await db.execute(
                        select(SuppressionList.email).where(
                            SuppressionList.workspace_id == broadcast.workspace_id,
                            SuppressionList.email.in_(chunk),
                        )
                    )
                ).all()
            )

    existing_keys = set()
    for i in range(0, len(recipients), BROADCAST_CHUNK):
        keys = [f"bc:{broadcast.id}:{r['email']}" for r in recipients[i : i + BROADCAST_CHUNK]]
        if keys:
            existing_keys.update(
                k
                for (k,) in (
                    await db.execute(select(Email.idempotency_key).where(Email.idempotency_key.in_(keys)))
                ).all()
            )

    unsub_base = _public_unsub_base()
    queued = 0
    suppressed_count = pre_unsub
    batch: List[Email] = []

    for r in recipients:
        addr = r["email"]
        if addr in suppressed:
            suppressed_count += 1
            continue
        idem_key = f"bc:{broadcast.id}:{addr}"
        if idem_key in existing_keys:
            continue
        existing_keys.add(idem_key)

        token_lead_id = str(r["lead_id"] or broadcast.id)
        unsub_token = generate_unsubscribe_token(
            workspace_id=str(broadcast.workspace_id),
            lead_id=token_lead_id,
            email=addr,
        )
        unsub_url = f"{unsub_base}/unsubscribe/{unsub_token}"
        vmap = {**r["vars"], "unsubscribe_url": unsub_url}

        subj = _render(subject_tpl, vmap, escape_html=False)
        html_body = _render(html_tpl, vmap, escape_html=True) if html_tpl else None
        text_body = _render(text_tpl, vmap, escape_html=False) if text_tpl else _html_to_text(html_body or "")
        if unsub_url not in (text_body or ""):
            text_body = f"{text_body}\n\n---\nUnsubscribe: {unsub_url}"

        batch.append(
            Email(
                workspace_id=broadcast.workspace_id,
                lead_id=r["lead_id"],
                broadcast_id=broadcast.id,
                template_id=broadcast.template_id,
                from_email=broadcast.from_email,
                from_name=broadcast.from_name,
                reply_to=broadcast.reply_to,
                to_email=addr,
                subject=subj,
                body=text_body,
                body_html=html_body,
                category="broadcast",
                priority=BROADCAST_PRIORITY,
                track_opens=bool(broadcast.track_opens and html_body),
                track_clicks=bool(broadcast.track_clicks and html_body),
                tags=broadcast.tags,
                unsubscribe_url=unsub_url,
                status=EmailStatus.QUEUED,
                idempotency_key=idem_key,
                scheduled_at=now,
                queued_at=now,
            )
        )
        queued += 1
        if len(batch) >= BROADCAST_CHUNK:
            db.add_all(batch)
            await db.flush()
            batch.clear()

    if batch:
        db.add_all(batch)

    broadcast.total_recipients = len(recipients) + pre_unsub
    broadcast.queued_count = queued
    broadcast.suppressed_count = suppressed_count
    broadcast.status = "SENDING" if queued > 0 else "SENT"
    broadcast.sent_at = now
    await db.commit()
    return {"queued": queued, "suppressed": suppressed_count, "total": broadcast.total_recipients}


async def process_due_broadcasts(db: AsyncSession, now: Optional[datetime] = None) -> Dict[str, int]:
    """Dispatch scheduled broadcasts whose `scheduled_at <= now` and finalize completed SENDING broadcasts."""
    now = now or datetime.utcnow()
    totals = {"dispatched": 0, "queued": 0, "suppressed": 0, "completed": 0, "errors": 0}

    due = (
        await db.execute(
            select(Broadcast).where(Broadcast.status == "SCHEDULED", Broadcast.scheduled_at <= now)
        )
    ).scalars().all()

    for b in due:
        try:
            res = await enqueue_broadcast(db, b, now=now)
            totals["dispatched"] += 1
            totals["queued"] += res.get("queued", 0)
            totals["suppressed"] += res.get("suppressed", 0)
        except Exception:
            await db.rollback()
            logger.exception(f"[Broadcast] Failed to dispatch scheduled broadcast {b.id}")
            totals["errors"] += 1

    # Finalize broadcasts where zero emails remain in QUEUED/SENDING
    sending = (await db.execute(select(Broadcast).where(Broadcast.status == "SENDING"))).scalars().all()
    for b in sending:
        remaining = (
            await db.execute(
                select(func.count(Email.id)).where(
                    Email.broadcast_id == b.id,
                    Email.status.in_([EmailStatus.QUEUED, EmailStatus.SENDING]),
                )
            )
        ).scalar() or 0
        if remaining == 0:
            b.status = "SENT"
            totals["completed"] += 1
    if totals["completed"]:
        await db.commit()

    return totals
