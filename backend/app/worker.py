"""Celery worker configuration and background tasks for asynchronous email delivery, mailbox sync, and AI analysis."""

import asyncio
import logging
from datetime import datetime
from uuid import UUID
from celery import Celery
from sqlalchemy import select
from app.config import get_settings
from app.database import task_session
from app.models.models import Campaign, CampaignActivity, CampaignLead, Email, EmailStatus, Event, Mailbox, WebhookDelivery, WebhookEndpoint
from app.services.smtp_service import SMTPService

logger = logging.getLogger(__name__)
settings = get_settings()

_broker_url = settings.valkey_url
if _broker_url.startswith("valkey://"):
    _broker_url = "redis://" + _broker_url[len("valkey://"):]

celery_app = Celery(
    "nexsas_tasks",
    broker=_broker_url,
    backend=_broker_url,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    beat_schedule={
        "sync-all-mailboxes-every-5-min": {
            "task": "tasks.sync_all_mailboxes",
            "schedule": 300.0, # 5 minutes
        },
        "batch-ai-analysis-every-2-min": {
            "task": "tasks.batch_analyze_unprocessed_emails",
            "schedule": 120.0, # 2 minutes
        },
        "campaign-scheduler-every-min": {
            "task": "tasks.run_campaign_scheduler",
            "schedule": 60.0, # 1 minute
        },
        "broadcast-dispatcher-every-30s": {
            "task": "tasks.dispatch_scheduled_broadcasts",
            "schedule": 30.0,
        },
        "webhook-dispatch": {
            "task": "tasks.dispatch_webhooks",
            "schedule": 15.0,
        },
        "bulk-send-cycle": {
            "task": "tasks.run_send_cycle",
            "schedule": float(settings.bulk_cycle_seconds),
        },
        "reset-daily-mailbox-limits": {
            "task": "tasks.reset_daily_mailbox_limits",
            "schedule": 86400.0, # 24 hours
        },
    },
)


async def execute_email_send_async(email_id: str) -> dict:
    """Send one specific queued email through the same pipeline as bulk sends (kept for manual 'send now')."""
    from app.services import bulk_sender
    async with task_session() as db:
        ids = [UUID(email_id)]
        claimed = await bulk_sender.claim_batch(db, 1, only_ids=ids)
        if not claimed:
            return {"status": "skipped", "email_id": email_id, "reason": "not queued or already handled"}
        stats = await bulk_sender.process_batch(db, claimed)
        return {"status": "processed", "email_id": email_id, **stats}


@celery_app.task(name="tasks.send_campaign_email")
def send_campaign_email_task(email_id: str):
    """Compatibility shim: queued emails are drained by tasks.run_send_cycle; this just sends one now."""
    return asyncio.run(execute_email_send_async(email_id))


@celery_app.task(name="tasks.run_send_cycle", soft_time_limit=120, time_limit=150)
def run_send_cycle_task():
    """Drain due queued emails for up to bulk_cycle_seconds. Safe to overlap: claims are exclusive."""
    from app.services import pipeline_runner
    return asyncio.run(pipeline_runner.run_bulk_sender(task_session, trigger="celery"))


@celery_app.task(name="tasks.dispatch_scheduled_broadcasts", soft_time_limit=60, time_limit=90)
def dispatch_scheduled_broadcasts_task():
    """Dispatch scheduled Resend-style broadcasts and finalize completed ones."""
    from app.services import pipeline_runner
    return asyncio.run(pipeline_runner.run_broadcast_dispatcher(task_session, trigger="celery"))


@celery_app.task(name="tasks.dispatch_webhooks", soft_time_limit=60, time_limit=90)
def dispatch_webhooks_task():
    """Deliver queued email-event webhooks (retries with backoff are handled inside)."""
    from app.services import pipeline_runner
    return asyncio.run(pipeline_runner.run_webhook_dispatcher(task_session, trigger="celery"))


@celery_app.task(name="tasks.run_campaign_scheduler")
def run_campaign_scheduler_task():
    """Periodic Celery task runner for checking due campaign steps."""
    logger.info("[Celery Worker] Running periodic campaign scheduler checks...")
    from app.services import pipeline_runner
    return asyncio.run(pipeline_runner.run_campaign_scheduler(task_session, trigger="celery"))


@celery_app.task(name="tasks.reset_daily_mailbox_limits")
def reset_daily_mailbox_limits_task():
    """Daily Celery task to reset mailbox sent_today counters and run maintenance."""
    logger.info("[Celery Worker] Running daily maintenance pipeline...")
    from app.services import pipeline_runner
    return asyncio.run(pipeline_runner.run_daily_maintenance(task_session, trigger="celery"))


@celery_app.task(name="tasks.sync_all_mailboxes")
def sync_all_mailboxes_task():
    """Periodic background task to sync all connected mailboxes across workspaces."""
    logger.info("[Celery Worker] Running periodic mailboxes sync...")
    from app.services import pipeline_runner
    return asyncio.run(pipeline_runner.run_mailbox_sync(task_session, trigger="celery"))


@celery_app.task(name="tasks.batch_analyze_unprocessed_emails")
def batch_analyze_unprocessed_emails_task():
    """Periodic background task to analyze newly arrived emails with AI pipeline."""
    logger.info("[Celery Worker] Running batch AI email analysis...")
    from app.services import pipeline_runner
    return asyncio.run(pipeline_runner.run_ai_email_analysis(task_session, trigger="celery"))


@celery_app.task(name="tasks.process_domain_event")
def process_domain_event_task(event_id: str):
    """Background Celery task to evaluate domain event automations asynchronously."""
    logger.info(f"[Celery Worker] Processing domain event_id: {event_id}")
    from app.services.automation_engine import AutomationEngineService
    async def _run():
        async with task_session() as db:
            return await AutomationEngineService.process_event(db, UUID(event_id))
    return asyncio.run(_run())


@celery_app.task(name="tasks.deliver_webhook")
def deliver_webhook_task(delivery_id: str):
    """Background Celery task to deliver signed webhook dispatch."""
    logger.info(f"[Celery Worker] Executing webhook delivery for delivery_id: {delivery_id}")
    from app.services.webhook_service import WebhookService

    async def _run():
        async with task_session() as db:
            del_res = await db.execute(select(WebhookDelivery).where(WebhookDelivery.id == UUID(delivery_id)))
            delivery = del_res.scalar_one_or_none()
            if not delivery:
                return {"status": "error", "message": "Delivery record not found"}

            ep_res = await db.execute(select(WebhookEndpoint).where(WebhookEndpoint.id == delivery.webhook_endpoint_id))
            endpoint = ep_res.scalar_one_or_none()
            if not endpoint or endpoint.status != "ACTIVE":
                delivery.status = "FAILED"
                await db.commit()
                return {"status": "error", "message": "Webhook endpoint inactive or missing"}

            event = None
            if delivery.event_id:
                ev_res = await db.execute(select(Event).where(Event.id == delivery.event_id))
                event = ev_res.scalar_one_or_none()

            success, http_status, _resp = await WebhookService.deliver_webhook(
                target_url=endpoint.url,
                secret_or_encrypted=endpoint.secret_encrypted,
                event_id=str(event.id) if event else delivery_id,
                event_type=event.type if event else "webhook.dispatch",
                workspace_id=str(delivery.workspace_id),
                payload=event.payload if event and event.payload else {},
                allow_dev_localhost=(settings.env_name == "development"),
            )

            delivery.attempt_count = (delivery.attempt_count or 0) + 1
            delivery.last_attempt_at = datetime.utcnow()
            delivery.http_status = http_status
            delivery.status = "DELIVERED" if success else "FAILED"
            await db.commit()
            return {"status": delivery.status, "delivery_id": delivery_id, "http_status": http_status}

    return asyncio.run(_run())
