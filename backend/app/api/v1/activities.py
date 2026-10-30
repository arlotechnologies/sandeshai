"""Lead Activities API routes — Phase 2 implementation."""

from typing import List
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.database import get_db
from app.middleware.tenant import get_current_user_from_header, verify_workspace_access
from app.models.models import Lead, LeadActivity, User
from app.schemas.schemas import LeadActivityResponse

router = APIRouter(prefix="/leads", tags=["Lead Activities"])


@router.get("/{id}/activities", response_model=List[LeadActivityResponse])
async def list_lead_activities(
    id: UUID,
    workspace_id: UUID = Query(...),
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Get chronological activity history timeline for a lead."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    # Verify lead exists in workspace
    lead_stmt = select(Lead).where(Lead.id == id, Lead.workspace_id == workspace_id)
    lead_res = await db.execute(lead_stmt)
    if not lead_res.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lead not found in specified workspace.",
        )

    stmt = (
        select(LeadActivity)
        .options(selectinload(LeadActivity.actor))
        .where(LeadActivity.lead_id == id, LeadActivity.workspace_id == workspace_id)
        .order_by(LeadActivity.created_at.desc())
    )
    res = await db.execute(stmt)
    activities = res.scalars().all()

    items = []
    for act in activities:
        a_dict = LeadActivityResponse.model_validate(act).model_dump()
        if act.actor:
            a_dict["actor_name"] = act.actor.name or act.actor.email
        items.append(a_dict)

    return items
