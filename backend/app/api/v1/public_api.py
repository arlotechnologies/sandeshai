"""Public REST API Endpoints — Guarded by API Key authentication and scoped authorization."""

from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.middleware.api_key_auth import APIKeyContext, require_scope
from app.models.models import Campaign, Company, Conversation, Deal, Lead, Task
from app.services.event_bus import EventBusService

router = APIRouter(prefix="/public", tags=["Public REST API"])


class PublicLeadCreatePayload(BaseModel):
    first_name: str = Field(..., min_length=1)
    last_name: str = Field(..., min_length=1)
    email: str = Field(..., min_length=3)
    company_name: Optional[str] = None
    title: Optional[str] = None
    industry: Optional[str] = None
    location: Optional[str] = None


class PublicDealCreatePayload(BaseModel):
    title: str = Field(..., min_length=1)
    amount: float = Field(..., ge=0)
    stage: Optional[str] = "LEAD"
    lead_id: Optional[UUID] = None


@router.get("/leads", response_model=List[dict])
async def public_list_leads(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    api_key: APIKeyContext = Depends(require_scope("leads:read")),
    db: AsyncSession = Depends(get_db),
):
    """List leads for the authenticated workspace. Strict tenant isolation enforced."""
    stmt = (
        select(Lead)
        .where(Lead.workspace_id == api_key.workspace_id)
        .order_by(Lead.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    res = await db.execute(stmt)
    leads = res.scalars().all()

    return [
        {
            "id": str(l.id),
            "workspace_id": str(l.workspace_id),
            "first_name": l.first_name,
            "last_name": l.last_name,
            "email": l.email,
            "company_name": l.company_name,
            "title": l.title,
            "status": l.status,
            "score": l.score,
            "created_at": l.created_at.isoformat(),
        }
        for l in leads
    ]


@router.post("/leads", response_model=dict)
async def public_create_lead(
    body: PublicLeadCreatePayload,
    api_key: APIKeyContext = Depends(require_scope("leads:write")),
    db: AsyncSession = Depends(get_db),
):
    """Create a new lead via Public API and publish domain event."""
    lead = Lead(
        workspace_id=api_key.workspace_id,
        first_name=body.first_name,
        last_name=body.last_name,
        email=body.email,
        company_name=body.company_name,
        title=body.title,
        status="NEW",
    )
    db.add(lead)
    await db.commit()
    await db.refresh(lead)

    # Publish LEAD_CREATED event to Event Bus
    await EventBusService.publish_event(
        db=db,
        workspace_id=api_key.workspace_id,
        event_type="LEAD_CREATED",
        entity_type="LEAD",
        entity_id=lead.id,
        payload={
            "lead_id": str(lead.id),
            "first_name": lead.first_name,
            "last_name": lead.last_name,
            "email": lead.email,
            "company_name": lead.company_name,
            "status": lead.status,
        },
    )

    return {
        "id": str(lead.id),
        "workspace_id": str(lead.workspace_id),
        "first_name": lead.first_name,
        "last_name": lead.last_name,
        "email": lead.email,
        "status": lead.status,
        "created_at": lead.created_at.isoformat(),
    }


@router.get("/companies", response_model=List[dict])
async def public_list_companies(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    api_key: APIKeyContext = Depends(require_scope("companies:read")),
    db: AsyncSession = Depends(get_db),
):
    """List companies for authenticated workspace."""
    stmt = (
        select(Company)
        .where(Company.workspace_id == api_key.workspace_id)
        .order_by(Company.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    res = await db.execute(stmt)
    companies = res.scalars().all()

    return [
        {
            "id": str(c.id),
            "workspace_id": str(c.workspace_id),
            "name": c.name,
            "domain": c.domain,
            "industry": c.industry,
            "created_at": c.created_at.isoformat(),
        }
        for c in companies
    ]


@router.get("/campaigns", response_model=List[dict])
async def public_list_campaigns(
    api_key: APIKeyContext = Depends(require_scope("campaigns:read")),
    db: AsyncSession = Depends(get_db),
):
    """List campaigns for authenticated workspace."""
    stmt = select(Campaign).where(Campaign.workspace_id == api_key.workspace_id).order_by(Campaign.created_at.desc())
    res = await db.execute(stmt)
    campaigns = res.scalars().all()

    return [
        {
            "id": str(c.id),
            "workspace_id": str(c.workspace_id),
            "name": c.name,
            "status": c.status,
            "sent_count": c.sent_count,
            "reply_count": c.reply_count,
            "created_at": c.created_at.isoformat(),
        }
        for c in campaigns
    ]


@router.get("/deals", response_model=List[dict])
async def public_list_deals(
    api_key: APIKeyContext = Depends(require_scope("deals:read")),
    db: AsyncSession = Depends(get_db),
):
    """List CRM deals for authenticated workspace."""
    stmt = select(Deal).where(Deal.workspace_id == api_key.workspace_id).order_by(Deal.created_at.desc())
    res = await db.execute(stmt)
    deals = res.scalars().all()

    return [
        {
            "id": str(d.id),
            "workspace_id": str(d.workspace_id),
            "title": d.title,
            "amount": d.amount,
            "stage": d.stage,
            "status": d.status,
            "created_at": d.created_at.isoformat(),
        }
        for d in deals
    ]


@router.post("/deals", response_model=dict)
async def public_create_deal(
    body: PublicDealCreatePayload,
    api_key: APIKeyContext = Depends(require_scope("deals:write")),
    db: AsyncSession = Depends(get_db),
):
    """Create a CRM deal via Public API."""
    deal = Deal(
        workspace_id=api_key.workspace_id,
        title=body.title,
        amount=body.amount,
        stage=body.stage or "LEAD",
        lead_id=body.lead_id,
        status="OPEN",
    )
    db.add(deal)
    await db.commit()
    await db.refresh(deal)

    await EventBusService.publish_event(
        db=db,
        workspace_id=api_key.workspace_id,
        event_type="DEAL_CREATED",
        entity_type="DEAL",
        entity_id=deal.id,
        payload={"deal_id": str(deal.id), "title": deal.title, "amount": deal.amount, "stage": deal.stage},
    )

    return {
        "id": str(deal.id),
        "workspace_id": str(deal.workspace_id),
        "title": deal.title,
        "amount": deal.amount,
        "stage": deal.stage,
        "created_at": deal.created_at.isoformat(),
    }


@router.get("/tasks", response_model=List[dict])
async def public_list_tasks(
    api_key: APIKeyContext = Depends(require_scope("tasks:read")),
    db: AsyncSession = Depends(get_db),
):
    """List CRM tasks for authenticated workspace."""
    stmt = select(Task).where(Task.workspace_id == api_key.workspace_id).order_by(Task.created_at.desc())
    res = await db.execute(stmt)
    tasks = res.scalars().all()

    return [
        {
            "id": str(t.id),
            "workspace_id": str(t.workspace_id),
            "title": t.title,
            "status": t.status,
            "priority": t.priority,
            "created_at": t.created_at.isoformat(),
        }
        for t in tasks
    ]
