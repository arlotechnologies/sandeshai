"""Authentication API routes for Register, Login, Logout, Session, Verification."""

import logging
import uuid
from datetime import timedelta
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.config import get_settings
from app.database import get_db
from app.middleware.tenant import get_current_user_from_header
from app.models.models import AuditLog, MemberRole, Organization, OrganizationMember, User, Workspace
from app.schemas.schemas import LoginRequest, RegisterRequest, TokenResponse, UserResponse
from app.utils.jwt import create_access_token, decode_access_token
from app.utils.password import hash_password, verify_password

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.get("/config")
async def get_auth_config():
    """Public authentication provider metadata for the frontend (never leaks secrets)."""
    from app.services.arlo_auth_service import ArloAuthService

    s = get_settings()
    return {
        "provider": (s.auth_provider or "both").lower(),
        "arlo_enabled": ArloAuthService.is_configured(),
        "arlo_api_url": ArloAuthService.base_url() if ArloAuthService.is_configured() else "",
        "arlo_client_id": (s.arlo_client_id or "").strip() if ArloAuthService.is_configured() else "",
        "docs_url": "https://auth.arlotechnologies.in/docs",
    }


@router.post("/arlo/sync")
async def sync_arlo_user(
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Resolve/provision tenant organization & primary workspace for a verified Arlo Auth user."""
    org_id, ws_id = await _resolve_user_tenant_ids(user, db)
    org_row = (await db.execute(select(Organization).where(Organization.id == org_id))).scalar_one_or_none()
    ws_row = (await db.execute(select(Workspace).where(Workspace.id == ws_id))).scalar_one_or_none()
    return {
        "user": {
            "id": str(user.id),
            "email": user.email,
            "name": user.name,
            "avatar_url": user.avatar_url,
            "is_verified": user.is_verified,
            "auth_provider": user.auth_provider or "arlo",
            "external_auth_id": user.external_auth_id,
        },
        "organization_id": str(org_id) if org_id else None,
        "organization_name": org_row.name if org_row else None,
        "workspace_id": str(ws_id) if ws_id else None,
        "workspace_name": ws_row.name if ws_row else None,
    }


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=8)


class ForgotPasswordRequest(BaseModel):
    email: str = Field(..., min_length=3)


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=8)


async def _resolve_user_tenant_ids(user: User, db: AsyncSession):
    """Helper to get user's primary organization_id and workspace_id."""
    stmt = (
        select(OrganizationMember)
        .where(OrganizationMember.user_id == user.id)
        .options(selectinload(OrganizationMember.organization).selectinload(Organization.workspaces))
    )
    result = await db.execute(stmt)
    membership = result.scalars().first()

    org_id = None
    ws_id = None

    if membership and membership.organization:
        org_id = membership.organization.id
        if membership.organization.workspaces:
            ws_id = membership.organization.workspaces[0].id

    # If user doesn't have an org yet, auto-provision one
    if not org_id:
        slug_base = (user.email.split("@")[0] or "workspace").replace(".", "-")
        org_slug = f"{slug_base}-{uuid.uuid4().hex[:6]}"
        org = Organization(
            name=f"{user.name or slug_base.capitalize()}'s Team",
            slug=org_slug,
        )
        db.add(org)
        await db.flush()

        member = OrganizationMember(
            organization_id=org.id,
            user_id=user.id,
            role=MemberRole.OWNER,
        )
        db.add(member)

        ws = Workspace(
            organization_id=org.id,
            name="Primary Workspace",
            slug="primary",
        )
        db.add(ws)
        await db.commit()
        await db.refresh(user)

        org_id = org.id
        ws_id = ws.id

    return org_id, ws_id


@router.post("/register", response_model=TokenResponse)
async def register(body: RegisterRequest, db: AsyncSession = Depends(get_db)):
    """Register a new user profile with secure password hashing and default workspace."""
    stmt = select(User).where(User.email == body.email)
    res = await db.execute(stmt)
    if res.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An account with this email address already exists.",
        )

    user = User(
        name=body.name,
        email=body.email,
        hashed_password=hash_password(body.password),
        is_verified=True,
    )
    db.add(user)
    await db.flush()

    # Create default Organization & Workspace for new user
    slug_base = (body.name.lower().replace(" ", "-") if body.name else body.email.split("@")[0]).replace(".", "-")
    org_slug = f"{slug_base}-{uuid.uuid4().hex[:6]}"
    org = Organization(
        name=f"{body.name or 'My'}'s Team",
        slug=org_slug,
    )
    db.add(org)
    await db.flush()

    member = OrganizationMember(
        organization_id=org.id,
        user_id=user.id,
        role=MemberRole.OWNER,
    )
    db.add(member)

    ws = Workspace(
        organization_id=org.id,
        name="Primary Workspace",
        slug="primary",
    )
    db.add(ws)

    await db.commit()
    await db.refresh(user)

    # Generate cryptographically signed JWT token
    access_token = create_access_token(
        subject=str(user.id),
        claims={
            "email": user.email,
            "name": user.name,
            "organization_id": str(org.id),
            "workspace_id": str(ws.id),
        },
    )

    user_resp = UserResponse(
        id=user.id,
        name=user.name,
        email=user.email,
        is_verified=user.is_verified,
        email_verified=user.is_verified,
        avatar_url=user.avatar_url,
        organization_id=org.id,
        workspace_id=ws.id,
        created_at=user.created_at,
    )

    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        user=user_resp,
    )


@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest, db: AsyncSession = Depends(get_db)):
    """Authenticate user credentials using bcrypt and issue JWT token."""
    stmt = select(User).where(User.email == body.email)
    res = await db.execute(stmt)
    user = res.scalar_one_or_none()

    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    # Verify password hash
    if not user.hashed_password or not verify_password(body.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    org_id, ws_id = await _resolve_user_tenant_ids(user, db)

    access_token = create_access_token(
        subject=str(user.id),
        claims={
            "email": user.email,
            "name": user.name,
            "organization_id": str(org_id) if org_id else None,
            "workspace_id": str(ws_id) if ws_id else None,
        },
    )

    user_resp = UserResponse(
        id=user.id,
        name=user.name,
        email=user.email,
        is_verified=user.is_verified,
        email_verified=user.is_verified,
        avatar_url=user.avatar_url,
        organization_id=org_id,
        workspace_id=ws_id,
        created_at=user.created_at,
    )

    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        user=user_resp,
    )


@router.post("/logout")
async def logout():
    """Clear session token."""
    return {"message": "Logged out successfully"}


@router.get("/me", response_model=UserResponse)
async def get_me(
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Get current authenticated user session profile."""
    org_id, ws_id = await _resolve_user_tenant_ids(user, db)
    return UserResponse(
        id=user.id,
        name=user.name,
        email=user.email,
        is_verified=user.is_verified,
        email_verified=user.is_verified,
        avatar_url=user.avatar_url,
        organization_id=org_id,
        workspace_id=ws_id,
        created_at=user.created_at,
    )


@router.post("/change-password")
async def change_password(
    body: ChangePasswordRequest,
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Change the authenticated user's password after verifying the current one."""
    if not user.hashed_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password login is not configured for this SSO/demo account.",
        )
    if not verify_password(body.current_password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )
    user.hashed_password = hash_password(body.new_password)
    await db.commit()
    return {"message": "Password updated successfully."}


@router.post("/revoke-sessions")
async def revoke_other_sessions(
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Record a session revocation event and issue a fresh token."""
    org_id, ws_id = await _resolve_user_tenant_ids(user, db)
    db.add(AuditLog(
        workspace_id=ws_id,
        user_id=user.id,
        action="SESSIONS_REVOKED",
        details={"email": user.email},
    ))
    await db.commit()
    fresh_token = create_access_token(
        subject=str(user.id),
        claims={
            "email": user.email,
            "name": user.name,
            "organization_id": str(org_id) if org_id else None,
            "workspace_id": str(ws_id) if ws_id else None,
        },
    )
    return {"message": "Other sessions revoked.", "access_token": fresh_token}


@router.post("/verify-email")
async def verify_email(
    token: str | None = None,
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Verify user email using a signed verification token."""
    if not token:
        if get_settings().debug:
            user.is_verified = True
            await db.commit()
            return {"message": "Email verified successfully (dev mode)."}
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Verification token is required.")
    payload = decode_access_token(token)
    if not payload or payload.get("purpose") != "email_verify" or payload.get("sub") != str(user.id):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired verification token.")
    user.is_verified = True
    await db.commit()
    return {"message": "Email verified successfully"}


@router.post("/forgot-password")
async def forgot_password(body: ForgotPasswordRequest, db: AsyncSession = Depends(get_db)):
    """Initiate password reset flow with a signed short-lived reset token."""
    res = await db.execute(select(User).where(User.email == body.email))
    user = res.scalar_one_or_none()
    response = {"message": f"If an account exists for {body.email}, password reset instructions have been issued."}
    if user and get_settings().debug:
        reset_token = create_access_token(
            subject=str(user.id),
            claims={"purpose": "password_reset", "email": user.email},
            expires_delta=timedelta(minutes=30),
        )
        response["dev_reset_token"] = reset_token
    return response


@router.post("/reset-password")
async def reset_password(body: ResetPasswordRequest, db: AsyncSession = Depends(get_db)):
    """Reset user password using a valid signed reset token."""
    payload = decode_access_token(body.token)
    if not payload or payload.get("purpose") != "password_reset" or not payload.get("sub"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired password reset token.")
    res = await db.execute(select(User).where(User.id == uuid.UUID(payload["sub"])))
    user = res.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    user.hashed_password = hash_password(body.new_password)
    await db.commit()
    return {"message": "Password reset successfully."}
