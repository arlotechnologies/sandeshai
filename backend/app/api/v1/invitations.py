"""Organization Member Invitations API Endpoints."""

from datetime import datetime
from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.config import get_settings
from app.database import get_db
from app.middleware.rbac import check_permission, require_permission
from app.middleware.tenant import get_current_user_from_header
from app.models.models import MemberRole, OrganizationInvitation, OrganizationMember, User
from app.services.team_service import TeamService

router = APIRouter(prefix="/invitations", tags=["Team Invitations"])


class InviteMemberPayload(BaseModel):
    organization_id: UUID
    email: EmailStr
    role: Optional[MemberRole] = MemberRole.MEMBER


class AcceptInvitationPayload(BaseModel):
    token: str


@router.get("", response_model=List[dict])
async def list_invitations(
    organization_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
    _: MemberRole = Depends(require_permission("members:view")),
):
    """List pending invitations for an organization."""
    stmt = select(OrganizationInvitation).where(
        OrganizationInvitation.organization_id == organization_id,
        OrganizationInvitation.accepted_at.is_(None),
        OrganizationInvitation.revoked_at.is_(None),
    ).order_by(OrganizationInvitation.created_at.desc())
    res = await db.execute(stmt)
    invites = res.scalars().all()

    out = []
    for inv in invites:
        out.append({
            "id": str(inv.id),
            "organization_id": str(inv.organization_id),
            "email": inv.email,
            "role": inv.role.value,
            "expires_at": inv.expires_at.isoformat(),
            "created_at": inv.created_at.isoformat(),
        })

    return out


@router.post("", response_model=dict)
async def invite_member(
    body: InviteMemberPayload,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
    _: MemberRole = Depends(require_permission("members:invite")),
):
    """Create team invitation and generate secure single-use token."""
    invitation, raw_token = await TeamService.create_invitation(
        db=db,
        organization_id=body.organization_id,
        email=body.email,
        role=body.role or MemberRole.MEMBER,
        invited_by_user_id=user.id,
    )

    invitation_link = f"{get_settings().app_url.rstrip('/')}/invite/accept?token={raw_token}"

    return {
        "id": str(invitation.id),
        "organization_id": str(invitation.organization_id),
        "email": invitation.email,
        "role": invitation.role.value,
        "invitation_link": invitation_link,
        "raw_token": raw_token,
        "expires_at": invitation.expires_at.isoformat(),
    }


@router.delete("/{invitation_id}")
async def revoke_invitation(
    invitation_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Revoke a pending invitation link."""
    stmt = select(OrganizationInvitation).where(OrganizationInvitation.id == invitation_id)
    res = await db.execute(stmt)
    inv = res.scalar_one_or_none()
    if not inv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invitation not found")

    mem = (await db.execute(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == inv.organization_id,
            OrganizationMember.user_id == user.id,
        )
    )).scalar_one_or_none()
    if not mem or not check_permission(mem.role, "members:invite"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access Denied: cannot revoke invitation for this organization.")

    inv.revoked_at = datetime.utcnow()
    await db.commit()

    return {"message": "Invitation revoked successfully"}


@router.post("/accept")
async def accept_invitation(
    body: AcceptInvitationPayload,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Accept team invitation link and join organization."""
    member = await TeamService.accept_invitation(db=db, raw_token=body.token, accepting_user=user)
    return {
        "success": True,
        "organization_id": str(member.organization_id),
        "role": member.role.value,
        "message": "Invitation accepted successfully",
    }
