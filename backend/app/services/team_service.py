"""Team Invitations, Membership Management & RBAC Protection Service."""

import hashlib
import logging
import secrets
from datetime import datetime, timedelta
from typing import Optional, Tuple
from uuid import UUID
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.models import MemberRole, Organization, OrganizationInvitation, OrganizationMember, User

logger = logging.getLogger(__name__)


def hash_invitation_token(raw_token: str) -> str:
    """Generate SHA-256 hash of invitation token for secure database persistence."""
    return hashlib.sha256(raw_token.strip().encode("utf-8")).hexdigest()


class TeamService:
    """Service managing team invitations, memberships, and single-owner protections."""

    @staticmethod
    async def create_invitation(
        db: AsyncSession,
        organization_id: UUID,
        email: str,
        role: MemberRole,
        invited_by_user_id: UUID,
        expires_in_days: int = 7,
    ) -> Tuple[OrganizationInvitation, str]:
        """Generate cryptographically secure invitation token and store hash."""
        raw_token = f"inv_{secrets.token_urlsafe(32)}"
        token_hash = hash_invitation_token(raw_token)

        expires_at = datetime.utcnow() + timedelta(days=expires_in_days)

        invitation = OrganizationInvitation(
            organization_id=organization_id,
            email=email.strip().lower(),
            role=role,
            token_hash=token_hash,
            invited_by=invited_by_user_id,
            expires_at=expires_at,
        )
        db.add(invitation)
        await db.commit()
        await db.refresh(invitation)

        logger.info(f"[TeamService] Created invitation for {email} in Org {organization_id}")
        return invitation, raw_token

    @staticmethod
    async def accept_invitation(
        db: AsyncSession,
        raw_token: str,
        accepting_user: User,
    ) -> OrganizationMember:
        """Validate token hash, single-use, and expiration before granting organization membership."""
        token_hash = hash_invitation_token(raw_token)

        stmt = select(OrganizationInvitation).where(
            OrganizationInvitation.token_hash == token_hash,
            OrganizationInvitation.revoked_at.is_(None),
            OrganizationInvitation.accepted_at.is_(None),
        )
        res = await db.execute(stmt)
        invitation = res.scalar_one_or_none()

        if not invitation:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid, expired, or previously accepted invitation link.",
            )

        if invitation.expires_at < datetime.utcnow():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invitation link has expired.",
            )

        # Check existing membership
        mem_stmt = select(OrganizationMember).where(
            OrganizationMember.organization_id == invitation.organization_id,
            OrganizationMember.user_id == accepting_user.id,
        )
        mem_res = await db.execute(mem_stmt)
        existing_mem = mem_res.scalar_one_or_none()

        if existing_mem:
            invitation.accepted_at = datetime.utcnow()
            await db.commit()
            return existing_mem

        member = OrganizationMember(
            organization_id=invitation.organization_id,
            user_id=accepting_user.id,
            role=invitation.role,
        )
        db.add(member)
        invitation.accepted_at = datetime.utcnow()
        await db.commit()
        await db.refresh(member)

        logger.info(f"[TeamService] User {accepting_user.email} accepted invitation into Org {invitation.organization_id}")
        return member

    @staticmethod
    async def remove_member(
        db: AsyncSession,
        organization_id: UUID,
        user_id_to_remove: UUID,
    ) -> None:
        """Remove member while enforcing single-owner protection rule."""
        stmt = select(OrganizationMember).where(
            OrganizationMember.organization_id == organization_id,
            OrganizationMember.user_id == user_id_to_remove,
        )
        res = await db.execute(stmt)
        membership = res.scalar_one_or_none()

        if not membership:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member not found in organization.")

        # Single Owner Protection Check
        if membership.role == MemberRole.OWNER:
            owners_stmt = select(OrganizationMember).where(
                OrganizationMember.organization_id == organization_id,
                OrganizationMember.role == MemberRole.OWNER,
            )
            owners_res = await db.execute(owners_stmt)
            owners = owners_res.scalars().all()
            if len(owners) <= 1:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cannot remove the sole Organization Owner. Transfer ownership first.",
                )

        await db.delete(membership)
        await db.commit()

    @staticmethod
    async def transfer_ownership(
        db: AsyncSession,
        organization_id: UUID,
        current_owner_id: UUID,
        new_owner_id: UUID,
    ) -> None:
        """Transfer organization ownership from current owner to target user."""
        curr_stmt = select(OrganizationMember).where(
            OrganizationMember.organization_id == organization_id,
            OrganizationMember.user_id == current_owner_id,
            OrganizationMember.role == MemberRole.OWNER,
        )
        curr_res = await db.execute(curr_stmt)
        curr_owner = curr_res.scalar_one_or_none()
        if not curr_owner:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only current Owner can transfer ownership.")

        target_stmt = select(OrganizationMember).where(
            OrganizationMember.organization_id == organization_id,
            OrganizationMember.user_id == new_owner_id,
        )
        target_res = await db.execute(target_stmt)
        target_mem = target_res.scalar_one_or_none()
        if not target_mem:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target user is not a member of this organization.")

        curr_owner.role = MemberRole.ADMIN
        target_mem.role = MemberRole.OWNER
        await db.commit()

        logger.info(f"[TeamService] Transferred ownership of Org {organization_id} from {current_owner_id} to {new_owner_id}")
