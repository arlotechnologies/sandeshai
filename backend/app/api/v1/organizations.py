"""Organizations and Organization Members API routes."""

import re
from typing import List
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.middleware.tenant import get_current_user_from_header
from app.models.models import MemberRole, Organization, OrganizationMember, User
from app.schemas.schemas import MemberResponse, OrganizationCreate, OrganizationResponse

router = APIRouter(prefix="/organizations", tags=["Organizations"])


def slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    return re.sub(r"[\s_-]+", "-", text)


@router.get("", response_model=List[OrganizationResponse])
async def list_organizations(
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """List all organizations that the authenticated user belongs to."""
    stmt = (
        select(Organization)
        .join(OrganizationMember)
        .where(OrganizationMember.user_id == user.id)
    )
    res = await db.execute(stmt)
    return res.scalars().all()


@router.post("", response_model=OrganizationResponse)
async def create_organization(
    body: OrganizationCreate,
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Create a new organization and assign creating user as OWNER."""
    slug = body.slug or slugify(body.name)
    org = Organization(name=body.name, slug=slug, logo_url=body.logo_url)
    db.add(org)
    await db.flush()

    member = OrganizationMember(
        organization_id=org.id,
        user_id=user.id,
        role=MemberRole.OWNER,
    )
    db.add(member)
    await db.commit()
    await db.refresh(org)
    return org


@router.get("/{id}", response_model=OrganizationResponse)
async def get_organization(
    id: UUID,
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Get organization details if user is a member."""
    stmt = (
        select(Organization)
        .join(OrganizationMember)
        .where(Organization.id == id, OrganizationMember.user_id == user.id)
    )
    res = await db.execute(stmt)
    org = res.scalar_one_or_none()
    if not org:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access Denied: You do not have permission for this organization.",
        )
    return org


@router.patch("/{id}", response_model=OrganizationResponse)
async def update_organization(
    id: UUID,
    body: OrganizationCreate,
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Update organization details."""
    stmt = (
        select(Organization)
        .join(OrganizationMember)
        .where(
            Organization.id == id,
            OrganizationMember.user_id == user.id,
            OrganizationMember.role.in_([MemberRole.OWNER, MemberRole.ADMIN]),
        )
    )
    res = await db.execute(stmt)
    org = res.scalar_one_or_none()
    if not org:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: Admin or Owner role required.",
        )

    org.name = body.name
    if body.logo_url:
        org.logo_url = body.logo_url
    await db.commit()
    await db.refresh(org)
    return org


@router.get("/{id}/members", response_model=List[MemberResponse])
async def list_organization_members(
    id: UUID,
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """List members of organization if authenticated user belongs to it."""
    # Check access
    stmt = select(OrganizationMember).where(
        OrganizationMember.organization_id == id,
        OrganizationMember.user_id == user.id,
    )
    res = await db.execute(stmt)
    if not res.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access Denied: You are not a member of this organization.",
        )

    # Return members
    m_stmt = select(OrganizationMember).where(OrganizationMember.organization_id == id)
    m_res = await db.execute(m_stmt)
    return m_res.scalars().all()
