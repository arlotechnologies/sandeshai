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
    Company,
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
    def render_template_variables(cls, template: str, lead: Lead, workspace_name: str = "Our Team", company_name: Optional[str] = None) -> str:
        """Render template variables safely (e.g. {{first_name}}, {{company}})."""
        if not template:
            return ""

        replacements = {
            "{{first_name}}": lead.first_name or "there",
            "{{last_name}}": lead.last_name or "",
            "{{full_name}}": lead.full_name or lead.first_name or "there",
            "{{company}}": company_name or getattr(lead, "company_name", None) or "your team",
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
        """Turn due campaign steps into QUEUED Email rows, in bulk.

        Only enqueues: delivery is done by the bulk sender (app.services.bulk_sender), which throttles,
        retries and survives crashes. Leads, suppression and idempotency keys are prefetched per chunk, so
        queuing 50,000 recipients costs a handful of queries instead of several per recipient.
        Enforces: emergency pause, mandatory suppression, mailbox daily caps (own-SMTP mode), idempotency.
        """
        settings = get_settings()
        now = datetime.utcnow()
        totals = {"queued": 0, "rescheduled": 0, "suppressed": 0}
        chunk_size = max(1, settings.bulk_enqueue_chunk)
        tick_cap = max(chunk_size, settings.bulk_enqueue_per_tick)

        cmp_stmt = select(Campaign).where(Campaign.status == CampaignStatus.ACTIVE)
        if workspace_id:
            cmp_stmt = cmp_stmt.where(Campaign.workspace_id == workspace_id)
        active_campaigns = (await db.execute(cmp_stmt)).scalars().all()

        paused: Dict[UUID, bool] = {}
        for campaign in active_campaigns:
            campaign_id = campaign.id  # read before any rollback can expire the object
            try:
                if campaign.workspace_id not in paused:
                    ws = (await db.execute(select(WorkspaceOutreachSettings).where(
                        WorkspaceOutreachSettings.workspace_id == campaign.workspace_id))).scalar_one_or_none()
                    paused[campaign.workspace_id] = bool(ws and ws.emergency_paused)
                if paused[campaign.workspace_id]:
                    logger.info(f"Workspace {campaign.workspace_id} is emergency paused. Skipping campaign {campaign.id}.")
                    continue
                await cls._enqueue_campaign(db, campaign, now, chunk_size, tick_cap, bool(settings.bulk_smtp_host), totals)
            except Exception:
                await db.rollback()
                logger.exception(f"Scheduler failed for campaign {campaign_id}; continuing with the others")
        return totals

    @classmethod
    async def _pick_mailbox(cls, db: AsyncSession, campaign: Campaign, relay: bool) -> Optional[Mailbox]:
        """Campaign's mailbox, else the least-used active workspace mailbox. In relay mode the provider
        quota governs volume, so the per-mailbox daily cap is not applied."""
        def has_room(mb: Mailbox) -> bool:
            return relay or (mb.sent_today or 0) < (mb.daily_limit or 0)

        if campaign.mailbox_id:
            mb = (await db.execute(select(Mailbox).where(Mailbox.id == campaign.mailbox_id, Mailbox.is_active == True))).scalar_one_or_none()
            if mb and has_room(mb):
                return mb
        stmt = select(Mailbox).where(Mailbox.workspace_id == campaign.workspace_id, Mailbox.is_active == True)
        if not relay:
            stmt = stmt.where(Mailbox.sent_today < Mailbox.daily_limit)
        return (await db.execute(stmt.order_by(Mailbox.sent_today.asc()))).scalars().first()

    @classmethod
    async def _enqueue_campaign(cls, db, campaign, now, chunk_size, tick_cap, relay, totals) -> None:
        mailbox = await cls._pick_mailbox(db, campaign, relay)
        if not mailbox:
            logger.info(f"No available active mailbox with remaining capacity for campaign {campaign.id}.")
            return
        sequence = (await db.execute(select(Sequence).where(Sequence.campaign_id == campaign.id)
                                     .order_by(Sequence.created_at.desc()))).scalars().first()
        if not sequence:
            return
        steps = (await db.execute(select(SequenceStep).where(SequenceStep.sequence_id == sequence.id)
                                  .order_by(SequenceStep.order_index.asc()))).scalars().all()
        if not steps:
            return

        app_url = get_settings().app_url
        processed = 0
        while processed < tick_cap:
            limit = chunk_size
            if not relay:
                limit = min(limit, (mailbox.daily_limit or 0) - (mailbox.sent_today or 0))
                if limit <= 0:
                    break
            cleads = (await db.execute(select(CampaignLead).where(
                CampaignLead.campaign_id == campaign.id,
                CampaignLead.status.in_(["PENDING", "WAITING", "ACTIVE"]),
                (CampaignLead.next_action_at == None) | (CampaignLead.next_action_at <= now),
            ).order_by(CampaignLead.id.asc()).limit(limit))).scalars().all()
            if not cleads:
                break
            processed += len(cleads)

            leads = {l.id: l for l in (await db.execute(select(Lead).where(Lead.id.in_([c.lead_id for c in cleads])))).scalars()}
            emails = {l.email.strip().lower() for l in leads.values() if l.email}
            suppressed = set()
            if emails:
                suppressed = {e for (e,) in (await db.execute(select(SuppressionList.email).where(
                    SuppressionList.workspace_id == campaign.workspace_id, SuppressionList.email.in_(emails))))}
            cids = {l.company_id for l in leads.values() if l.company_id}
            companies = {cid: nm for cid, nm in (await db.execute(select(Company.id, Company.name).where(Company.id.in_(cids))))} if cids else {}
            keys = {}
            for c in cleads:
                idx = c.current_step - 1
                if 0 <= idx < len(steps):
                    keys[c.id] = f"cmp-{campaign.id}-lead-{c.lead_id}-step-{steps[idx].order_index}"
            existing = {k for (k,) in (await db.execute(select(Email.idempotency_key).where(Email.idempotency_key.in_(list(keys.values())))))} if keys else set()

            new_emails = []
            for clead in cleads:
                lead = leads.get(clead.lead_id)
                if not lead or not lead.email:
                    clead.status, clead.stop_reason = "FAILED", "Missing email"
                    continue
                norm = lead.email.strip().lower()
                if norm in suppressed:
                    clead.status, clead.stop_reason, clead.stopped_at = "SUPPRESSED", "Mandatory suppression list match", now
                    totals["suppressed"] += 1
                    db.add(CampaignActivity(workspace_id=campaign.workspace_id, campaign_id=campaign.id, type="LEAD_SUPPRESSED",
                                            description=f"Outreach halted for {norm} due to suppression entry."))
                    continue
                idx = clead.current_step - 1
                if idx >= len(steps):
                    clead.status, clead.completed_at = "COMPLETED", now
                    continue
                step = steps[idx]
                if step.step_type.value == "WAIT":
                    clead.current_step += 1
                    wait_unit = (step.delay_unit or "DAYS").upper()
                    wait_val = step.delay_value if step.delay_value is not None else (step.delay_days or 1)
                    if wait_unit == "HOURS":
                        clead.next_action_at = now + timedelta(hours=wait_val)
                    elif wait_unit == "MINUTES":
                        clead.next_action_at = now + timedelta(minutes=wait_val)
                    else:
                        clead.next_action_at = now + timedelta(days=step.delay_days or wait_val or 1)
                    clead.status = "WAITING"
                    continue
                if step.step_type.value != "EMAIL":
                    clead.current_step += 1  # unsupported step types are skipped, never block the lead
                    continue
                key = keys[clead.id]
                if key in existing:
                    clead.current_step += 1
                    continue
                existing.add(key)

                token = generate_unsubscribe_token(workspace_id=str(campaign.workspace_id), lead_id=str(lead.id), email=lead.email)
                unsub_url = f"{app_url}/unsubscribe/{token}"
                subject = cls.render_template_variables(step.subject_template or "Quick question", lead, company_name=companies.get(lead.company_id))
                if "{{unsubscribe_url}}" in (step.body_template or ""):
                    body = cls.render_template_variables((step.body_template or "").replace("{{unsubscribe_url}}", unsub_url), lead, company_name=companies.get(lead.company_id))
                else:
                    body = f"{cls.render_template_variables(step.body_template or 'Hi {{first_name}},', lead, company_name=companies.get(lead.company_id))}\n\n---\nUnsubscribe: {unsub_url}"
                new_emails.append(Email(
                    workspace_id=campaign.workspace_id, campaign_id=campaign.id, campaign_lead_id=clead.id, lead_id=lead.id,
                    mailbox_id=mailbox.id, sequence_step_id=step.id, subject=subject, body=body, to_email=lead.email,
                    from_email=mailbox.email, status=EmailStatus.QUEUED, idempotency_key=key, scheduled_at=now, queued_at=now,
                    unsubscribe_url=unsub_url, attempt_count=0,
                ))
                clead.status = "QUEUED"

            db.add_all(new_emails)
            mailbox.sent_today = (mailbox.sent_today or 0) + len(new_emails)
            await db.commit()  # one commit per chunk: progress is durable, a crash loses at most one chunk
            totals["queued"] += len(new_emails)
            if len(cleads) < limit:
                break

    @classmethod
    async def reset_daily_mailbox_counts(cls, db: AsyncSession) -> int:
        """Reset daily sent_today counters across all mailboxes."""
        res = await db.execute(select(Mailbox).where(Mailbox.sent_today > 0))
        mailboxes = res.scalars().all()
        for mb in mailboxes:
            mb.sent_today = 0
        await db.commit()
        return len(mailboxes)
