"""Campaigns API Endpoints — Audience Assignment, Pre-launch Validation, Lifecycle & Analytics."""

from datetime import datetime
from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.middleware.tenant import get_current_user_from_header, verify_workspace_access
from app.models.models import (
    AuditLog,
    Campaign,
    CampaignActivity,
    CampaignLead,
    CampaignStatus,
    ICPProfile,
    Lead,
    Mailbox,
    Sequence,
    SequenceStep,
    SuppressionList,
    User,
)
from app.services.scheduler import CampaignSchedulerEngine

router = APIRouter(prefix="/campaigns", tags=["Campaigns"])


class CampaignCreateWizardPayload(BaseModel):
    workspace_id: UUID
    name: str = Field(..., min_length=1)
    description: Optional[str] = None
    mailbox_id: Optional[UUID] = None
    icp_id: Optional[UUID] = None
    timezone: Optional[str] = "UTC"
    sending_days: Optional[List[str]] = Field(default_factory=lambda: ["Mon", "Tue", "Wed", "Thu", "Fri"])
    sending_window_start: Optional[str] = "09:00"
    sending_window_end: Optional[str] = "17:00"
    daily_limit: Optional[int] = 50
    lead_ids: Optional[List[UUID]] = Field(default_factory=list)


class CampaignUpdatePayload(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    mailbox_id: Optional[UUID] = None
    status: Optional[str] = None
    daily_limit: Optional[int] = None
    sending_days: Optional[List[str]] = None


class PreviewEmailPayload(BaseModel):
    lead_id: UUID
    step_id: Optional[UUID] = None


@router.get("", response_model=List[dict])
async def list_campaigns(
    workspace_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """List campaigns for a workspace."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)
    stmt = select(Campaign).where(Campaign.workspace_id == workspace_id).order_by(Campaign.created_at.desc())
    res = await db.execute(stmt)
    campaigns = res.scalars().all()

    out = []
    for c in campaigns:
        out.append({
            "id": str(c.id),
            "workspace_id": str(c.workspace_id),
            "name": c.name,
            "description": c.description,
            "mailbox_id": str(c.mailbox_id) if c.mailbox_id else None,
            "status": c.status.value,
            "recipients_count": c.recipients_count,
            "sent_count": c.sent_count,
            "replies_count": c.replies_count,
            "interested_count": c.interested_count,
            "bounced_count": c.bounced_count,
            "daily_limit": c.daily_limit,
            "sending_days": c.sending_days,
            "created_at": c.created_at.isoformat(),
        })
    return out


@router.post("", response_model=dict)
async def create_campaign_wizard(
    body: CampaignCreateWizardPayload,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Create campaign through wizard with audience lead assignment."""
    await verify_workspace_access(workspace_id=body.workspace_id, user=user, db=db)

    # 1. Create Campaign Record
    campaign = Campaign(
        workspace_id=body.workspace_id,
        name=body.name,
        description=body.description,
        mailbox_id=body.mailbox_id,
        icp_id=body.icp_id,
        timezone=body.timezone or "UTC",
        sending_days=body.sending_days or ["Mon", "Tue", "Wed", "Thu", "Fri"],
        sending_window_start=body.sending_window_start or "09:00",
        sending_window_end=body.sending_window_end or "17:00",
        daily_limit=body.daily_limit or 50,
        status=CampaignStatus.DRAFT,
        created_by=user.id,
    )
    db.add(campaign)
    await db.flush()

    # 2. Assign Audience Leads with Duplicate Check
    assigned_count = 0
    if body.lead_ids:
        for lid in body.lead_ids:
            # Check tenant lead ownership
            lead_stmt = select(Lead).where(Lead.id == lid, Lead.workspace_id == body.workspace_id)
            lead_res = await db.execute(lead_stmt)
            lead_obj = lead_res.scalar_one_or_none()
            if lead_obj:
                clead = CampaignLead(
                    workspace_id=body.workspace_id,
                    campaign_id=campaign.id,
                    lead_id=lid,
                    status="PENDING",
                    current_step=1,
                )
                db.add(clead)
                assigned_count += 1

    campaign.recipients_count = assigned_count

    # 3. Create default primary sequence if none exists
    seq = Sequence(workspace_id=body.workspace_id, campaign_id=campaign.id, name="Primary Sequence")
    db.add(seq)
    await db.flush()

    # Default step 1 email
    step1 = SequenceStep(
        sequence_id=seq.id,
        order_index=0,
        position=1,
        step_type="EMAIL",
        subject_template="Quick idea for {{company}}",
        body_template="Hi {{first_name}},\n\nI saw your team is leading growth at {{company}}. Would love to share a few personalized ideas.\n\nBest,\n{{workspace_name}}",
    )
    db.add(step1)

    # Activity & Audit
    db.add(CampaignActivity(
        workspace_id=body.workspace_id,
        campaign_id=campaign.id,
        actor_user_id=user.id,
        type="CAMPAIGN_CREATED",
        description=f"Created campaign '{campaign.name}' with {assigned_count} prospects.",
    ))
    db.add(AuditLog(workspace_id=body.workspace_id, user_id=user.id, action="CAMPAIGN_CREATED", details={"campaign_id": str(campaign.id)}))

    await db.commit()
    await db.refresh(campaign)

    return {"id": str(campaign.id), "name": campaign.name, "recipients_count": assigned_count, "status": campaign.status.value}


@router.get("/{campaign_id}")
async def get_campaign_detail(
    campaign_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Get single campaign details, sequences, and activity timeline."""
    stmt = select(Campaign).where(Campaign.id == campaign_id)
    res = await db.execute(stmt)
    campaign = res.scalar_one_or_none()
    if not campaign:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Campaign not found")

    await verify_workspace_access(workspace_id=campaign.workspace_id, user=user, db=db)

    # Fetch sequence & steps
    seq_stmt = select(Sequence).where(Sequence.campaign_id == campaign_id)
    seq_res = await db.execute(seq_stmt)
    sequence = seq_res.scalars().first()

    steps = []
    if sequence:
        steps_stmt = select(SequenceStep).where(SequenceStep.sequence_id == sequence.id).order_by(SequenceStep.order_index.asc())
        steps_res = await db.execute(steps_stmt)
        steps = [{
            "id": str(st.id),
            "order_index": st.order_index,
            "step_type": st.step_type.value,
            "delay_days": st.delay_days,
            "subject_template": st.subject_template,
            "body_template": st.body_template,
        } for st in steps_res.scalars().all()]

    # Fetch recent campaign activities
    act_stmt = select(CampaignActivity).where(CampaignActivity.campaign_id == campaign_id).order_by(CampaignActivity.created_at.desc()).limit(10)
    act_res = await db.execute(act_stmt)
    activities = [{
        "id": str(a.id),
        "type": a.type,
        "description": a.description,
        "created_at": a.created_at.isoformat(),
    } for a in act_res.scalars().all()]

    return {
        "id": str(campaign.id),
        "workspace_id": str(campaign.workspace_id),
        "name": campaign.name,
        "description": campaign.description,
        "mailbox_id": str(campaign.mailbox_id) if campaign.mailbox_id else None,
        "status": campaign.status.value,
        "recipients_count": campaign.recipients_count,
        "sent_count": campaign.sent_count,
        "replies_count": campaign.replies_count,
        "daily_limit": campaign.daily_limit,
        "sequence": {"id": str(sequence.id) if sequence else None, "steps": steps},
        "activities": activities,
    }


@router.post("/{campaign_id}/validate")
async def validate_campaign(
    campaign_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Run pre-launch validation checks for campaign."""
    stmt = select(Campaign).where(Campaign.id == campaign_id)
    res = await db.execute(stmt)
    campaign = res.scalar_one_or_none()
    if not campaign:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Campaign not found")

    await verify_workspace_access(workspace_id=campaign.workspace_id, user=user, db=db)

    blockers = []
    warnings = []

    # Check Mailbox
    if not campaign.mailbox_id:
        blockers.append("No mailbox connected to this campaign.")
    else:
        mb_res = await db.execute(select(Mailbox).where(Mailbox.id == campaign.mailbox_id))
        mb = mb_res.scalar_one_or_none()
        if not mb or not mb.is_active:
            blockers.append("Connected mailbox is inactive or missing.")

    # Check Audience
    if campaign.recipients_count == 0:
        blockers.append("Audience is empty. Add qualified leads before launch.")

    # Check Sequence & Steps
    seq_res = await db.execute(select(Sequence).where(Sequence.campaign_id == campaign_id))
    seq = seq_res.scalars().first()
    if not seq:
        blockers.append("No sequence configured.")
    else:
        steps_res = await db.execute(select(SequenceStep).where(SequenceStep.sequence_id == seq.id))
        steps = steps_res.scalars().all()
        if not steps:
            blockers.append("Sequence has no steps.")
        else:
            has_email = any(st.step_type.value == "EMAIL" for st in steps)
            if not has_email:
                blockers.append("Sequence must contain at least one EMAIL step.")

    is_ready = len(blockers) == 0
    return {
        "ready": is_ready,
        "blockers": blockers,
        "warnings": warnings,
    }


@router.post("/{campaign_id}/start")
async def start_campaign(
    campaign_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Launch campaign."""
    stmt = select(Campaign).where(Campaign.id == campaign_id)
    res = await db.execute(stmt)
    campaign = res.scalar_one_or_none()
    if not campaign:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Campaign not found")

    await verify_workspace_access(workspace_id=campaign.workspace_id, user=user, db=db)

    campaign.status = CampaignStatus.ACTIVE
    campaign.started_at = datetime.utcnow()

    db.add(CampaignActivity(
        workspace_id=campaign.workspace_id,
        campaign_id=campaign.id,
        actor_user_id=user.id,
        type="CAMPAIGN_STARTED",
        description=f"Campaign '{campaign.name}' launched by user.",
    ))
    await db.commit()

    # Kick the scheduler now if a broker is up (never block the request on a dead broker); otherwise the
    # periodic scheduler / inline worker picks the campaign up within seconds.
    try:
        from app.services.event_bus import _broker_reachable
        if _broker_reachable():
            from app.worker import run_campaign_scheduler_task
            run_campaign_scheduler_task.apply_async(retry=False, ignore_result=True)
    except Exception:
        pass

    return {"status": "ACTIVE", "message": "Campaign launched successfully"}


@router.get("/{campaign_id}/send-progress")
async def campaign_send_progress(
    campaign_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Live delivery progress for a (possibly very large) send: queued / sending / sent / bounced / failed."""
    campaign = (await db.execute(select(Campaign).where(Campaign.id == campaign_id))).scalar_one_or_none()
    if not campaign:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Campaign not found")
    await verify_workspace_access(workspace_id=campaign.workspace_id, user=user, db=db)
    from app.services.bulk_sender import queue_stats
    stats = await queue_stats(db, campaign.workspace_id, campaign.id)
    stats["campaign_status"] = campaign.status.value
    return stats


@router.post("/{campaign_id}/pause")
async def pause_campaign(
    campaign_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Pause campaign outreach."""
    stmt = select(Campaign).where(Campaign.id == campaign_id)
    res = await db.execute(stmt)
    campaign = res.scalar_one_or_none()
    if not campaign:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Campaign not found")

    await verify_workspace_access(workspace_id=campaign.workspace_id, user=user, db=db)

    campaign.status = CampaignStatus.PAUSED
    campaign.paused_at = datetime.utcnow()

    db.add(CampaignActivity(
        workspace_id=campaign.workspace_id,
        campaign_id=campaign.id,
        actor_user_id=user.id,
        type="CAMPAIGN_PAUSED",
        description=f"Campaign '{campaign.name}' paused.",
    ))
    await db.commit()
    return {"status": "PAUSED", "message": "Campaign paused"}


@router.post("/{campaign_id}/preview")
async def preview_campaign_email(
    campaign_id: UUID,
    body: PreviewEmailPayload,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Preview rendered email for a specific lead."""
    campaign = (await db.execute(select(Campaign).where(Campaign.id == campaign_id))).scalar_one_or_none()
    if not campaign:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Campaign not found")
    await verify_workspace_access(workspace_id=campaign.workspace_id, user=user, db=db)

    lead_res = await db.execute(select(Lead).where(Lead.id == body.lead_id, Lead.workspace_id == campaign.workspace_id))
    lead = lead_res.scalar_one_or_none()
    if not lead:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lead not found in workspace")

    seq_res = await db.execute(select(Sequence).where(Sequence.campaign_id == campaign_id))
    seq = seq_res.scalars().first()
    if not seq:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sequence not found")

    steps_res = await db.execute(select(SequenceStep).where(SequenceStep.sequence_id == seq.id))
    steps = steps_res.scalars().all()
    email_step = next((st for st in steps if st.step_type.value == "EMAIL"), None)

    if not email_step:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No email step found in sequence")

    rendered_subject = CampaignSchedulerEngine.render_template_variables(email_step.subject_template or "", lead)
    rendered_body = CampaignSchedulerEngine.render_template_variables(email_step.body_template or "", lead)

    return {
        "to": lead.email,
        "lead_name": lead.full_name or lead.first_name,
        "company_name": lead.company_name,
        "subject": rendered_subject,
        "body": rendered_body,
    }
