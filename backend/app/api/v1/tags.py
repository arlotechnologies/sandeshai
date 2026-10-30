"""Tags API routes — Phase 2 implementation."""

from typing import List
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.middleware.tenant import get_current_user_from_header, verify_workspace_access
from app.models.models import LeadTag, User
from app.schemas.schemas import TagCreate, TagResponse

router = APIRouter(prefix="/tags", tags=["Tags"])


@router.get("", response_model=List[TagResponse])
async def list_tags(
    workspace_id: UUID,
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """List all lead tags in a workspace."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    stmt = select(LeadTag).where(LeadTag.workspace_id == workspace_id).order_by(LeadTag.name.asc())
    res = await db.execute(stmt)
    return res.scalars().all()


@router.post("", response_model=TagResponse)
async def create_tag(
    workspace_id: UUID,
    body: TagCreate,
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Create a new tag for workspace preventing duplicate names within same workspace."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    tag_name = body.name.strip()
    dup_stmt = select(LeadTag).where(
        LeadTag.workspace_id == workspace_id,
        func.lower(LeadTag.name) == tag_name.lower(),
    )
    dup_res = await db.execute(dup_stmt)
    if dup_res.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"A tag named '{tag_name}' already exists in this workspace.",
        )

    tag = LeadTag(
        workspace_id=workspace_id,
        name=tag_name,
        color=body.color or "#8d59ff",
    )
    db.add(tag)
    await db.commit()
    await db.refresh(tag)
    return tag


@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_tag(
    id: UUID,
    workspace_id: UUID = Query(...),
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Delete a tag from workspace."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    stmt = select(LeadTag).where(LeadTag.id == id, LeadTag.workspace_id == workspace_id)
    res = await db.execute(stmt)
    tag = res.scalar_one_or_none()

    if not tag:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tag not found in specified workspace.",
        )

    await db.delete(tag)
    await db.commit()
