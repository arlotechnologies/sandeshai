"""Centralized Role-Based Access Control (RBAC) Permission Matrix."""

import logging
from typing import Dict, List, Set
from fastapi import Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.middleware.tenant import get_current_user_from_header
from app.models.models import MemberRole, OrganizationMember, User

logger = logging.getLogger(__name__)

# Centralized Role -> Permission Capabilities Matrix
ROLE_PERMISSIONS: Dict[MemberRole, Set[str]] = {
    MemberRole.OWNER: {
        "organization:view", "organization:update", "organization:delete", "organization:transfer_ownership",
        "members:view", "members:invite", "members:update", "members:remove",
        "workspace:view", "workspace:update",
        "leads:read", "leads:write", "leads:delete",
        "companies:read", "companies:write",
        "campaigns:read", "campaigns:write", "campaigns:launch", "campaigns:pause",
        "mailboxes:read", "mailboxes:manage",
        "inbox:read", "inbox:reply",
        "crm:read", "crm:write",
        "automations:read", "automations:write",
        "api_keys:manage", "webhooks:manage",
        "audit_logs:read", "settings:manage", "data:export",
        "billing:view", "billing:manage",
    },
    MemberRole.ADMIN: {
        "organization:view", "organization:update",
        "members:view", "members:invite", "members:update",
        "workspace:view", "workspace:update",
        "leads:read", "leads:write", "leads:delete",
        "companies:read", "companies:write",
        "campaigns:read", "campaigns:write", "campaigns:launch", "campaigns:pause",
        "mailboxes:read", "mailboxes:manage",
        "inbox:read", "inbox:reply",
        "crm:read", "crm:write",
        "automations:read", "automations:write",
        "api_keys:manage", "webhooks:manage",
        "audit_logs:read", "settings:manage", "data:export",
        "billing:view",
    },
    MemberRole.MEMBER: {
        "organization:view",
        "members:view",
        "workspace:view",
        "leads:read", "leads:write",
        "companies:read", "companies:write",
        "campaigns:read", "campaigns:write", "campaigns:launch", "campaigns:pause",
        "mailboxes:read",
        "inbox:read", "inbox:reply",
        "crm:read", "crm:write",
        "automations:read", "automations:write",
    },
}


def check_permission(role: MemberRole, permission: str) -> bool:
    """Check if given role possesses permission capability."""
    allowed = ROLE_PERMISSIONS.get(role, set())
    return permission in allowed or "*" in allowed


def require_permission(permission: str):
    """FastAPI dependency enforcing centralized RBAC permission authorization."""
    async def _permission_checker(
        organization_id: str,
        user: User = Depends(get_current_user_from_header),
        db: AsyncSession = Depends(get_db),
    ) -> MemberRole:
        stmt = select(OrganizationMember).where(
            OrganizationMember.organization_id == organization_id,
            OrganizationMember.user_id == user.id,
        )
        res = await db.execute(stmt)
        membership = res.scalar_one_or_none()

        if not membership:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access Denied: You do not have membership in this organization.",
            )

        if not check_permission(membership.role, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access Denied: Role '{membership.role.value}' lacks required permission '{permission}'.",
            )

        return membership.role

    return _permission_checker
