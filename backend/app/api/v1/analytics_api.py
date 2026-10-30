"""Analytics API routes — Phase 6 implementation."""

from typing import List
from uuid import UUID
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.middleware.tenant import get_current_user_from_header, verify_workspace_access
from app.models.models import Campaign, CampaignStatus, Company, Deal, Lead, User
from app.schemas.schemas import (
    AnalyticsSummaryResponse,
    CampaignAnalyticsResponse,
)

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/summary", response_model=AnalyticsSummaryResponse)
async def get_analytics_summary(
    workspace_id: UUID,
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Get aggregate analytics summary for workspace."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    # Total leads
    leads_res = await db.execute(
        select(func.count(Lead.id)).where(Lead.workspace_id == workspace_id)
    )
    total_leads = leads_res.scalar() or 0

    # Total companies
    companies_res = await db.execute(
        select(func.count(Company.id)).where(Company.workspace_id == workspace_id)
    )
    total_companies = companies_res.scalar() or 0

    # Active campaigns
    active_res = await db.execute(
        select(func.count(Campaign.id)).where(
            Campaign.workspace_id == workspace_id,
            Campaign.status == CampaignStatus.ACTIVE,
        )
    )
    active_campaigns = active_res.scalar() or 0

    # Campaign aggregates
    camp_agg_res = await db.execute(
        select(
            func.coalesce(func.sum(Campaign.sent_count), 0),
            func.coalesce(func.sum(Campaign.replies_count), 0),
            func.coalesce(func.sum(Campaign.interested_count), 0),
            func.coalesce(func.sum(Campaign.bounced_count), 0),
        ).where(Campaign.workspace_id == workspace_id)
    )
    row = camp_agg_res.one()
    total_sent = int(row[0])
    total_replies = int(row[1])
    total_interested = int(row[2])
    total_bounced = int(row[3])

    # Rates
    delivery_rate = ((total_sent - total_bounced) / total_sent * 100) if total_sent > 0 else 0.0
    reply_rate = (total_replies / total_sent * 100) if total_sent > 0 else 0.0
    interest_rate = (total_interested / total_sent * 100) if total_sent > 0 else 0.0
    bounce_rate = (total_bounced / total_sent * 100) if total_sent > 0 else 0.0

    # Deals
    deals_res = await db.execute(
        select(
            func.count(Deal.id),
            func.coalesce(func.sum(Deal.value), 0),
        ).where(Deal.workspace_id == workspace_id)
    )
    deals_row = deals_res.one()
    total_deals = int(deals_row[0])
    pipeline_value = float(deals_row[1])

    return AnalyticsSummaryResponse(
        total_leads=total_leads,
        total_companies=total_companies,
        active_campaigns=active_campaigns,
        total_emails_sent=total_sent,
        total_replies=total_replies,
        total_interested=total_interested,
        total_bounced=total_bounced,
        delivery_rate=round(delivery_rate, 1),
        reply_rate=round(reply_rate, 1),
        interest_rate=round(interest_rate, 1),
        bounce_rate=round(bounce_rate, 1),
        total_deals=total_deals,
        pipeline_value=pipeline_value,
    )


@router.get("/campaigns", response_model=List[CampaignAnalyticsResponse])
async def get_campaign_analytics(
    workspace_id: UUID,
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Get per-campaign performance analytics."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    stmt = (
        select(Campaign)
        .where(Campaign.workspace_id == workspace_id)
        .order_by(Campaign.created_at.desc())
    )
    res = await db.execute(stmt)
    campaigns = res.scalars().all()

    result = []
    for c in campaigns:
        reply_rate = (c.replies_count / c.sent_count * 100) if c.sent_count > 0 else 0.0
        interest_rate = (c.interested_count / c.sent_count * 100) if c.sent_count > 0 else 0.0

        result.append(CampaignAnalyticsResponse(
            campaign_id=c.id,
            campaign_name=c.name,
            status=c.status.value if hasattr(c.status, 'value') else str(c.status),
            recipients_count=c.recipients_count,
            sent_count=c.sent_count,
            replies_count=c.replies_count,
            interested_count=c.interested_count,
            bounced_count=c.bounced_count,
            reply_rate=round(reply_rate, 1),
            interest_rate=round(interest_rate, 1),
        ))

    return result
