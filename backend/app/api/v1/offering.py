"""Workspace Business Offering Profile Endpoints."""

from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.middleware.tenant import get_current_user_from_header, verify_workspace_access
from app.models.models import User, WorkspaceOffering
from app.schemas.schemas import WorkspaceOfferingPayload, WorkspaceOfferingResponse

router = APIRouter(prefix="/settings/business", tags=["Business Offering"])


@router.get("", response_model=WorkspaceOfferingResponse)
async def get_business_offering(
    workspace_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Get the workspace offering and product positioning profile."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)
    stmt = select(WorkspaceOffering).where(WorkspaceOffering.workspace_id == workspace_id)
    res = await db.execute(stmt)
    offering = res.scalar_one_or_none()
    if not offering:
        # Create default initial profile
        offering = WorkspaceOffering(
            workspace_id=workspace_id,
            name="AI Sales Outreach SaaS",
            description="Automated B2B lead discovery, qualification, and multi-channel outreach engine.",
            value_proposition="Empower sales teams to reach decision makers faster with hyper-personalized outreach.",
            target_problems=["Low reply rates", "Manual prospect research bottleneck", "Lack of personalization at scale"],
            key_benefits=["10x outreach efficiency", "Verified decision-maker data", "Bounded AI personalization"],
            proof_points=["35% higher response rate", "2.5x more qualified meetings booked"],
            cta_preferences=["Open to a quick 10-min chat?", "Would a short video audit be helpful?"],
        )
        db.add(offering)
        await db.commit()
        await db.refresh(offering)
    return offering


@router.patch("", response_model=WorkspaceOfferingResponse)
async def update_business_offering(
    body: WorkspaceOfferingPayload,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Update workspace business offering profile."""
    await verify_workspace_access(workspace_id=body.workspace_id, user=user, db=db)
    stmt = select(WorkspaceOffering).where(WorkspaceOffering.workspace_id == body.workspace_id)
    res = await db.execute(stmt)
    offering = res.scalar_one_or_none()
    if not offering:
        offering = WorkspaceOffering(workspace_id=body.workspace_id, name=body.name)
        db.add(offering)

    for field, val in body.model_dump(exclude_unset=True).items():
        if field != "workspace_id":
            setattr(offering, field, val)

    await db.commit()
    await db.refresh(offering)
    return offering
