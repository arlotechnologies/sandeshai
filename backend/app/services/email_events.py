"""Email events: the delivery/engagement log, customer webhook fan-out with retries, and bounce/complaint handling.

record_events() writes into the caller's transaction (so an event exists iff the state change committed).
dispatch_webhooks() is the outbox worker: it delivers queued webhook rows, retrying with exponential backoff.
"""

import asyncio
import logging
import uuid
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from sqlalchemy import insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.models import Email, EmailEvent, EmailStatus, SuppressionList, WebhookDelivery, WebhookEndpoint

logger = logging.getLogger(__name__)

DELIVERING = "DELIVERING"
STALE_DELIVERY_SECONDS = 600
WEBHOOK_CONCURRENCY = 10


def _matches(subscribed: Optional[list], event_type: str) -> bool:
    for pattern in subscribed or []:
        if pattern == "*" or pattern == event_type or (pattern.endswith(".*") and event_type.startswith(pattern[:-1])):
            return True
    return False


def event_data(e: Email, **extra: Any) -> Dict[str, Any]:
    data: Dict[str, Any] = {"email_id": str(e.id), "to": e.to_email, "from": e.from_email, "subject": e.subject, "category": e.category}
    if e.tags:
        data["tags"] = e.tags
    if e.broadcast_id:
        data["broadcast_id"] = str(e.broadcast_id)
    data.update({k: v for k, v in extra.items() if v is not None})
    return data


async def record_events(db: AsyncSession, events: List[Dict[str, Any]]) -> int:
    """events: [{workspace_id, email_id, type, data}]. Inserts the log rows and one webhook delivery per matching
    endpoint. Does not commit."""
    if not events:
        return 0
    now = datetime.utcnow()
    rows = [{"id": uuid.uuid4(), "workspace_id": ev["workspace_id"], "email_id": ev.get("email_id"), "type": ev["type"],
             "data": ev.get("data") or {}, "created_at": now} for ev in events]
    await db.execute(insert(EmailEvent), rows)

    workspaces = {r["workspace_id"] for r in rows}
    endpoints = defaultdict(list)
    for ep in (await db.execute(select(WebhookEndpoint).where(WebhookEndpoint.workspace_id.in_(workspaces), WebhookEndpoint.status == "ACTIVE"))).scalars():
        endpoints[ep.workspace_id].append(ep)
    deliveries = [
        {"id": uuid.uuid4(), "workspace_id": r["workspace_id"], "webhook_endpoint_id": ep.id, "status": "QUEUED", "attempt_count": 0,
         "event_type": r["type"], "email_event_id": r["id"], "created_at": now,
         "payload": {"type": r["type"], "created_at": now.isoformat(), "data": r["data"]}}
        for r in rows for ep in endpoints.get(r["workspace_id"], []) if _matches(ep.events_subscribed, r["type"])
    ]
    if deliveries:
        await db.execute(insert(WebhookDelivery), deliveries)
    return len(rows)


def webhook_backoff(attempt: int) -> timedelta:
    return timedelta(seconds=min(30 * (2 ** max(0, attempt - 1)), 6 * 3600))


async def dispatch_webhooks(session_factory, limit: int = 100, deliver=None) -> Dict[str, int]:
    """Deliver queued email-event webhooks. Safe to run concurrently; never raises. `deliver` is injectable for tests."""
    from app.services.webhook_service import WebhookService

    deliver = deliver or WebhookService.deliver_webhook
    settings = get_settings()
    stats = {"delivered": 0, "retried": 0, "failed": 0}
    try:
        now = datetime.utcnow()
        async with session_factory() as db:
            await db.execute(update(WebhookDelivery).where(
                WebhookDelivery.status == DELIVERING, WebhookDelivery.last_attempt_at < now - timedelta(seconds=STALE_DELIVERY_SECONDS)
            ).values(status="QUEUED").execution_options(synchronize_session=False))
            ids = [r[0] for r in (await db.execute(
                select(WebhookDelivery.id).where(
                    WebhookDelivery.status == "QUEUED", WebhookDelivery.event_type.is_not(None),
                    (WebhookDelivery.next_retry_at.is_(None)) | (WebhookDelivery.next_retry_at <= now))
                .order_by(WebhookDelivery.created_at.asc()).limit(limit).with_for_update(skip_locked=True, of=WebhookDelivery))).all()]
            if not ids:
                await db.commit()
                return stats
            await db.execute(update(WebhookDelivery).where(WebhookDelivery.id.in_(ids), WebhookDelivery.status == "QUEUED")
                             .values(status=DELIVERING, last_attempt_at=now).execution_options(synchronize_session=False))
            await db.commit()

            deliveries = (await db.execute(select(WebhookDelivery).where(WebhookDelivery.id.in_(ids)))).scalars().all()
            endpoints = {ep.id: ep for ep in (await db.execute(select(WebhookEndpoint).where(
                WebhookEndpoint.id.in_({d.webhook_endpoint_id for d in deliveries})))).scalars()}
            sem = asyncio.Semaphore(WEBHOOK_CONCURRENCY)

            async def one(d: WebhookDelivery):
                ep = endpoints.get(d.webhook_endpoint_id)
                if ep is None or ep.status != "ACTIVE":
                    return d, False, 410, "Endpoint removed or paused"
                async with sem:
                    try:
                        ok, code, msg = await deliver(ep.url, ep.secret_encrypted, str(d.email_event_id or d.id), d.event_type,
                                                      str(d.workspace_id), d.payload or {}, allow_dev_localhost=settings.debug)
                        return d, ok, code, msg
                    except Exception as exc:  # a broken endpoint must never stop the others
                        return d, False, 500, f"{type(exc).__name__}: {exc}"

            done = datetime.utcnow()
            for d, ok, code, msg in await asyncio.gather(*(one(d) for d in deliveries)):
                d.attempt_count = (d.attempt_count or 0) + 1
                d.http_status, d.last_attempt_at = code, done
                if ok:
                    d.status, d.last_error, d.next_retry_at = "DELIVERED", None, None
                    stats["delivered"] += 1
                elif d.attempt_count >= settings.webhook_max_attempts or code == 410:
                    d.status, d.last_error, d.next_retry_at = "FAILED", (msg or "")[:500], None
                    stats["failed"] += 1
                else:
                    d.status, d.last_error, d.next_retry_at = "QUEUED", (msg or "")[:500], done + webhook_backoff(d.attempt_count)
                    stats["retried"] += 1
            await db.commit()
    except Exception:
        logger.exception("[Webhooks] dispatch cycle failed")
        stats["errors"] = 1
    return stats


# --------------------------------------------------------------------------- bounces, complaints, engagement
async def _suppress(db: AsyncSession, workspace_id, address: str, reason: str, source: str) -> bool:
    address = address.strip().lower()
    if (await db.execute(select(SuppressionList.id).where(SuppressionList.workspace_id == workspace_id, SuppressionList.email == address))).first():
        return False
    db.add(SuppressionList(workspace_id=workspace_id, email=address, reason=reason, source=source))
    return True


async def find_sent_email(db: AsyncSession, recipient: str, workspace_id=None) -> Optional[Email]:
    """Most recent email we delivered to this recipient (optionally within one workspace)."""
    stmt = select(Email).where(Email.to_email.ilike(recipient.strip()), Email.status.in_([EmailStatus.SENT, EmailStatus.DELIVERED, EmailStatus.BOUNCED]))
    if workspace_id:
        stmt = stmt.where(Email.workspace_id == workspace_id)
    return (await db.execute(stmt.order_by(Email.sent_at.desc()).limit(1))).scalar_one_or_none()


async def apply_bounce(db: AsyncSession, recipient: str, hard: bool, diagnostic: str = "", workspace_id=None, source: str = "BOUNCE") -> Optional[Email]:
    """A mailbox provider told us (after acceptance) that mail to `recipient` bounced. Idempotent."""
    e = await find_sent_email(db, recipient, workspace_id)
    if e is None or e.status == EmailStatus.BOUNCED:
        return None
    now = datetime.utcnow()
    if hard:
        e.status, e.failed_at, e.failure_code, e.failure_message = EmailStatus.BOUNCED, now, "BOUNCE", (diagnostic or "Bounced")[:1000]
        await _suppress(db, e.workspace_id, recipient, "BOUNCED", source)
    await record_events(db, [{"workspace_id": e.workspace_id, "email_id": e.id, "type": "email.bounced",
                              "data": event_data(e, bounce_type="hard" if hard else "soft", diagnostic=diagnostic[:300] or None)}])
    await db.commit()
    return e


async def apply_complaint(db: AsyncSession, recipient: str, workspace_id=None, source: str = "COMPLAINT") -> Optional[Email]:
    """Recipient marked the mail as spam: suppress immediately and log it."""
    e = await find_sent_email(db, recipient, workspace_id)
    if e is None:
        return None
    await _suppress(db, e.workspace_id, recipient, "COMPLAINT", source)
    await record_events(db, [{"workspace_id": e.workspace_id, "email_id": e.id, "type": "email.complained", "data": event_data(e)}])
    await db.commit()
    return e


async def apply_delivered(db: AsyncSession, recipient: str, workspace_id=None) -> Optional[Email]:
    e = await find_sent_email(db, recipient, workspace_id)
    if e is None or e.status != EmailStatus.SENT:
        return None
    e.status = EmailStatus.DELIVERED
    await record_events(db, [{"workspace_id": e.workspace_id, "email_id": e.id, "type": "email.delivered", "data": event_data(e)}])
    await db.commit()
    return e


async def record_engagement(db: AsyncSession, email_id, kind: str, url: Optional[str] = None, user_agent: str = "") -> bool:
    """Count an open or click. Opens log an event only the first time (mail proxies re-fetch pixels constantly);
    every distinct click is logged."""
    e = (await db.execute(select(Email).where(Email.id == email_id))).scalar_one_or_none()
    if e is None:
        return False
    now = datetime.utcnow()
    if kind == "opened":
        first = (e.open_count or 0) == 0
        e.open_count = (e.open_count or 0) + 1
        e.opened_at = e.opened_at or now
        if first:
            await record_events(db, [{"workspace_id": e.workspace_id, "email_id": e.id, "type": "email.opened", "data": event_data(e, user_agent=user_agent[:200] or None)}])
    else:
        e.click_count = (e.click_count or 0) + 1
        e.clicked_at = e.clicked_at or now
        await record_events(db, [{"workspace_id": e.workspace_id, "email_id": e.id, "type": "email.clicked", "data": event_data(e, url=url, user_agent=user_agent[:200] or None)}])
    await db.commit()
    return True
