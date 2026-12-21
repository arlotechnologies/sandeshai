"""Unified Engine Pipeline Orchestrator — single source of truth for inline loop, Celery Beat, and ops triggers.

Coordinates all 7 engine pipelines with per-pipeline cadences, non-overlapping locks, in-memory live telemetry,
and durable `pipeline_runs` records so operators can inspect health and trigger ticks on demand.
"""

import asyncio
import logging
import time
from datetime import datetime, timedelta
from typing import Any, Callable, Coroutine, Dict, List, Optional

from sqlalchemy import func, select, update

from app.config import get_settings
from app.models.models import (
    Broadcast,
    Campaign,
    CampaignStatus,
    Email,
    EmailAnalysis,
    EmailMessage,
    EmailStatus,
    Mailbox,
    PipelineRun,
    WebhookDelivery,
)

logger = logging.getLogger(__name__)


def _cadence_map() -> Dict[str, int]:
    s = get_settings()
    return {
        "campaign_scheduler": 60,
        "broadcast_dispatcher": 30,
        "bulk_sender": max(10, int(s.bulk_cycle_seconds or 10)),
        "webhook_dispatcher": 15,
        "mailbox_sync": max(60, int(s.email_sync_interval_minutes or 5) * 60),
        "ai_email_analysis": 120,
        "daily_maintenance": 86400,
    }


PIPELINE_DESCRIPTIONS: Dict[str, str] = {
    "campaign_scheduler": "Evaluates active campaigns, sending windows, A/B variants, and enqueues due sequence steps.",
    "broadcast_dispatcher": "Dispatches scheduled Resend-style broadcasts and marks completed broadcasts as SENT.",
    "bulk_sender": "Claims QUEUED emails (priority-ordered, domain warm-up capped), sends via SMTP/DKIM/direct-MX, records events.",
    "webhook_dispatcher": "Delivers queued HMAC-signed email event webhooks with exponential backoff and retries.",
    "mailbox_sync": "Syncs active Gmail/Outlook/IMAP mailboxes (thread-offloaded), persists refreshed OAuth tokens, parses DSN bounces.",
    "ai_email_analysis": "Classifies unprocessed inbound messages via Groq/heuristics, creates notifications, and runs the AI Reply Agent.",
    "daily_maintenance": "Resets daily mailbox send counters, recovers stale SENDING/DELIVERING rows, and finalizes completed campaigns.",
}

_state: Dict[str, Dict[str, Any]] = {}
_locks: Dict[str, asyncio.Lock] = {}
_last_tick_ts: Dict[str, float] = {}


def _get_lock(name: str) -> asyncio.Lock:
    if name not in _locks:
        _locks[name] = asyncio.Lock()
    return _locks[name]


def _ensure_state(name: str) -> Dict[str, Any]:
    if name not in _state:
        _state[name] = {
            "name": name,
            "description": PIPELINE_DESCRIPTIONS.get(name, ""),
            "cadence_seconds": _cadence_map().get(name, 60),
            "running": False,
            "run_count": 0,
            "consecutive_failures": 0,
            "last_status": "IDLE",
            "last_run_at": None,
            "last_duration_ms": None,
            "last_result": None,
            "last_error": None,
            "last_trigger": None,
        }
    return _state[name]


async def _record_run_db(
    session_factory,
    name: str,
    status: str,
    trigger: str,
    duration_ms: int,
    result: Optional[Dict[str, Any]],
    error: Optional[str],
    started_at: datetime,
    completed_at: datetime,
) -> None:
    try:
        async with session_factory() as db:
            db.add(
                PipelineRun(
                    pipeline_name=name,
                    status=status,
                    trigger=trigger,
                    duration_ms=duration_ms,
                    result_json=result,
                    error_message=(error or None)[:1000] if error else None,
                    started_at=started_at,
                    completed_at=completed_at,
                )
            )
            await db.commit()
    except Exception:
        # Never fail a pipeline tick because telemetry couldn't persist
        logger.debug(f"[Pipeline:{name}] Could not persist PipelineRun row", exc_info=True)


async def _execute_pipeline(
    name: str,
    session_factory,
    fn: Callable[[], Coroutine[Any, Any, Dict[str, Any]]],
    trigger: str = "inline",
) -> Dict[str, Any]:
    st = _ensure_state(name)
    st["cadence_seconds"] = _cadence_map().get(name, 60)
    lock = _get_lock(name)
    if lock.locked():
        return {"pipeline": name, "status": "SKIPPED", "reason": "already_running"}

    async with lock:
        started_at = datetime.utcnow()
        t0 = time.monotonic()
        st["running"] = True
        st["last_trigger"] = trigger
        result: Optional[Dict[str, Any]] = None
        err_msg: Optional[str] = None
        status = "SUCCESS"
        try:
            result = await fn()
        except asyncio.CancelledError:
            st["running"] = False
            raise
        except Exception as exc:
            status = "ERROR"
            err_msg = f"{type(exc).__name__}: {exc}"
            logger.exception(f"[Pipeline:{name}] Failed")
        finally:
            completed_at = datetime.utcnow()
            duration_ms = int((time.monotonic() - t0) * 1000)
            st["running"] = False
            st["run_count"] += 1
            st["last_status"] = status
            st["last_run_at"] = completed_at.isoformat()
            st["last_duration_ms"] = duration_ms
            st["last_result"] = result
            st["last_error"] = err_msg
            st["consecutive_failures"] = 0 if status == "SUCCESS" else st["consecutive_failures"] + 1
            _last_tick_ts[name] = time.monotonic()

        await _record_run_db(session_factory, name, status, trigger, duration_ms, result, err_msg, started_at, completed_at)
        return {"pipeline": name, "status": status, "duration_ms": duration_ms, "result": result, "error": err_msg}


# --------------------------------------------------------------------------- individual pipeline runners
async def run_campaign_scheduler(session_factory, trigger: str = "inline") -> Dict[str, Any]:
    from app.services.scheduler import CampaignSchedulerEngine

    async def _work():
        async with session_factory() as db:
            return await CampaignSchedulerEngine.process_due_campaign_steps(db)

    return await _execute_pipeline("campaign_scheduler", session_factory, _work, trigger=trigger)


async def run_broadcast_dispatcher(session_factory, trigger: str = "inline") -> Dict[str, Any]:
    from app.services.broadcast_service import process_due_broadcasts

    async def _work():
        async with session_factory() as db:
            return await process_due_broadcasts(db)

    return await _execute_pipeline("broadcast_dispatcher", session_factory, _work, trigger=trigger)


async def run_bulk_sender(session_factory, max_seconds: Optional[int] = None, trigger: str = "inline") -> Dict[str, Any]:
    from app.services import bulk_sender

    async def _work():
        return await bulk_sender.run_send_cycle(session_factory, max_seconds=max_seconds)

    return await _execute_pipeline("bulk_sender", session_factory, _work, trigger=trigger)


async def run_webhook_dispatcher(session_factory, trigger: str = "inline") -> Dict[str, Any]:
    from app.services.email_events import dispatch_webhooks

    async def _work():
        return await dispatch_webhooks(session_factory)

    return await _execute_pipeline("webhook_dispatcher", session_factory, _work, trigger=trigger)


async def run_mailbox_sync(session_factory, trigger: str = "inline") -> Dict[str, Any]:
    from app.services.mail_sync_service import MailSyncService

    async def _work():
        async with session_factory() as db:
            res = await MailSyncService.sync_all_active_mailboxes(db)
            synced_total = sum(int(v.get("synced_count", 0)) for v in res.values() if isinstance(v, dict))
            failed_total = sum(1 for v in res.values() if isinstance(v, dict) and v.get("status") in ("error", "partial"))
            return {"mailboxes": len(res), "synced_messages": synced_total, "failed_mailboxes": failed_total}

    return await _execute_pipeline("mailbox_sync", session_factory, _work, trigger=trigger)


async def run_ai_email_analysis(session_factory, trigger: str = "inline") -> Dict[str, Any]:
    from app.services.email_analysis_service import EmailAnalysisService

    async def _work():
        limit = max(1, int(get_settings().ai_analysis_batch_size or 10))
        async with session_factory() as db:
            count = await EmailAnalysisService.batch_analyze_unprocessed(db, limit=limit)
            return {"analyzed_count": count, "batch_limit": limit}

    return await _execute_pipeline("ai_email_analysis", session_factory, _work, trigger=trigger)


async def run_daily_maintenance(session_factory, trigger: str = "inline") -> Dict[str, Any]:
    from app.services import bulk_sender
    from app.services.email_events import DELIVERING, STALE_DELIVERY_SECONDS
    from app.services.scheduler import CampaignSchedulerEngine

    async def _work():
        now = datetime.utcnow()
        async with session_factory() as db:
            reset_count = await CampaignSchedulerEngine.reset_daily_mailbox_counts(db)
            recovered_emails = await bulk_sender.recover_stale(db, now=now)
            wh_res = await db.execute(
                update(WebhookDelivery)
                .where(
                    WebhookDelivery.status == DELIVERING,
                    WebhookDelivery.last_attempt_at < now - timedelta(seconds=STALE_DELIVERY_SECONDS),
                )
                .values(status="QUEUED")
                .execution_options(synchronize_session=False)
            )
            recovered_webhooks = wh_res.rowcount or 0
            completed_campaigns = await CampaignSchedulerEngine.finalize_completed_campaigns(db, now=now)
            await db.commit()
            return {
                "mailboxes_reset": reset_count,
                "recovered_emails": recovered_emails,
                "recovered_webhooks": recovered_webhooks,
                "completed_campaigns": completed_campaigns,
            }

    return await _execute_pipeline("daily_maintenance", session_factory, _work, trigger=trigger)


PIPELINE_RUNNERS: Dict[str, Callable[..., Coroutine[Any, Any, Dict[str, Any]]]] = {
    "campaign_scheduler": run_campaign_scheduler,
    "broadcast_dispatcher": run_broadcast_dispatcher,
    "bulk_sender": run_bulk_sender,
    "webhook_dispatcher": run_webhook_dispatcher,
    "mailbox_sync": run_mailbox_sync,
    "ai_email_analysis": run_ai_email_analysis,
    "daily_maintenance": run_daily_maintenance,
}


async def run_pipeline_by_name(session_factory, name: str, trigger: str = "manual") -> List[Dict[str, Any]]:
    if name == "all":
        results = []
        for pname, runner in PIPELINE_RUNNERS.items():
            if pname == "bulk_sender":
                results.append(await runner(session_factory, max_seconds=15, trigger=trigger))
            else:
                results.append(await runner(session_factory, trigger=trigger))
        return results
    runner = PIPELINE_RUNNERS.get(name)
    if not runner:
        raise ValueError(f"Unknown pipeline '{name}'. Valid values: all, {', '.join(PIPELINE_RUNNERS.keys())}")
    if name == "bulk_sender":
        return [await runner(session_factory, max_seconds=15, trigger=trigger)]
    return [await runner(session_factory, trigger=trigger)]


async def run_inline_tick(session_factory, interval_seconds: float = 10.0) -> List[Dict[str, Any]]:
    """Run all pipelines whose cadence elapsed (called by bulk_sender.inline_worker_loop)."""
    now_mono = time.monotonic()
    cadences = _cadence_map()
    inline_cadences = {
        "bulk_sender": max(10, int(interval_seconds)),
        "webhook_dispatcher": 15,
        "broadcast_dispatcher": 30,
        "campaign_scheduler": 60,
        "ai_email_analysis": 120,
        "mailbox_sync": cadences["mailbox_sync"],
        "daily_maintenance": 86400,
    }
    executed: List[Dict[str, Any]] = []
    for name, every in inline_cadences.items():
        last = _last_tick_ts.get(name)
        if last is not None and (now_mono - last) < every:
            continue
        if name == "bulk_sender":
            executed.append(await run_bulk_sender(session_factory, max_seconds=max(5, int(interval_seconds)), trigger="inline"))
        else:
            executed.append(await PIPELINE_RUNNERS[name](session_factory, trigger="inline"))
    return executed


async def get_pipeline_snapshot(db, workspace_id=None) -> Dict[str, Any]:
    """Return full status snapshot of all 7 pipelines + live DB queue depths."""
    from app.services.event_bus import _broker_reachable

    cadences = _cadence_map()
    now = datetime.utcnow()
    since_24h = now - timedelta(hours=24)

    pipelines = []
    for name in PIPELINE_RUNNERS:
        st = dict(_ensure_state(name))
        st["cadence_seconds"] = cadences.get(name, 60)
        try:
            recent_rows = (
                await db.execute(
                    select(PipelineRun)
                    .where(PipelineRun.pipeline_name == name)
                    .order_by(PipelineRun.started_at.desc())
                    .limit(5)
                )
            ).scalars().all()
            st["recent_runs"] = [
                {
                    "id": str(r.id),
                    "status": r.status,
                    "trigger": r.trigger,
                    "duration_ms": r.duration_ms,
                    "result": r.result_json,
                    "error": r.error_message,
                    "started_at": r.started_at.isoformat() if r.started_at else None,
                    "completed_at": r.completed_at.isoformat() if r.completed_at else None,
                }
                for r in recent_rows
            ]
            if not st["last_run_at"] and recent_rows:
                top = recent_rows[0]
                st["last_run_at"] = top.completed_at.isoformat() if top.completed_at else None
                st["last_status"] = top.status
                st["last_duration_ms"] = top.duration_ms
                st["last_result"] = top.result_json
                st["last_error"] = top.error_message
                st["last_trigger"] = top.trigger
        except Exception:
            st["recent_runs"] = []
        pipelines.append(st)

    def _ws(stmt, model):
        return stmt.where(model.workspace_id == workspace_id) if workspace_id else stmt

    emails_queued = (await db.execute(_ws(select(func.count(Email.id)).where(Email.status == EmailStatus.QUEUED, (Email.scheduled_at.is_(None)) | (Email.scheduled_at <= now)), Email))).scalar() or 0
    emails_scheduled_future = (await db.execute(_ws(select(func.count(Email.id)).where(Email.status == EmailStatus.QUEUED, Email.scheduled_at > now), Email))).scalar() or 0
    emails_sending = (await db.execute(_ws(select(func.count(Email.id)).where(Email.status == EmailStatus.SENDING), Email))).scalar() or 0
    emails_sent_24h = (await db.execute(_ws(select(func.count(Email.id)).where(Email.status.in_([EmailStatus.SENT, EmailStatus.DELIVERED]), Email.sent_at >= since_24h), Email))).scalar() or 0
    emails_bounced_24h = (await db.execute(_ws(select(func.count(Email.id)).where(Email.status == EmailStatus.BOUNCED, Email.failed_at >= since_24h), Email))).scalar() or 0
    emails_failed_24h = (await db.execute(_ws(select(func.count(Email.id)).where(Email.status == EmailStatus.FAILED, Email.failed_at >= since_24h, Email.cancelled_at.is_(None)), Email))).scalar() or 0
    webhooks_queued = (await db.execute(_ws(select(func.count(WebhookDelivery.id)).where(WebhookDelivery.status == "QUEUED"), WebhookDelivery))).scalar() or 0
    webhooks_failed = (await db.execute(_ws(select(func.count(WebhookDelivery.id)).where(WebhookDelivery.status == "FAILED"), WebhookDelivery))).scalar() or 0
    mailboxes_active = (await db.execute(_ws(select(func.count(Mailbox.id)).where(Mailbox.is_active == True), Mailbox))).scalar() or 0  # noqa: E712
    mailboxes_sync_failed = (await db.execute(_ws(select(func.count(Mailbox.id)).where(Mailbox.is_active == True, Mailbox.sync_status == "FAILED"), Mailbox))).scalar() or 0  # noqa: E712
    unanalyzed_stmt = select(func.count(EmailMessage.id)).outerjoin(EmailAnalysis, EmailAnalysis.email_message_id == EmailMessage.id).where(EmailAnalysis.id.is_(None))
    if workspace_id:
        unanalyzed_stmt = unanalyzed_stmt.where(EmailMessage.workspace_id == workspace_id)
    emails_unanalyzed = (await db.execute(unanalyzed_stmt)).scalar() or 0
    broadcasts_scheduled = (await db.execute(_ws(select(func.count(Broadcast.id)).where(Broadcast.status == "SCHEDULED"), Broadcast))).scalar() or 0
    broadcasts_sending = (await db.execute(_ws(select(func.count(Broadcast.id)).where(Broadcast.status == "SENDING"), Broadcast))).scalar() or 0
    active_campaigns = (await db.execute(_ws(select(func.count(Campaign.id)).where(Campaign.status == CampaignStatus.ACTIVE), Campaign))).scalar() or 0

    return {
        "broker_mode": "celery" if _broker_reachable() else "inline",
        "timestamp": now.isoformat(),
        "pipelines": pipelines,
        "queues": {
            "emails_queued": emails_queued,
            "emails_scheduled_future": emails_scheduled_future,
            "emails_sending": emails_sending,
            "emails_sent_24h": emails_sent_24h,
            "emails_bounced_24h": emails_bounced_24h,
            "emails_failed_24h": emails_failed_24h,
            "webhooks_queued": webhooks_queued,
            "webhooks_failed": webhooks_failed,
            "mailboxes_active": mailboxes_active,
            "mailboxes_sync_failed": mailboxes_sync_failed,
            "emails_unanalyzed": emails_unanalyzed,
            "broadcasts_scheduled": broadcasts_scheduled,
            "broadcasts_sending": broadcasts_sending,
            "active_campaigns": active_campaigns,
        },
    }
