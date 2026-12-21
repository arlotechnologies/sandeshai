"""Centralized Role-Based Access Control (RBAC) Permission Matrix."""

import logging
from typing import Dict, List, Set
from uuid import UUID
from fastapi import Depends, HTTPException, Request, status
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
    """FastAPI dependency enforcing centralized RBAC permission authorization.

    Extracts organization_id from path, query, or JSON request body and rejects
    mismatched query-vs-body organization_id values to prevent IDOR bypasses.
    """
    async def _permission_checker(
        request: Request,
        user: User = Depends(get_current_user_from_header),
        db: AsyncSession = Depends(get_db),
    ) -> MemberRole:
        query_org = request.query_params.get("organization_id")
        path_org = request.path_params.get("organization_id")
        body_org = None
        if request.method in ("POST", "PUT", "PATCH"):
            content_type = (request.headers.get("content-type") or "").lower()
            if "application/json" in content_type:
                try:
                    raw_body = await request.json()
                    if isinstance(raw_body, dict) and raw_body.get("organization_id"):
                        body_org = str(raw_body["organization_id"])
                except Exception:
                    pass

        candidates = [v for v in (path_org, query_org, body_org) if v]
        if not candidates:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="organization_id is required.",
            )
        if len(set(candidates)) > 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Conflicting organization_id values in request.",
            )

        try:
            org_uuid = UUID(candidates[0])
        except (ValueError, TypeError):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Invalid organization_id UUID format.",
            )

        stmt = select(OrganizationMember).where(
            OrganizationMember.organization_id == org_uuid,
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
