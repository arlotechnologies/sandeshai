"""Bulk email sender — the engine that turns QUEUED rows into delivered mail, safely, at scale.

Design (the properties that matter at 50,000+ messages):

* Durable queue = the `emails` table. Nothing lives only in memory or in a broker, so a crash, a deploy or a
  Valkey outage can never lose a message.
* Claim, don't assume. Workers atomically flip QUEUED -> SENDING (`FOR UPDATE SKIP LOCKED` on Postgres), so any
  number of workers can run in parallel without double-sending.
* Self-healing. A worker that dies mid-batch leaves rows in SENDING; `recover_stale` returns them to the queue.
  An unexpected error in a batch releases its rows instead of stranding them.
* Bounded everywhere. Socket timeouts, a per-cycle time budget, a rate limiter, and early-stop when the provider
  is failing mean no call can hang the worker and a broken relay is never hammered.
* Reputation protection. Hard bounces are suppressed immediately; bounce rate is checked after every batch and
  the existing AbuseMonitor pauses the workspace's campaigns before a bad list can burn the sending domain.
* Honest accounting. Transient errors retry with exponential backoff and jitter up to `bulk_max_attempts`; a
  provider-level failure (auth, quota, unverified sender) holds mail without consuming attempts.

Delivery is at-least-once: if a worker dies after the provider accepted a message but before the database
commit, that one message can be sent again after recovery. That is the standard trade-off for not losing mail.
"""

import asyncio
import logging
import random
import time
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

from sqlalchemy import case, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.models import (
    Campaign, CampaignLead, CampaignStatus, Email, EmailStatus, Mailbox, SendingDomain, SuppressionList, WorkspaceOutreachSettings,
)
from app.services import send_providers as sp
from app.services import warmup
from app.services.domain_service import dkim_private_key, domain_of
from app.services.email_events import event_data, record_events
from app.utils.tracking import apply_tracking
from app.utils.security import decrypt_secret

logger = logging.getLogger(__name__)

HOLD_SECONDS = 900          # how long to hold mail after a provider-level failure
RELEASE_SECONDS = 60        # delay before retrying rows released after an internal error
MAX_FAILURE_EVENTS = 25     # EMAIL_FAILED automation events published per batch


def backoff_seconds(attempt: int) -> float:
    """1m, 2m, 4m, 8m ... capped at 1h, with +/-20% jitter so retries don't stampede."""
    return min(60 * (2 ** max(0, attempt - 1)), 3600) * random.uniform(0.8, 1.2)


# --------------------------------------------------------------------------- queue operations
async def recover_stale(db: AsyncSession, now: Optional[datetime] = None) -> int:
    """Return rows stuck in SENDING (dead worker) to the queue."""
    now = now or datetime.utcnow()
    cutoff = now - timedelta(seconds=get_settings().bulk_stale_after_seconds)
    res = await db.execute(
        update(Email)
        .where(Email.status == EmailStatus.SENDING, Email.updated_at < cutoff)
        .values(status=EmailStatus.QUEUED, next_retry_at=now)
        .execution_options(synchronize_session=False)
    )
    await db.commit()
    if res.rowcount:
        logger.warning(f"[BulkSender] Recovered {res.rowcount} stale SENDING emails")
    return res.rowcount or 0


async def claim_batch(db: AsyncSession, limit: int, now: Optional[datetime] = None, only_ids: Optional[List[UUID]] = None) -> List[UUID]:
    """Atomically claim up to `limit` due emails. Skips paused workspaces and non-active campaigns."""
    settings = get_settings()
    now = now or datetime.utcnow()

    if settings.bulk_daily_quota > 0:
        used = (await db.execute(
            select(func.count(Email.id)).where(Email.status.in_([EmailStatus.SENT, EmailStatus.DELIVERED]),
                                               Email.sent_at >= now - timedelta(hours=24))
        )).scalar() or 0
        limit = min(limit, max(0, settings.bulk_daily_quota - used))
        if limit <= 0:
            logger.info("[BulkSender] Provider daily quota reached; holding queue")
            return []

    remaining = await _domain_remaining(db, now)  # (workspace_id, domain) -> sends left in the rolling 24h
    exhausted = [k for k, v in remaining.items() if v <= 0]

    paused = select(WorkspaceOutreachSettings.workspace_id).where(WorkspaceOutreachSettings.emergency_paused == True)  # noqa: E712
    stmt = (
        select(Email.id)
        .outerjoin(Campaign, Campaign.id == Email.campaign_id)
        .where(
            Email.status == EmailStatus.QUEUED,
            (Email.scheduled_at.is_(None)) | (Email.scheduled_at <= now),
            (Email.next_retry_at.is_(None)) | (Email.next_retry_at <= now),
            (Email.campaign_id.is_(None)) | (Campaign.status == CampaignStatus.ACTIVE),
            Email.workspace_id.not_in(paused),
        )
        .order_by(func.coalesce(Email.priority, 0).desc(), Email.scheduled_at.asc(), Email.created_at.asc())  # transactional (priority 10) jumps ahead of bulk
        .limit(limit)
        .with_for_update(skip_locked=True, of=Email)
    )
    for ws_id, name in exhausted:  # capped-out domains hold their bulk mail; transactional (priority >= 10) always passes
        stmt = stmt.where(~((Email.workspace_id == ws_id) & Email.from_email.ilike(f"%@{name}") & (func.coalesce(Email.priority, 0) < 10)))
    if only_ids is not None:
        stmt = stmt.where(Email.id.in_(only_ids))
    ids = []
    for eid, from_email, prio, ws_id in (await db.execute(stmt.add_columns(Email.from_email, Email.priority, Email.workspace_id))).all():
        key = (ws_id, domain_of(from_email))
        if (prio or 0) < 10 and key in remaining:
            if remaining[key] <= 0:
                continue
            remaining[key] -= 1
        ids.append(eid)
    if not ids:
        await db.rollback()
        return []
    await db.execute(
        update(Email).where(Email.id.in_(ids), Email.status == EmailStatus.QUEUED)
        .values(status=EmailStatus.SENDING, attempt_count=Email.attempt_count + 1)
        .execution_options(synchronize_session=False)
    )
    await db.commit()
    return ids


async def _domain_remaining(db: AsyncSession, now: datetime) -> Dict[Tuple[Any, str], int]:
    """Sends still allowed in the rolling 24h for domains that have a daily limit or an active warm-up."""
    rows = (await db.execute(select(SendingDomain).where(SendingDomain.status == "VERIFIED"))).scalars().all()
    out: Dict[Tuple[Any, str], int] = {}
    for d in rows:
        cap = warmup.effective_daily_cap(d.daily_limit, d.warmup_started_at, now)
        if cap >= warmup.UNLIMITED:
            continue
        used = (await db.execute(
            select(func.count(Email.id)).where(
                Email.workspace_id == d.workspace_id, Email.from_email.ilike(f"%@{d.name}"),
                Email.status.in_([EmailStatus.SENT, EmailStatus.DELIVERED, EmailStatus.SENDING]),
                func.coalesce(Email.priority, 0) < 10,
                func.coalesce(Email.sent_at, Email.updated_at) >= now - timedelta(hours=24)))).scalar() or 0
        out[(d.workspace_id, d.name)] = cap - used
    return out


async def _release(db: AsyncSession, ids: List[UUID], seconds: int = RELEASE_SECONDS) -> None:
    """Put claimed rows back on the queue without charging an attempt (used after internal errors)."""
    await db.rollback()
    await db.execute(
        update(Email).where(Email.id.in_(ids), Email.status == EmailStatus.SENDING)
        .values(status=EmailStatus.QUEUED, next_retry_at=datetime.utcnow() + timedelta(seconds=seconds),
                attempt_count=case((Email.attempt_count > 0, Email.attempt_count - 1), else_=0))
        .execution_options(synchronize_session=False)
    )
    await db.commit()


# --------------------------------------------------------------------------- transport selection
def _transport_for(mailbox: Optional[Mailbox], cache: Dict[Any, Optional[sp.TransportConfig]]) -> Optional[sp.TransportConfig]:
    settings = get_settings()
    if sp.is_development_mode():
        return sp.dev_mailpit_config()  # dev safety: never reach real recipients
    if settings.bulk_smtp_host:
        return sp.TransportConfig(settings.bulk_smtp_host, settings.bulk_smtp_port, settings.bulk_smtp_username,
                                  settings.bulk_smtp_password, settings.bulk_smtp_encryption, settings.bulk_socket_timeout)
    if mailbox is None:
        return None
    if mailbox.id not in cache:
        cfg = None
        if mailbox.smtp_host and mailbox.encrypted_password:
            try:
                cfg = sp.TransportConfig(mailbox.smtp_host, mailbox.smtp_port or 587, mailbox.username or mailbox.email,
                                         decrypt_secret(mailbox.encrypted_password), mailbox.smtp_encryption or "TLS",
                                         settings.bulk_socket_timeout)
            except Exception as exc:
                logger.error(f"[BulkSender] Cannot decrypt credentials for mailbox {mailbox.id}: {exc}")
        cache[mailbox.id] = cfg
    return cache[mailbox.id]


# --------------------------------------------------------------------------- batch processing
async def process_batch(db: AsyncSession, ids: List[UUID], send_fn=sp.send_chunk) -> Dict[str, int]:
    """Send one claimed batch and record every outcome. `send_fn` is injectable for tests."""
    settings = get_settings()
    emails = (await db.execute(select(Email).where(Email.id.in_(ids)))).scalars().all()
    mailbox_ids = {e.mailbox_id for e in emails if e.mailbox_id}
    mailboxes = {m.id: m for m in (await db.execute(select(Mailbox).where(Mailbox.id.in_(mailbox_ids)))).scalars().all()} if mailbox_ids else {}
    domains = await _domains_for(db, emails)
    dkim_keys = _dkim_keys(domains)
    use_direct = settings.direct_enabled and not sp.is_development_mode()

    results: Dict[str, sp.SendResult] = {}
    groups: Dict[str, Tuple[sp.TransportConfig, List[Email]]] = {}
    cred_cache: Dict[Any, Optional[sp.TransportConfig]] = {}
    groups_direct: Dict[str, bool] = {}
    for e in emails:
        mailbox = mailboxes.get(e.mailbox_id)
        dom = domains.get((e.workspace_id, domain_of(e.from_email)))
        is_direct = bool(use_direct and dom is not None and dom.transport == "direct")
        cfg = direct_cfg() if is_direct else _transport_for(mailbox, cred_cache)
        if cfg is None:  # mailbox-less (API) mail still has the relay / dev transport; otherwise it cannot be sent
            code = "NO_MAILBOX" if mailbox is None else "NO_CREDENTIALS"
            results[str(e.id)] = sp.SendResult(str(e.id), "unsendable", error=f"{code}: no relay configured and sender mailbox missing or has no usable SMTP credentials")
            continue
        groups.setdefault(cfg.key, (cfg, []))[1].append(e)
        if cfg.mode == "direct":
            groups_direct[str(e.id)] = True

    limiter = sp.get_limiter(settings.bulk_rate_per_second)
    jobs, job_emails = [], []
    return_path = settings.direct_return_path_domain

    def to_outbound(e: Email, direct: bool) -> sp.OutboundMessage:
        return sp.OutboundMessage(
            id=str(e.id), from_email=e.from_email,
            from_name=e.from_name or (mailboxes[e.mailbox_id].from_name if e.mailbox_id in mailboxes else "") or "",
            to_email=e.to_email, subject=e.subject, body_text=e.body,
            body_html=apply_tracking(e.body_html, str(e.id), str(e.workspace_id), bool(e.track_opens), bool(e.track_clicks)),
            unsubscribe_url=e.unsubscribe_url, reply_to=e.reply_to, in_reply_to=e.in_reply_to, references=e.references,
            envelope_from=verp_address(e.id, return_path) if (direct and return_path) else None,
            dkim=dkim_keys.get((e.workspace_id, domain_of(e.from_email))),
            cc_emails=e.cc_emails or None,
            bcc_emails=e.bcc_emails or None,
            custom_headers=e.custom_headers or None,
            tags=e.tags or None,
            attachments=e.attachments_json or None)

    for cfg, items in groups.values():
        n = max(1, settings.bulk_connections)
        for part in (items[i::n] for i in range(n)):
            if not part:
                continue
            outbound = [to_outbound(e, cfg.mode == "direct") for e in part]
            jobs.append(asyncio.to_thread(send_fn, cfg, outbound, limiter))
            job_emails.append(part)

    for part, outcome in zip(job_emails, await asyncio.gather(*jobs, return_exceptions=True)):
        if isinstance(outcome, Exception):  # a whole chunk blew up: treat as transient, never lose it
            logger.exception("[BulkSender] send chunk crashed", exc_info=outcome)
            for e in part:
                results[str(e.id)] = sp.SendResult(str(e.id), sp.TRANSIENT, error=f"Worker error: {type(outcome).__name__}")
        else:
            for r in outcome:
                results[r.id] = r

    if settings.direct_fallback_to_relay and settings.bulk_smtp_host:
        retry = [e for e in emails if groups_direct.get(str(e.id)) and results.get(str(e.id)) is not None
                 and results[str(e.id)].kind == sp.TRANSIENT and results[str(e.id)].code is None]
        if retry:  # our own delivery could not even connect: hand these to the relay instead of waiting
            relay = _transport_for(None, cred_cache)
            if relay is not None:
                fb = [to_outbound(e, False) for e in retry]
                try:
                    for r in await asyncio.to_thread(send_fn, relay, fb, limiter):
                        results[r.id] = r
                except Exception:
                    logger.exception("[BulkSender] relay fallback crashed")

    return await _apply_results(db, emails, mailboxes, results)


async def _domains_for(db: AsyncSession, emails: List[Email]) -> Dict[Tuple[Any, str], SendingDomain]:
    """Verified sender domains used in this batch, keyed by (workspace, domain)."""
    wanted = {(e.workspace_id, domain_of(e.from_email)) for e in emails}
    names = {d for _, d in wanted if d}
    if not names:
        return {}
    rows = (await db.execute(select(SendingDomain).where(SendingDomain.name.in_(names), SendingDomain.status == "VERIFIED"))).scalars().all()
    return {(d.workspace_id, d.name): d for d in rows if (d.workspace_id, d.name) in wanted}


def _dkim_keys(domains: Dict[Tuple[Any, str], SendingDomain]) -> Dict[Tuple[Any, str], sp.DKIMKey]:
    keys: Dict[Tuple[Any, str], sp.DKIMKey] = {}
    for k, d in domains.items():
        try:
            keys[k] = sp.DKIMKey(d.name, d.dkim_selector, dkim_private_key(d))
        except Exception as exc:
            logger.error(f"[BulkSender] Cannot load DKIM key for {d.name}: {exc}")
    return keys


async def _dkim_keys_for(db: AsyncSession, emails: List[Email]) -> Dict[Tuple[Any, str], sp.DKIMKey]:
    """DKIM keys for the verified sender domains used in this batch, keyed by (workspace, domain)."""
    return _dkim_keys(await _domains_for(db, emails))


def direct_cfg() -> sp.TransportConfig:
    s = get_settings()
    return sp.TransportConfig(host="direct", port=s.direct_port, encryption="NONE", timeout=s.direct_connect_timeout, mode="direct")


def verp_address(email_id, return_path_domain: str) -> str:
    """Per-message bounce address: a bounce arriving here tells us exactly which email failed."""
    return f"b+{str(email_id).replace('-', '')}@{return_path_domain}"


async def send_now(session_factory, ids: List[UUID], send_fn=sp.send_chunk) -> Dict[str, int]:
    """Send specific queued emails immediately (used by the transactional API so an OTP never waits for the
    next cycle). Anything that fails here is simply picked up by the regular cycle. Never raises."""
    try:
        async with session_factory() as db:
            claimed = await claim_batch(db, len(ids), only_ids=ids)
            if not claimed:
                return {}
            try:
                return await process_batch(db, claimed, send_fn=send_fn)
            except Exception:
                logger.exception("[BulkSender] send_now failed; releasing for the regular cycle")
                await _release(db, claimed)
                return {"errors": 1}
    except Exception:
        logger.exception("[BulkSender] send_now aborted")
        return {"errors": 1}


async def _apply_results(db: AsyncSession, emails: List[Email], mailboxes: Dict[Any, Mailbox], results: Dict[str, sp.SendResult]) -> Dict[str, int]:
    settings = get_settings()
    now = datetime.utcnow()
    by_status: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    stats: Counter = Counter()
    sent_by_campaign: Counter = Counter()
    bounced_by_campaign: Counter = Counter()
    clead_sent, clead_bounced, clead_failed = [], [], []
    bounce_addrs: Dict[Any, set] = defaultdict(set)
    failures: List[Email] = []
    touched_workspaces = set()
    events: List[Dict[str, Any]] = []

    for e in emails:
        r = results.get(str(e.id)) or sp.SendResult(str(e.id), sp.TRANSIENT, error="No result returned")
        err = (r.error or "")[:1000]
        touched_workspaces.add(e.workspace_id)
        if r.kind == sp.SENT:
            by_status["sent"].append({"id": e.id, "status": EmailStatus.SENT, "sent_at": now, "message_id": r.message_id,
                                      "provider_message_id": r.message_id, "failure_code": None, "failure_message": None, "next_retry_at": None})
            stats["sent"] += 1
            events.append({"workspace_id": e.workspace_id, "email_id": e.id, "type": "email.sent", "data": event_data(e, message_id=r.message_id)})
            if e.campaign_id:
                sent_by_campaign[e.campaign_id] += 1
            if e.campaign_lead_id:
                clead_sent.append(e.campaign_lead_id)
        elif r.kind == sp.BOUNCE:
            by_status["bounced"].append({"id": e.id, "status": EmailStatus.BOUNCED, "failed_at": now,
                                         "failure_code": str(r.code or "BOUNCE"), "failure_message": err, "next_retry_at": None})
            stats["bounced"] += 1
            bounce_addrs[e.workspace_id].add(e.to_email.strip().lower())
            events.append({"workspace_id": e.workspace_id, "email_id": e.id, "type": "email.bounced",
                           "data": event_data(e, bounce_type="hard", diagnostic=err[:300] or None, code=r.code)})
            if e.campaign_id:
                bounced_by_campaign[e.campaign_id] += 1
            if e.campaign_lead_id:
                clead_bounced.append(e.campaign_lead_id)
            failures.append(e)
        elif r.kind == "unsendable":
            by_status["failed"].append({"id": e.id, "status": EmailStatus.FAILED, "failed_at": now, "failure_code": "UNSENDABLE",
                                        "failure_message": err, "next_retry_at": None})
            stats["failed"] += 1
            events.append({"workspace_id": e.workspace_id, "email_id": e.id, "type": "email.failed", "data": event_data(e, error=err[:300] or None)})
            if e.campaign_lead_id:
                clead_failed.append(e.campaign_lead_id)
            failures.append(e)
        elif r.kind == sp.TRANSIENT:
            if e.attempt_count >= settings.bulk_max_attempts:
                by_status["failed"].append({"id": e.id, "status": EmailStatus.FAILED, "failed_at": now, "failure_code": str(r.code or "RETRIES_EXHAUSTED"),
                                            "failure_message": err, "next_retry_at": None})
                stats["failed"] += 1
                events.append({"workspace_id": e.workspace_id, "email_id": e.id, "type": "email.failed", "data": event_data(e, error=err[:300] or None)})
                if e.campaign_lead_id:
                    clead_failed.append(e.campaign_lead_id)
                failures.append(e)
            else:
                by_status["retry"].append({"id": e.id, "status": EmailStatus.QUEUED, "failure_code": str(r.code or "TRANSIENT"),
                                           "failure_message": err, "next_retry_at": now + timedelta(seconds=backoff_seconds(e.attempt_count))})
                stats["retried"] += 1
        else:  # FATAL or DEFERRED: not the recipient's fault — hold without consuming an attempt
            by_status["hold"].append({"id": e.id, "status": EmailStatus.QUEUED, "attempt_count": max(0, e.attempt_count - 1),
                                      "failure_code": "PROVIDER_HOLD" if r.kind == sp.FATAL else e.failure_code,
                                      "failure_message": err if r.kind == sp.FATAL else e.failure_message,
                                      "next_retry_at": now + timedelta(seconds=HOLD_SECONDS if r.kind == sp.FATAL else RELEASE_SECONDS)})
            stats["held"] += 1
            if r.kind == sp.FATAL:
                logger.error(f"[BulkSender] Provider problem, holding mail: {err}")

    for rows in by_status.values():
        await db.execute(update(Email), rows)  # bulk UPDATE by primary key

    if clead_sent:
        await db.execute(update(CampaignLead).where(CampaignLead.id.in_(clead_sent))
                         .values(status="ACTIVE", current_step=CampaignLead.current_step + 1).execution_options(synchronize_session=False))
    if clead_bounced:
        await db.execute(update(CampaignLead).where(CampaignLead.id.in_(clead_bounced))
                         .values(status="BOUNCED", stopped_at=now, stop_reason="Hard bounce").execution_options(synchronize_session=False))
    if clead_failed:
        await db.execute(update(CampaignLead).where(CampaignLead.id.in_(clead_failed))
                         .values(status="FAILED", stopped_at=now, stop_reason="Delivery failed").execution_options(synchronize_session=False))
    for cid in set(sent_by_campaign) | set(bounced_by_campaign):
        await db.execute(update(Campaign).where(Campaign.id == cid).values(
            sent_count=Campaign.sent_count + sent_by_campaign[cid], bounced_count=Campaign.bounced_count + bounced_by_campaign[cid])
            .execution_options(synchronize_session=False))

    for ws_id, addrs in bounce_addrs.items():  # never mail a hard-bounced address again
        known = {a for (a,) in (await db.execute(select(SuppressionList.email).where(
            SuppressionList.workspace_id == ws_id, SuppressionList.email.in_(addrs)))).all()}
        for addr in addrs - known:
            db.add(SuppressionList(workspace_id=ws_id, email=addr, reason="BOUNCED", source="BULK_SENDER"))

    await record_events(db, events)  # same transaction as the status changes: an event exists iff the change committed

    for mailbox_id in {e.mailbox_id for e in emails if e.mailbox_id}:
        mb = mailboxes.get(mailbox_id)
        if mb is not None and stats["sent"]:
            mb.last_success_at = now
        if mb is not None:
            # Release pre-counted daily quota for emails that never left the server
            unsent_for_mb = sum(
                1 for e in emails
                if e.mailbox_id == mailbox_id and (results.get(str(e.id)) and results[str(e.id)].kind == "unsendable")
            )
            if unsent_for_mb:
                mb.sent_today = max(0, (mb.sent_today or 0) - unsent_for_mb)
    await db.commit()

    if stats["bounced"]:
        stats["paused"] = await _check_reputation(db, touched_workspaces, now)
    await _publish_failure_events(db, failures[:MAX_FAILURE_EVENTS])
    return dict(stats)


async def _check_reputation(db: AsyncSession, workspace_ids, now: datetime) -> int:
    """Pause outreach (via the existing AbuseMonitor) if a workspace's 24h bounce rate is unsafe."""
    from app.services.abuse_monitor_service import AbuseMonitorService

    since = now - timedelta(hours=24)
    paused = 0
    for ws_id in workspace_ids:
        sent = (await db.execute(select(func.count(Email.id)).where(
            Email.workspace_id == ws_id, Email.status.in_([EmailStatus.SENT, EmailStatus.DELIVERED]), Email.sent_at >= since))).scalar() or 0
        bounced = (await db.execute(select(func.count(Email.id)).where(
            Email.workspace_id == ws_id, Email.status == EmailStatus.BOUNCED, Email.failed_at >= since))).scalar() or 0
        state, _ = await AbuseMonitorService.process_outreach_signals(db, ws_id, total_sent=sent + bounced, bounce_count=bounced)
        if state == "RESTRICTED":
            paused += 1
            logger.warning(f"[BulkSender] Workspace {ws_id} auto-paused: bounce rate unsafe ({bounced}/{sent + bounced})")
    return paused


async def _publish_failure_events(db: AsyncSession, failed: List[Email]) -> None:
    from app.services.event_bus import EventBusService

    for e in failed:
        if e.lead_id is None:  # API mail has no CRM lead; delivery webhooks cover it
            continue
        await EventBusService.publish_safely(
            db=db, workspace_id=e.workspace_id, event_type="EMAIL_FAILED", entity_type="LEAD", entity_id=e.lead_id,
            payload={"lead_id": str(e.lead_id), "email_id": str(e.id), "to_email": e.to_email, "error": e.failure_message or "Delivery failed"},
            idempotency_key=f"EMAIL_FAILED:{e.id}:{e.attempt_count}")


# --------------------------------------------------------------------------- cycle runner
async def run_send_cycle(session_factory, max_seconds: Optional[int] = None, batch_size: Optional[int] = None, send_fn=sp.send_chunk) -> Dict[str, int]:
    """Drain due mail for up to `max_seconds`. Safe to call concurrently from many workers. Never raises."""
    settings = get_settings()
    max_seconds = max_seconds or settings.bulk_cycle_seconds
    batch_size = batch_size or settings.bulk_batch_size
    if settings.bulk_rate_per_second > 0:  # keep each batch to ~10s of sending so an urgent email never waits behind a long one
        batch_size = min(batch_size, max(20, int(settings.bulk_rate_per_second * 10)))
    deadline = time.monotonic() + max_seconds
    totals: Counter = Counter()

    try:
        async with session_factory() as db:
            await recover_stale(db)
        while time.monotonic() < deadline:
            async with session_factory() as db:
                ids = await claim_batch(db, batch_size)
                if not ids:
                    break
                try:
                    stats = await process_batch(db, ids, send_fn=send_fn)
                except Exception:
                    logger.exception("[BulkSender] Batch failed unexpectedly; releasing claimed emails")
                    await _release(db, ids)
                    totals["errors"] += 1
                    break  # something is wrong; let the next scheduled cycle try again
                totals.update(stats)
                totals["batches"] += 1
                if stats.get("held"):
                    break  # provider unhealthy: stop instead of cycling the same held rows
    except Exception:
        logger.exception("[BulkSender] Send cycle aborted")
        totals["errors"] += 1
    return dict(totals)


async def queue_stats(db: AsyncSession, workspace_id: UUID, campaign_id: Optional[UUID] = None) -> Dict[str, Any]:
    """Counts by status for a progress display."""
    stmt = select(Email.status, func.count(Email.id)).where(Email.workspace_id == workspace_id)
    if campaign_id:
        stmt = stmt.where(Email.campaign_id == campaign_id)
    counts = {str(getattr(s, "value", s)): c for s, c in (await db.execute(stmt.group_by(Email.status))).all()}
    total = sum(counts.values())
    done = sum(counts.get(k, 0) for k in ("SENT", "DELIVERED", "BOUNCED", "FAILED"))
    return {"total": total, "queued": counts.get("QUEUED", 0), "sending": counts.get("SENDING", 0), "sent": counts.get("SENT", 0) + counts.get("DELIVERED", 0),
            "bounced": counts.get("BOUNCED", 0), "failed": counts.get("FAILED", 0),
            "percent_complete": round(100 * done / total, 1) if total else 0.0}


async def inline_worker_loop(interval_seconds: float = 10.0) -> None:
    """Fallback when no Celery broker is reachable (dev / single-process deploys): run all 7 engine
    pipelines on their respective cadences inside the API process. Idles while a real broker is up.
    Never exits on errors; stops only when cancelled."""
    import asyncio

    from app.database import async_session
    from app.services.event_bus import _broker_reachable
    from app.services.pipeline_runner import run_inline_tick

    logger.info("[BulkSender] Inline pipeline worker started (used only while the Celery broker is unreachable)")
    while True:
        try:
            if not _broker_reachable():
                await run_inline_tick(async_session, interval_seconds=interval_seconds)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("[BulkSender] Inline worker iteration failed; continuing")
        await asyncio.sleep(interval_seconds)
