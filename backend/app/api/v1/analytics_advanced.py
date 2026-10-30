"""Advanced Analytics Suite Endpoints."""

from uuid import UUID
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.middleware.tenant import get_current_user_from_header
from app.models.models import AutomationRun, Campaign, CampaignLead, Deal, Lead, User

router = APIRouter(prefix="/analytics-advanced", tags=["Advanced Analytics"])


@router.get("/overview")
async def get_analytics_overview(
    workspace_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Retrieve workspace outreach funnel metrics & conversion percentages."""
    stmt_leads = select(Lead).where(Lead.workspace_id == workspace_id)
    res_leads = await db.execute(stmt_leads)
    all_leads = res_leads.scalars().all()

    total_leads = len(all_leads)
    contacted = sum(1 for l in all_leads if l.status in ["contacted", "replied", "interested", "meeting_scheduled"])
    replied = sum(1 for l in all_leads if l.status in ["replied", "interested", "meeting_scheduled"])
    interested = sum(1 for l in all_leads if l.status in ["interested", "meeting_scheduled"])
    meetings = sum(1 for l in all_leads if l.status == "meeting_scheduled")

    stmt_deals = select(Deal).where(Deal.workspace_id == workspace_id, Deal.stage == "WON")
    res_deals = await db.execute(stmt_deals)
    won_deals = len(res_deals.scalars().all())

    return {
        "workspace_id": str(workspace_id),
        "funnel": {
            "total_leads": total_leads,
            "contacted": contacted,
            "replied": replied,
            "interested": interested,
            "meetings": meetings,
            "won_deals": won_deals,
        },
        "rates": {
            "reply_rate_percent": round((replied / max(1, contacted)) * 100, 1),
            "positive_reply_rate_percent": round((interested / max(1, contacted)) * 100, 1),
            "conversion_rate_percent": round((won_deals / max(1, total_leads)) * 100, 1),
        },
    }


@router.get("/campaigns")
async def get_analytics_campaigns(
    workspace_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Query campaign performance analytics comparison table."""
    stmt = select(Campaign).where(Campaign.workspace_id == workspace_id)
    res = await db.execute(stmt)
    camps = res.scalars().all()

    return [
        {
            "id": str(c.id),
            "name": c.name,
            "status": c.status,
            "leads_count": c.leads_count or 0,
            "sent_count": c.sent_count or 0,
            "reply_count": c.reply_count or 0,
            "reply_rate": f"{((c.reply_count or 0) / max(1, c.sent_count or 1) * 100):.1f}%",
        }
        for c in camps
    ]


@router.get("/crm")
async def get_analytics_crm(
    workspace_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Query CRM deal pipeline value & stage metrics."""
    stmt = select(Deal).where(Deal.workspace_id == workspace_id)
    res = await db.execute(stmt)
    deals = res.scalars().all()

    total_value = sum(d.value_cents or 0 for d in deals)
    by_stage = {}
    for d in deals:
        by_stage[d.stage] = by_stage.get(d.stage, 0) + 1

    return {
        "workspace_id": str(workspace_id),
        "total_deals": len(deals),
        "pipeline_value_formatted": f"${total_value / 100:.2f}",
        "stage_distribution": by_stage,
    }
