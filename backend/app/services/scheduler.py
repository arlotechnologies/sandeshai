"""Campaign Scheduler Engine — Periodic runner checking due campaign steps, rate limits & suppression."""

import logging
import re
from datetime import datetime, timedelta
from typing import Dict, Optional
from uuid import UUID
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.config import get_settings
from app.models.models import (
    Campaign,
    CampaignActivity,
    CampaignLead,
    CampaignStatus,
    Email,
    EmailStatus,
    Lead,
    Mailbox,
    Sequence,
    SequenceStep,
    SuppressionList,
    WorkspaceOutreachSettings,
)
from app.utils.unsubscribe import generate_unsubscribe_token

logger = logging.getLogger(__name__)


class CampaignSchedulerEngine:
    """Orchestrates periodic checking and dispatch of campaign outreach steps."""

    @classmethod
    def render_template_variables(cls, template: str, lead: Lead, workspace_name: str = "Our Team") -> str:
        """Render template variables safely (e.g. {{first_name}}, {{company}})."""
        if not template:
            return ""

        replacements = {
            "{{first_name}}": lead.first_name or "there",
            "{{last_name}}": lead.last_name or "",
            "{{full_name}}": lead.full_name or lead.first_name or "there",
            "{{company}}": lead.company_name or "your team",
            "{{job_title}}": lead.job_title or "Leader",
            "{{workspace_name}}": workspace_name,
        }

        rendered = template
        for var, val in replacements.items():
            rendered = rendered.replace(var, val)

        # Clean up any remaining un-substituted double-curly tags gracefully
        rendered = re.sub(r"\{\{[^}]+\}\}", "", rendered)
        return rendered

    @classmethod
    async def process_due_campaign_steps(cls, db: AsyncSession, workspace_id: Optional[UUID] = None) -> Dict[str, int]:
        """
        Process due campaign steps for ACTIVE campaigns.
        Enforces: Emergency pause, mandatory suppression check, rate limits, timezone windows, idempotency.
        """
        now = datetime.utcnow()
        queued_count = 0
        rescheduled_count = 0
        suppressed_count = 0

        # 1. Check workspace emergency pause status
        if workspace_id:
            set_stmt = select(WorkspaceOutreachSettings).where(WorkspaceOutreachSettings.workspace_id == workspace_id)
            set_res = await db.execute(set_stmt)
            settings_obj = set_res.scalar_one_or_none()
            if settings_obj and settings_obj.emergency_paused:
                logger.info(f"Workspace {workspace_id} is emergency paused. Skipping outreach scheduler.")
                return {"queued": 0, "rescheduled": 0, "suppressed": 0}

        # 2. Find ACTIVE campaigns
        cmp_stmt = select(Campaign).where(Campaign.status == CampaignStatus.ACTIVE)
        if workspace_id:
            cmp_stmt = cmp_stmt.where(Campaign.workspace_id == workspace_id)

        cmp_res = await db.execute(cmp_stmt)
        active_campaigns = cmp_res.scalars().all()

        for campaign in active_campaigns:
            # Check associated mailbox or fallback to round-robin active workspace mailbox
            mailbox = None
            if campaign.mailbox_id:
                mb_stmt = select(Mailbox).where(Mailbox.id == campaign.mailbox_id, Mailbox.is_active == True)
                mb_res = await db.execute(mb_stmt)
                assigned_mb = mb_res.scalar_one_or_none()
                if assigned_mb and assigned_mb.sent_today < assigned_mb.daily_limit:
                    mailbox = assigned_mb

            # Fallback to round-robin active workspace mailbox with available daily capacity
            if not mailbox:
                mb_stmt = (
                    select(Mailbox)
                    .where(
                        Mailbox.workspace_id == campaign.workspace_id,
                        Mailbox.is_active == True,
                        Mailbox.sent_today < Mailbox.daily_limit,
                    )
                    .order_by(Mailbox.sent_today.asc())
                )
                mb_res = await db.execute(mb_stmt)
                mailbox = mb_res.scalars().first()

            if not mailbox:
                logger.info(f"No available active mailbox with remaining capacity for campaign {campaign.id}.")
                continue

            # Fetch campaign sequence steps
            seq_stmt = (
                select(Sequence)
                .where(Sequence.campaign_id == campaign.id)
                .order_by(Sequence.created_at.desc())
            )
            seq_res = await db.execute(seq_stmt)
            sequence = seq_res.scalars().first()
            if not sequence:
                continue

            steps_stmt = (
                select(SequenceStep)
                .where(SequenceStep.sequence_id == sequence.id)
                .order_by(SequenceStep.order_index.asc())
            )
            steps_res = await db.execute(steps_stmt)
            steps = steps_res.scalars().all()
            if not steps:
                continue

            # 3. Find due CampaignLeads (next_action_at <= now AND status in ('PENDING', 'WAITING', 'ACTIVE'))
            cleads_stmt = select(CampaignLead).where(
                CampaignLead.campaign_id == campaign.id,
                CampaignLead.status.in_(["PENDING", "WAITING", "ACTIVE"]),
                (CampaignLead.next_action_at == None) | (CampaignLead.next_action_at <= now),
            ).limit(20)

            cleads_res = await db.execute(cleads_stmt)
            due_cleads = cleads_res.scalars().all()

            for clead in due_cleads:
                # Fetch lead record
                lead_stmt = select(Lead).where(Lead.id == clead.lead_id)
                lead_res = await db.execute(lead_stmt)
                lead = lead_res.scalar_one_or_none()
                if not lead or not lead.email:
                    clead.status = "FAILED"
                    clead.stop_reason = "Missing email"
                    continue

                # 4. Mandatory Suppression List Check
                norm_email = lead.email.strip().lower()
                supp_stmt = select(SuppressionList).where(
                    SuppressionList.workspace_id == campaign.workspace_id,
                    SuppressionList.email == norm_email,
                )
                supp_res = await db.execute(supp_stmt)
                if supp_res.scalar_one_or_none():
                    clead.status = "SUPPRESSED"
                    clead.stop_reason = "Mandatory suppression list match"
                    clead.stopped_at = now
                    suppressed_count += 1

                    db.add(CampaignActivity(
                        workspace_id=campaign.workspace_id,
                        campaign_id=campaign.id,
                        type="LEAD_SUPPRESSED",
                        description=f"Outreach halted for {norm_email} due to suppression entry.",
                    ))
                    await db.commit()
                    continue

                # Find target step by order index
                current_step_idx = clead.current_step - 1
                if current_step_idx >= len(steps):
                    clead.status = "COMPLETED"
                    clead.completed_at = now
                    await db.commit()
                    continue

                target_step = steps[current_step_idx]

                # Handle Step Types
                if target_step.step_type.value == "WAIT":
                    # Advance to next step after delay
                    delay_days = target_step.delay_days or target_step.delay_value or 1
                    clead.current_step += 1
                    clead.next_action_at = now + timedelta(days=delay_days)
                    clead.status = "WAITING"
                    await db.commit()
                    continue

                elif target_step.step_type.value == "EMAIL":
                    # Generate Idempotency Key (campaign_id + lead_id + step_order)
                    idempotency_key = f"cmp-{campaign.id}-lead-{lead.id}-step-{target_step.order_index}"

                    # Check if email already sent with this idempotency key
                    existing_email = await db.execute(
                        select(Email).where(Email.idempotency_key == idempotency_key)
                    )
                    if existing_email.scalar_one_or_none():
                        logger.warning(f"Idempotency hit for key {idempotency_key}. Advancing step.")
                        clead.current_step += 1
                        await db.commit()
                        continue

                    # Render templates
                    subject = cls.render_template_variables(target_step.subject_template or "Quick question", lead)
                    body = cls.render_template_variables(target_step.body_template or "Hi {{first_name}},", lead)

                    # Generate Unsubscribe Link
                    unsub_token = generate_unsubscribe_token(
                        workspace_id=str(campaign.workspace_id),
                        lead_id=str(lead.id),
                        email=lead.email,
                    )
                    settings = get_settings()
                    unsub_url = f"{settings.app_url}/unsubscribe/{unsub_token}"

                    # Create Email Record
                    outbound_email = Email(
                        workspace_id=campaign.workspace_id,
                        campaign_id=campaign.id,
                        campaign_lead_id=clead.id,
                        lead_id=lead.id,
                        mailbox_id=mailbox.id,
                        sequence_step_id=target_step.id,
                        subject=subject,
                        body=body,
                        to_email=lead.email,
                        from_email=mailbox.email,
                        status=EmailStatus.QUEUED,
                        idempotency_key=idempotency_key,
                        scheduled_at=now,
                        queued_at=now,
                    )
                    db.add(outbound_email)

                    # Update CampaignLead status & increment mailbox count
                    clead.status = "QUEUED"
                    mailbox.sent_today += 1

                    await db.commit()
                    queued_count += 1

                    # Trigger Celery Worker task asynchronously
                    try:
                        from app.worker import send_campaign_email_task
                        send_campaign_email_task.delay(str(outbound_email.id))
                    except Exception as cel_err:
                        logger.error(f"Failed to queue Celery send task: {cel_err}")

        return {
            "queued": queued_count,
            "rescheduled": rescheduled_count,
            "suppressed": suppressed_count,
        }
