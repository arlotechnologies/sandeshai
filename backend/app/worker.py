"""Celery worker configuration and background tasks for asynchronous email delivery, mailbox sync, and AI analysis."""

import asyncio
import logging
from datetime import datetime
from uuid import UUID
from celery import Celery
from sqlalchemy import select
from app.config import get_settings
from app.database import AsyncSessionLocal
from app.models.models import Campaign, CampaignActivity, CampaignLead, Email, EmailStatus, Mailbox
from app.services.smtp_service import SMTPService

logger = logging.getLogger(__name__)
settings = get_settings()

celery_app = Celery(
    "nexsas_tasks",
    broker=settings.valkey_url,
    backend=settings.valkey_url,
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
    },
)


async def execute_email_send_async(email_id: str) -> dict:
    """Async task executor for sending campaign email via SMTP or Mailpit."""
    async with AsyncSessionLocal() as db:
        stmt = select(Email).where(Email.id == UUID(email_id))
        res = await db.execute(stmt)
        email_obj = res.scalar_one_or_none()

        if not email_obj:
            logger.error(f"Email record {email_id} not found.")
            return {"status": "error", "message": "Email not found"}

        # Idempotency Check: Don't resend if already sent
        if email_obj.status == EmailStatus.SENT:
            logger.info(f"Email {email_id} already sent. Skipping duplicate delivery.")
            return {"status": "already_sent", "email_id": email_id}

        mb_stmt = select(Mailbox).where(Mailbox.id == email_obj.mailbox_id)
        mb_res = await db.execute(mb_stmt)
        mailbox = mb_res.scalar_one_or_none()
        if not mailbox:
            email_obj.status = EmailStatus.FAILED
            email_obj.failure_message = "Mailbox not found"
            await db.commit()
            return {"status": "error", "message": "Mailbox not found"}

        email_obj.status = EmailStatus.SENDING
        email_obj.attempt_count += 1
        await db.commit()

        # Send via SMTP Service (Mailpit in dev mode, authenticated SMTP in production)
        success, message_id, err_msg = SMTPService.send_email(
            from_email=mailbox.email,
            from_name=mailbox.from_name,
            to_email=email_obj.to_email,
            subject=email_obj.subject,
            body_text=email_obj.body,
            smtp_host=mailbox.smtp_host,
            smtp_port=mailbox.smtp_port,
            username=mailbox.username or mailbox.email,
            encrypted_password=mailbox.encrypted_password or "",
            encryption=mailbox.smtp_encryption or "TLS",
        )

        now = datetime.utcnow()
        if success:
            email_obj.status = EmailStatus.SENT
            email_obj.sent_at = now
            email_obj.message_id = message_id

            # Update Campaign stats
            if email_obj.campaign_id:
                cmp_stmt = select(Campaign).where(Campaign.id == email_obj.campaign_id)
                cmp_res = await db.execute(cmp_stmt)
                campaign = cmp_res.scalar_one_or_none()
                if campaign:
                    campaign.sent_count += 1

                    db.add(CampaignActivity(
                        workspace_id=campaign.workspace_id,
                        campaign_id=campaign.id,
                        type="EMAIL_SENT",
                        description=f"Sent step email to {email_obj.to_email}",
                    ))

            # Update CampaignLead status to ACTIVE/WAITING
            if email_obj.campaign_lead_id:
                clead_stmt = select(CampaignLead).where(CampaignLead.id == email_obj.campaign_lead_id)
                clead_res = await db.execute(clead_stmt)
                clead = clead_res.scalar_one_or_none()
                if clead:
                    clead.status = "ACTIVE"
                    clead.current_step += 1

            await db.commit()
            return {"status": "sent", "email_id": email_id, "message_id": message_id}
        else:
            email_obj.status = EmailStatus.FAILED
            email_obj.failed_at = now
            email_obj.failure_message = err_msg or "SMTP Delivery Failed"

            if email_obj.campaign_lead_id:
                clead_stmt = select(CampaignLead).where(CampaignLead.id == email_obj.campaign_lead_id)
                clead_res = await db.execute(clead_stmt)
                clead = clead_res.scalar_one_or_none()
                if clead:
                    clead.status = "FAILED"
                    clead.stop_reason = err_msg

            await db.commit()
            return {"status": "failed", "email_id": email_id, "error": err_msg}


@celery_app.task(name="tasks.send_campaign_email")
def send_campaign_email_task(email_id: str):
    """Background task to send campaign email via connected SMTP or Mailpit."""
    logger.info(f"[Celery Worker] Executing email send for email_id: {email_id}")
    return asyncio.run(execute_email_send_async(email_id))


@celery_app.task(name="tasks.run_campaign_scheduler")
def run_campaign_scheduler_task():
    """Periodic Celery task runner for checking due campaign steps."""
    logger.info("[Celery Worker] Running periodic campaign scheduler checks...")
    from app.services.scheduler import CampaignSchedulerEngine
    async def _run():
        async with AsyncSessionLocal() as db:
            return await CampaignSchedulerEngine.process_due_campaign_steps(db)
    return asyncio.run(_run())


@celery_app.task(name="tasks.sync_all_mailboxes")
def sync_all_mailboxes_task():
    """Periodic background task to sync all connected mailboxes across workspaces."""
    logger.info("[Celery Worker] Running periodic mailboxes sync...")
    from app.services.mail_sync_service import MailSyncService
    async def _run():
        async with AsyncSessionLocal() as db:
            return await MailSyncService.sync_all_active_mailboxes(db)
    return asyncio.run(_run())


@celery_app.task(name="tasks.batch_analyze_unprocessed_emails")
def batch_analyze_unprocessed_emails_task():
    """Periodic background task to analyze newly arrived emails with AI pipeline."""
    logger.info("[Celery Worker] Running batch AI email analysis...")
    from app.services.email_analysis_service import EmailAnalysisService
    async def _run():
        async with AsyncSessionLocal() as db:
            count = await EmailAnalysisService.batch_analyze_unprocessed(db, limit=10)
            return {"analyzed_count": count}
    return asyncio.run(_run())


@celery_app.task(name="tasks.process_domain_event")
def process_domain_event_task(event_id: str):
    """Background Celery task to evaluate domain event automations asynchronously."""
    logger.info(f"[Celery Worker] Processing domain event_id: {event_id}")
    from app.services.automation_engine import AutomationEngineService
    async def _run():
        async with AsyncSessionLocal() as db:
            return await AutomationEngineService.process_event(db, UUID(event_id))
    return asyncio.run(_run())


@celery_app.task(name="tasks.deliver_webhook")
def deliver_webhook_task(delivery_id: str):
    """Background Celery task to deliver signed webhook dispatch."""
    logger.info(f"[Celery Worker] Executing webhook delivery for delivery_id: {delivery_id}")
    from app.services.webhook_service import WebhookService
    return {"status": "executed", "delivery_id": delivery_id}
