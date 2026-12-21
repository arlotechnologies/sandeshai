"""Team Members Management & Ownership Transfer API Endpoints."""

from typing import List
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.middleware.rbac import require_permission
from app.middleware.tenant import get_current_user_from_header
from app.models.models import MemberRole, OrganizationMember, User
from app.services.team_service import TeamService

router = APIRouter(prefix="/members", tags=["Team Members"])


class TransferOwnershipPayload(BaseModel):
    organization_id: UUID
    new_owner_user_id: UUID


class UpdateRolePayload(BaseModel):
    role: MemberRole


@router.get("", response_model=List[dict])
async def list_members(
    organization_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
    _: MemberRole = Depends(require_permission("members:view")),
):
    """List members of organization."""
    stmt = (
        select(OrganizationMember, User)
        .join(User, OrganizationMember.user_id == User.id)
        .where(OrganizationMember.organization_id == organization_id)
        .order_by(OrganizationMember.created_at.asc())
    )
    res = await db.execute(stmt)
    rows = res.all()

    out = []
    for mem, u in rows:
        out.append({
            "id": str(mem.id),
            "organization_id": str(mem.organization_id),
            "user_id": str(u.id),
            "name": u.name,
            "email": u.email,
            "role": mem.role.value,
            "created_at": mem.created_at.isoformat(),
        })

    return out


@router.patch("/{user_id}", response_model=dict)
async def update_member_role(
    user_id: UUID,
    organization_id: UUID = Query(...),
    body: UpdateRolePayload = ...,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
    _: MemberRole = Depends(require_permission("members:update")),
):
    """Update member role (only OWNER may promote to or modify an OWNER)."""
    actor_role = _
    stmt = select(OrganizationMember).where(
        OrganizationMember.organization_id == organization_id,
        OrganizationMember.user_id == user_id,
    )
    res = await db.execute(stmt)
    mem = res.scalar_one_or_none()
    if not mem:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member not found")

    if (mem.role == MemberRole.OWNER or body.role == MemberRole.OWNER) and actor_role != MemberRole.OWNER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only an Organization Owner can assign or modify the OWNER role.",
        )

    if mem.role == MemberRole.OWNER and body.role != MemberRole.OWNER:
        owners = (await db.execute(
            select(OrganizationMember).where(
                OrganizationMember.organization_id == organization_id,
                OrganizationMember.role == MemberRole.OWNER,
            )
        )).scalars().all()
        if len(owners) <= 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot demote the sole Organization Owner. Transfer ownership first.",
            )

    mem.role = body.role
    await db.commit()
    return {"user_id": str(user_id), "role": mem.role.value}


@router.delete("/{user_id}")
async def remove_member(
    user_id: UUID,
    organization_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
    _: MemberRole = Depends(require_permission("members:remove")),
):
    """Remove member while enforcing sole-owner protection."""
    await TeamService.remove_member(db=db, organization_id=organization_id, user_id_to_remove=user_id)
    return {"message": "Member removed successfully"}


@router.post("/transfer-ownership")
async def transfer_ownership(
    body: TransferOwnershipPayload,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
    _: MemberRole = Depends(require_permission("organization:transfer_ownership")),
):
    """Transfer organization ownership from current owner to target user."""
    await TeamService.transfer_ownership(
        db=db,
        organization_id=body.organization_id,
        current_owner_id=user.id,
        new_owner_id=body.new_owner_user_id,
    )
    return {"message": "Organization ownership transferred successfully"}
