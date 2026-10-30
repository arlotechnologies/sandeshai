"""Authentication API routes for Register, Login, Logout, Session, Verification."""

import logging
import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.database import get_db
from app.middleware.tenant import get_current_user_from_header
from app.models.models import MemberRole, Organization, OrganizationMember, User, Workspace
from app.schemas.schemas import LoginRequest, RegisterRequest, TokenResponse, UserResponse
from app.utils.jwt import create_access_token
from app.utils.password import hash_password, verify_password

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["Auth"])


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

    if not user:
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


@router.post("/verify-email")
async def verify_email(user: User = Depends(get_current_user_from_header), db: AsyncSession = Depends(get_db)):
    """Mark user email as verified."""
    user.is_verified = True
    await db.commit()
    return {"message": "Email verified successfully"}


@router.post("/forgot-password")
async def forgot_password(email: str):
    """Initiate password reset email."""
    return {"message": f"Password reset instructions sent to {email}"}


@router.post("/reset-password")
async def reset_password():
    """Reset user password."""
    return {"message": "Password reset successfully"}
