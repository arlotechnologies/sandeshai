"""Onboarding API routes."""

import re
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.middleware.tenant import get_current_user_from_header
from app.models.models import (
    MemberRole,
    Organization,
    OrganizationMember,
    OrganizationProfile,
    User,
    Workspace,
    WorkspaceSettings,
)
from app.schemas.schemas import OnboardingResponse, OnboardingSubmitRequest

router = APIRouter(prefix="/onboarding", tags=["Onboarding"])


def slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    return re.sub(r"[\s_-]+", "-", text)


@router.post("", response_model=OnboardingResponse)
async def submit_onboarding(
    body: OnboardingSubmitRequest,
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Submit 7-step onboarding data, creating Organization, OrganizationMember, OrganizationProfile, and Workspace."""
    # 1. Update user profile
    user.name = body.full_name
    user.role_in_app = body.role

    # 2. Check if organization already exists or create new
    org_slug = slugify(body.company_name)
    stmt = select(Organization).where(Organization.slug == org_slug)
    res = await db.execute(stmt)
    org = res.scalar_one_or_none()

    if not org:
        org = Organization(name=body.company_name, slug=org_slug)
        db.add(org)
        await db.flush()

        member = OrganizationMember(
            organization_id=org.id,
            user_id=user.id,
            role=MemberRole.OWNER,
        )
        db.add(member)
    else:
        # Check membership
        m_stmt = select(OrganizationMember).where(
            OrganizationMember.organization_id == org.id,
            OrganizationMember.user_id == user.id,
        )
        m_res = await db.execute(m_stmt)
        if not m_res.scalar_one_or_none():
            member = OrganizationMember(
                organization_id=org.id,
                user_id=user.id,
                role=MemberRole.MEMBER,
            )
            db.add(member)

    # 3. Create or update OrganizationProfile
    p_stmt = select(OrganizationProfile).where(OrganizationProfile.organization_id == org.id)
    p_res = await db.execute(p_stmt)
    profile = p_res.scalar_one_or_none()

    if not profile:
        profile = OrganizationProfile(
            organization_id=org.id,
            website=body.website,
            industry=body.industry,
            company_size=body.company_size,
            offering_name=body.offering_name,
            offering_description=body.offering_description,
            value_prop=body.value_prop,
            target_industries=body.target_industries,
            target_locations=body.target_locations,
            target_roles=body.target_roles,
            primary_goal=body.primary_goal,
        )
        db.add(profile)
    else:
        profile.website = body.website
        profile.industry = body.industry
        profile.company_size = body.company_size
        profile.offering_name = body.offering_name
        profile.offering_description = body.offering_description
        profile.value_prop = body.value_prop
        profile.target_industries = body.target_industries
        profile.target_locations = body.target_locations
        profile.target_roles = body.target_roles
        profile.primary_goal = body.primary_goal

    # 4. Create default Workspace
    ws_name = body.workspace_name or "Sales Outreach"
    ws = Workspace(
        organization_id=org.id,
        name=ws_name,
        slug=slugify(ws_name),
        description="Primary sales outreach workspace",
    )
    db.add(ws)
    await db.flush()

    settings = WorkspaceSettings(workspace_id=ws.id, timezone="UTC", daily_email_limit=500)
    db.add(settings)

    await db.commit()
    await db.refresh(org)
    await db.refresh(ws)

    return OnboardingResponse(
        organization=org,
        workspace=ws,
        profile_saved=True,
    )
