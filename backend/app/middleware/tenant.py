"""Tenant Isolation and Authorization Dependency Middleware.

CRITICAL SECURITY REQUIREMENT:
Never trust unverified organization_id or workspace_id provided by the frontend.
For every protected backend request:
Authenticated User -> Resolve Membership -> Verify Organization -> Verify Workspace -> Authorize Role -> Execute.
"""

from uuid import UUID
from fastapi import Depends, HTTPException, Header, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.config import get_settings
from app.database import get_db
from app.models.models import MemberRole, OrganizationMember, User, Workspace
from app.services.arlo_auth_service import ArloAuthError, ArloAuthService
from app.utils.jwt import decode_access_token


class TenantContext:
    def __init__(self, user: User, organization_id: UUID, workspace_id: UUID, member_role: MemberRole):
        self.user = user
        self.organization_id = organization_id
        self.workspace_id = workspace_id
        self.member_role = member_role


async def get_current_user_from_header(
    authorization: str = Header(None),
    x_user_email: str = Header(None, alias="X-User-Email"),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Extract and cryptographically authenticate user from Bearer JWT token."""
    settings = get_settings()
    user_id = None
    user_email = None

    if authorization and authorization.startswith("Bearer "):
        token = authorization.replace("Bearer ", "").strip()
        provider_mode = (settings.auth_provider or "both").lower()
        payload = None

        # 1. Try local HS256 JWT first when local auth is allowed
        if provider_mode in ("local", "both"):
            payload = decode_access_token(token)

        if payload:
            user_id = payload.get("sub")
            user_email = payload.get("email")
        elif provider_mode in ("arlo", "both") and ArloAuthService.is_configured():
            # 2. Verify against Arlo Auth (RS256 JWKS / Server API / /me) and resolve/provision local tenant user
            try:
                identity = await ArloAuthService.verify_access_token(token)
                arlo_user = await ArloAuthService.get_or_provision_user(db, identity, bearer_token=token)
            except ArloAuthError as exc:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail=f"Invalid or expired Arlo Auth token: {exc}",
                )
            if not arlo_user.is_active:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="User account has been suspended.",
                )
            return arlo_user
        else:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired authentication token. Please log in again.",
            )

    # Allow X-User-Email ONLY during debug development mode if no authorization header is passed
    elif settings.debug and x_user_email:
        user_email = x_user_email

    if not user_id and not user_email:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please provide a valid Authorization Bearer token.",
        )

    user = None
    if user_id:
        try:
            parsed_uuid = UUID(user_id) if isinstance(user_id, str) else user_id
            stmt = select(User).where(User.id == parsed_uuid)
            result = await db.execute(stmt)
            user = result.scalar_one_or_none()
        except (ValueError, TypeError):
            pass

    if not user and user_email:
        stmt = select(User).where(User.email == user_email)
        result = await db.execute(stmt)
        user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found or deactivated.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account has been suspended.",
        )

    return user


async def verify_tenant_access(
    organization_id: UUID,
    workspace_id: UUID,
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
) -> TenantContext:
    """Verify that user is an active member of organization_id and workspace_id belongs to organization_id."""
    # 1. Verify organization membership
    stmt = select(OrganizationMember).where(
        OrganizationMember.organization_id == organization_id,
        OrganizationMember.user_id == user.id,
    )
    result = await db.execute(stmt)
    membership = result.scalar_one_or_none()

    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access Denied: You do not have membership in this organization.",
        )

    # 2. Verify workspace belongs to organization
    ws_stmt = select(Workspace).where(
        Workspace.id == workspace_id,
        Workspace.organization_id == organization_id,
    )
    ws_result = await db.execute(ws_stmt)
    workspace = ws_result.scalar_one_or_none()

    if not workspace:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workspace not found or does not belong to the specified organization.",
        )

    return TenantContext(
        user=user,
        organization_id=organization_id,
        workspace_id=workspace_id,
        member_role=membership.role,
    )


async def verify_workspace_access(
    workspace_id: UUID,
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
) -> TenantContext:
    """Verify that user belongs to an organization that owns workspace_id."""
    stmt = (
        select(Workspace, OrganizationMember)
        .join(OrganizationMember, OrganizationMember.organization_id == Workspace.organization_id)
        .where(
            Workspace.id == workspace_id,
            OrganizationMember.user_id == user.id,
        )
    )
    res = await db.execute(stmt)
    row = res.first()

    if not row:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access Denied: Workspace not found or you do not have access.",
        )

    ws, member = row
    return TenantContext(
        user=user,
        organization_id=ws.organization_id,
        workspace_id=ws.id,
        member_role=member.role,
    )
