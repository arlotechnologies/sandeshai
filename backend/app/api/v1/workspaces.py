"""Workspaces API routes."""

import re
from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.middleware.tenant import get_current_user_from_header
from app.models.models import OrganizationMember, User, Workspace, WorkspaceSettings
from app.schemas.schemas import WorkspaceCreate, WorkspaceResponse

router = APIRouter(prefix="/workspaces", tags=["Workspaces"])


def slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    return re.sub(r"[\s_-]+", "-", text)


@router.get("", response_model=List[WorkspaceResponse])
async def list_workspaces(
    organization_id: Optional[UUID] = None,
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """List workspaces in organizations where user is a member."""
    stmt = (
        select(Workspace)
        .join(OrganizationMember, OrganizationMember.organization_id == Workspace.organization_id)
        .where(OrganizationMember.user_id == user.id)
    )
    if organization_id:
        stmt = stmt.where(Workspace.organization_id == organization_id)

    res = await db.execute(stmt)
    return res.scalars().all()


@router.post("", response_model=WorkspaceResponse)
async def create_workspace(
    body: WorkspaceCreate,
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Create a new workspace within an organization."""
    # Verify org membership
    stmt = select(OrganizationMember).where(
        OrganizationMember.organization_id == body.organization_id,
        OrganizationMember.user_id == user.id,
    )
    res = await db.execute(stmt)
    if not res.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access Denied: You are not a member of this organization.",
        )

    ws = Workspace(
        organization_id=body.organization_id,
        name=body.name,
        slug=slugify(body.name),
        description=body.description,
    )
    db.add(ws)
    await db.flush()

    # Create default settings
    settings = WorkspaceSettings(workspace_id=ws.id, timezone="UTC", daily_email_limit=500)
    db.add(settings)

    await db.commit()
    await db.refresh(ws)
    return ws


@router.get("/{id}", response_model=WorkspaceResponse)
async def get_workspace(
    id: UUID,
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Get workspace by ID."""
    stmt = (
        select(Workspace)
        .join(OrganizationMember, OrganizationMember.organization_id == Workspace.organization_id)
        .where(Workspace.id == id, OrganizationMember.user_id == user.id)
    )
    res = await db.execute(stmt)
    ws = res.scalar_one_or_none()
    if not ws:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workspace not found or unauthorized.",
        )
    return ws


@router.patch("/{id}", response_model=WorkspaceResponse)
async def update_workspace(
    id: UUID,
    body: WorkspaceCreate,
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Update workspace details."""
    stmt = (
        select(Workspace)
        .join(OrganizationMember, OrganizationMember.organization_id == Workspace.organization_id)
        .where(Workspace.id == id, OrganizationMember.user_id == user.id)
    )
    res = await db.execute(stmt)
    ws = res.scalar_one_or_none()
    if not ws:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workspace not found or unauthorized.",
        )

    ws.name = body.name
    ws.description = body.description
    await db.commit()
    await db.refresh(ws)
    return ws
