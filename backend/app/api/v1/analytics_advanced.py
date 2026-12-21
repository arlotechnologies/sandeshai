"""Advanced Analytics Suite Endpoints."""

from uuid import UUID
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.database import get_db
from app.middleware.tenant import get_current_user_from_header, verify_workspace_access
from app.models.models import Campaign, Deal, Lead, LeadStatus, User

router = APIRouter(prefix="/analytics-advanced", tags=["Advanced Analytics"])


@router.get("/overview")
async def get_analytics_overview(
    workspace_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Retrieve workspace outreach funnel metrics & conversion percentages."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    stmt_leads = select(Lead).where(Lead.workspace_id == workspace_id)
    res_leads = await db.execute(stmt_leads)
    all_leads = res_leads.scalars().all()

    total_leads = len(all_leads)
    status_val = lambda l: (l.status.value if hasattr(l.status, "value") else str(l.status or "")).upper()
    contacted = sum(1 for l in all_leads if status_val(l) in ("CONTACTED", "REPLIED", "INTERESTED", "MEETING_SCHEDULED", "QUALIFIED"))
    replied = sum(1 for l in all_leads if status_val(l) in ("REPLIED", "INTERESTED", "MEETING_SCHEDULED"))
    interested = sum(1 for l in all_leads if status_val(l) in ("INTERESTED", "MEETING_SCHEDULED"))
    meetings = sum(1 for l in all_leads if status_val(l) == "MEETING_SCHEDULED")

    stmt_deals = select(Deal).options(selectinload(Deal.stage)).where(Deal.workspace_id == workspace_id)
    res_deals = await db.execute(stmt_deals)
    deals = res_deals.scalars().all()
    won_deals = sum(
        1 for d in deals
        if d.stage and "won" in (d.stage.name or "").lower()
    )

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
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    stmt = select(Campaign).where(Campaign.workspace_id == workspace_id)
    res = await db.execute(stmt)
    camps = res.scalars().all()

    return [
        {
            "id": str(c.id),
            "name": c.name,
            "status": c.status.value if hasattr(c.status, "value") else str(c.status),
            "leads_count": c.recipients_count or 0,
            "sent_count": c.sent_count or 0,
            "reply_count": c.replies_count or 0,
            "reply_rate": f"{((c.replies_count or 0) / max(1, c.sent_count or 1) * 100):.1f}%",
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
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    stmt = select(Deal).options(selectinload(Deal.stage)).where(Deal.workspace_id == workspace_id)
    res = await db.execute(stmt)
    deals = res.scalars().all()

    total_value = sum(float(d.value or 0.0) for d in deals)
    by_stage = {}
    for d in deals:
        stage_name = d.stage.name if d.stage else "Unassigned"
        by_stage[stage_name] = by_stage.get(stage_name, 0) + 1

    return {
        "workspace_id": str(workspace_id),
        "total_deals": len(deals),
        "pipeline_value": total_value,
        "pipeline_value_formatted": f"${total_value:,.2f}",
        "stage_distribution": by_stage,
    }
