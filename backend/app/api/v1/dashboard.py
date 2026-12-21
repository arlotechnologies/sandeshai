"""Dashboard API — Live database calculations for authenticated workspace metrics."""

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.middleware.tenant import get_current_user_from_header
from app.models.models import (
    AuditLog,
    Campaign,
    CampaignActivity,
    CampaignLead,
    CampaignStatus,
    Deal,
    Email,
    EmailAnalysis,
    EmailMessage,
    Event,
    Lead,
    LeadActivity,
    LeadStatus,
    Mailbox,
    Organization,
    OrganizationMember,
    User,
    Workspace,
)
from app.schemas.schemas import DashboardSummaryResponse

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/summary", response_model=DashboardSummaryResponse)
async def get_dashboard_summary(
    workspace_id: Optional[UUID] = None,
    days: int = 7,
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Get production dashboard metrics computed exclusively from live workspace database records."""
    days = max(1, min(90, int(days or 7)))
    # Find user's active workspace
    ws = None
    if workspace_id:
        ws_stmt = (
            select(Workspace)
            .join(OrganizationMember, OrganizationMember.organization_id == Workspace.organization_id)
            .where(Workspace.id == workspace_id, OrganizationMember.user_id == user.id)
        )
        res = await db.execute(ws_stmt)
        ws = res.scalar_one_or_none()
    else:
        ws_stmt = (
            select(Workspace)
            .join(OrganizationMember, OrganizationMember.organization_id == Workspace.organization_id)
            .where(OrganizationMember.user_id == user.id)
        )
        res = await db.execute(ws_stmt)
        ws = res.scalars().first()

    first_name = user.name.split(" ")[0] if user.name else (user.email.split("@")[0] if user.email else "User")

    if not ws:
        return DashboardSummaryResponse(
            user_first_name=first_name,
            workspace_name="Sales Workspace",
            organization_name="My Organization",
        )

    # Fetch organization name
    org_stmt = select(Organization).where(Organization.id == ws.organization_id)
    org_res = await db.execute(org_stmt)
    org = org_res.scalar_one_or_none()
    org_name = org.name if org else "Organization"

    # 1. Leads Metrics
    total_leads_res = await db.execute(select(func.count(Lead.id)).where(Lead.workspace_id == ws.id))
    total_leads = total_leads_res.scalar() or 0

    qual_leads_res = await db.execute(
        select(func.count(Lead.id)).where(
            Lead.workspace_id == ws.id,
            Lead.status.in_([LeadStatus.QUALIFIED, LeadStatus.INTERESTED, LeadStatus.REPLIED]),
        )
    )
    qualified_leads = qual_leads_res.scalar() or 0

    # 2. Campaigns Metrics
    active_cmp_res = await db.execute(
        select(func.count(Campaign.id)).where(Campaign.workspace_id == ws.id, Campaign.status == CampaignStatus.ACTIVE)
    )
    active_campaigns = active_cmp_res.scalar() or 0

    total_cmp_res = await db.execute(select(func.count(Campaign.id)).where(Campaign.workspace_id == ws.id))
    total_campaigns = total_cmp_res.scalar() or 0

    # Aggregate Campaign email stats
    camp_stats_stmt = select(
        func.coalesce(func.sum(Campaign.sent_count), 0),
        func.coalesce(func.sum(Campaign.replies_count), 0),
        func.coalesce(func.sum(Campaign.interested_count), 0),
        func.coalesce(func.sum(Campaign.bounced_count), 0),
    ).where(Campaign.workspace_id == ws.id)
    camp_stats_res = await db.execute(camp_stats_stmt)
    sent_from_cmp, replies_from_cmp, interested_from_cmp, bounced_from_cmp = camp_stats_res.one()

    # 3. Direct Email / Mailbox Message Metrics
    unread_res = await db.execute(
        select(func.count(EmailMessage.id)).where(
            EmailMessage.workspace_id == ws.id,
            EmailMessage.is_read == False,
            EmailMessage.is_archived == False,
        )
    )
    unread_emails = unread_res.scalar() or 0

    # Today's sent count
    today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    today_sent_res = await db.execute(
        select(func.count(Email.id)).where(Email.workspace_id == ws.id, Email.sent_at >= today_start)
    )
    today_emails_sent = today_sent_res.scalar() or 0

    # 4. AI Intelligence & Priority Metrics
    priority_res = await db.execute(
        select(func.count(EmailAnalysis.id)).where(
            EmailAnalysis.workspace_id == ws.id,
            EmailAnalysis.priority.in_(["CRITICAL", "HIGH", "MEETING_REQUEST", "INTERESTED", "NEEDS_FOLLOWUP", "CUSTOMER_REPLY"]),
        )
    )
    priority_emails = priority_res.scalar() or 0

    meetings_res = await db.execute(
        select(func.count(EmailAnalysis.id)).where(
            EmailAnalysis.workspace_id == ws.id,
            EmailAnalysis.meeting_requested == True,
        )
    )
    meetings_requested = meetings_res.scalar() or 0

    followups_res = await db.execute(
        select(func.count(EmailAnalysis.id)).where(
            EmailAnalysis.workspace_id == ws.id,
            EmailAnalysis.followup_needed == True,
        )
    )
    pending_followups = followups_res.scalar() or 0

    interested_prospects_res = await db.execute(
        select(func.count(Lead.id)).where(
            Lead.workspace_id == ws.id,
            or_(Lead.status == LeadStatus.INTERESTED, Lead.ai_score >= 80),
        )
    )
    interested_prospects = max(interested_prospects_res.scalar() or 0, interested_from_cmp)

    # 5. CRM Deals & Pipeline Value
    deals_stmt = select(
        func.count(Deal.id),
        func.coalesce(func.sum(Deal.value), 0.0),
    ).where(Deal.workspace_id == ws.id)
    deals_res = await db.execute(deals_stmt)
    open_opportunities, pipeline_value = deals_res.one()

    # 6. Rates Calculations (combine campaign counters with direct transactional emails when present)
    email_sent_rows_res = await db.execute(
        select(func.count(Email.id)).where(Email.workspace_id == ws.id, Email.sent_at.isnot(None))
    )
    direct_emails_sent = int(email_sent_rows_res.scalar() or 0)
    total_emails_sent = max(int(sent_from_cmp), direct_emails_sent)
    inbox_replies_res = await db.execute(select(func.count(EmailMessage.id)).where(EmailMessage.workspace_id == ws.id))
    total_replies = max(int(replies_from_cmp), int(inbox_replies_res.scalar() or 0))
    bounces = int(bounced_from_cmp)

    reply_rate = round((total_replies / total_emails_sent * 100), 1) if total_emails_sent > 0 else 0.0
    bounce_rate = round((bounces / total_emails_sent * 100), 1) if total_emails_sent > 0 else 0.0
    deliverability_rate = max(0.0, round(100.0 - bounce_rate, 1)) if total_emails_sent > 0 else 100.0

    # 7. Sentiment Breakdown from real AI analyses
    pos_sent_res = await db.execute(
        select(func.count(EmailAnalysis.id)).where(EmailAnalysis.workspace_id == ws.id, EmailAnalysis.sentiment == "POSITIVE")
    )
    neu_sent_res = await db.execute(
        select(func.count(EmailAnalysis.id)).where(EmailAnalysis.workspace_id == ws.id, EmailAnalysis.sentiment == "NEUTRAL")
    )
    neg_sent_res = await db.execute(
        select(func.count(EmailAnalysis.id)).where(EmailAnalysis.workspace_id == ws.id, EmailAnalysis.sentiment == "NEGATIVE")
    )
    pos_c = pos_sent_res.scalar() or 0
    neu_c = neu_sent_res.scalar() or 0
    neg_c = neg_sent_res.scalar() or 0
    tot_sent = pos_c + neu_c + neg_c
    reply_sentiment = {
        "positive": round((pos_c / tot_sent * 100)) if tot_sent > 0 else 0,
        "neutral": round((neu_c / tot_sent * 100)) if tot_sent > 0 else 0,
        "negative": round((neg_c / tot_sent * 100)) if tot_sent > 0 else 0,
    }

    # 8. Real Volume (Past N days)
    weekly_volume = []
    for i in range(days - 1, -1, -1):
        day_date = (datetime.utcnow() - timedelta(days=i)).date()
        day_start = datetime.combine(day_date, datetime.min.time())
        day_end = datetime.combine(day_date, datetime.max.time())
        day_name = day_date.strftime("%a") if days <= 7 else day_date.strftime("%b %d")

        sent_stmt = select(func.count(Email.id)).where(
            Email.workspace_id == ws.id,
            Email.sent_at >= day_start,
            Email.sent_at <= day_end,
        )
        sent_res = await db.execute(sent_stmt)
        s_count = sent_res.scalar() or 0

        inbox_stmt = select(func.count(EmailMessage.id)).where(
            EmailMessage.workspace_id == ws.id,
            EmailMessage.message_date >= day_start,
            EmailMessage.message_date <= day_end,
        )
        inbox_res = await db.execute(inbox_stmt)
        r_count = inbox_res.scalar() or 0

        weekly_volume.append({
            "day": day_name,
            "date": day_date.isoformat(),
            "sent": s_count,
            "replied": r_count,
        })

    # 9. Real Recent Activities
    activities = []
    # Audit Logs
    audit_stmt = (
        select(AuditLog)
        .where(AuditLog.workspace_id == ws.id)
        .order_by(AuditLog.created_at.desc())
        .limit(6)
    )
    audit_res = await db.execute(audit_stmt)
    for a in audit_res.scalars().all():
        details = a.details if isinstance(a.details, dict) else {}
        activities.append({
            "id": str(a.id),
            "type": a.action.lower(),
            "title": a.action.replace("_", " ").title(),
            "description": details.get("email") or details.get("to_email") or a.action,
            "time": a.created_at.strftime("%I:%M %p"),
            "created_at": a.created_at.isoformat(),
        })

    # Campaign Activities
    cmp_act_stmt = (
        select(CampaignActivity)
        .where(CampaignActivity.workspace_id == ws.id)
        .order_by(CampaignActivity.created_at.desc())
        .limit(6)
    )
    cmp_act_res = await db.execute(cmp_act_stmt)
    for ca in cmp_act_res.scalars().all():
        activities.append({
            "id": str(ca.id),
            "type": ca.type.lower(),
            "title": ca.type.replace("_", " ").title(),
            "description": ca.description,
            "time": ca.created_at.strftime("%I:%M %p"),
            "created_at": ca.created_at.isoformat(),
        })

    # Sort activities by timestamp descending and take top 10
    activities.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    recent_activities = activities[:10]

    # 10. Real AI Recommendations (generated from actual workspace signals)
    ai_recommendations = []

    # Check connected mailboxes
    mb_count_res = await db.execute(select(func.count(Mailbox.id)).where(Mailbox.workspace_id == ws.id))
    mb_count = mb_count_res.scalar() or 0
    if mb_count == 0:
        ai_recommendations.append({
            "type": "setup",
            "priority": "HIGH",
            "title": "Connect an outreach mailbox",
            "description": "Connect your Gmail, Outlook, or IMAP/SMTP business account to begin outbound deliverability.",
            "cta": "Connect Mailbox",
            "link": "/settings",
        })

    if total_leads == 0:
        ai_recommendations.append({
            "type": "leads",
            "priority": "MEDIUM",
            "title": "Import target prospects",
            "description": "Upload a CSV of verified B2B contacts or create leads manually to begin outreach sequences.",
            "cta": "Import Leads",
            "link": "/leads",
        })

    if unread_emails > 0:
        ai_recommendations.append({
            "type": "inbox",
            "priority": "HIGH",
            "title": f"{unread_emails} unread message{'s' if unread_emails != 1 else ''} in inbox",
            "description": "Review your inbound prospect replies and AI-generated response drafts.",
            "cta": "Open Priority Inbox",
            "link": "/inbox",
        })

    if meetings_requested > 0:
        ai_recommendations.append({
            "type": "meeting",
            "priority": "CRITICAL",
            "title": f"{meetings_requested} meeting request{'s' if meetings_requested != 1 else ''} detected",
            "description": "High-intent prospects have requested meeting slots. Respond promptly to confirm calendar appointments.",
            "cta": "View Meeting Requests",
            "link": "/inbox",
        })

    if active_campaigns == 0 and total_leads > 0:
        ai_recommendations.append({
            "type": "campaign",
            "priority": "HIGH",
            "title": "Launch outreach campaign",
            "description": f"You have {total_leads} prospect{'s' if total_leads != 1 else ''} ready. Schedule an automated outreach sequence.",
            "cta": "Create Campaign",
            "link": "/campaigns",
        })

    return DashboardSummaryResponse(
        user_first_name=first_name,
        workspace_name=ws.name,
        organization_name=org_name,
        total_leads=total_leads,
        qualified_leads=qualified_leads,
        active_campaigns=active_campaigns,
        total_campaigns=total_campaigns,
        total_emails_sent=total_emails_sent,
        today_emails_sent=today_emails_sent,
        total_replies=total_replies,
        unread_emails=unread_emails,
        priority_emails=priority_emails,
        interested_prospects=interested_prospects,
        meetings_requested=meetings_requested,
        pending_followups=pending_followups,
        open_opportunities=open_opportunities,
        pipeline_value=float(pipeline_value),
        deliverability_rate=deliverability_rate,
        reply_rate=reply_rate,
        bounce_rate=bounce_rate,
        recent_activities=recent_activities,
        ai_recommendations=ai_recommendations,
        weekly_volume=weekly_volume,
        reply_sentiment=reply_sentiment,
    )
