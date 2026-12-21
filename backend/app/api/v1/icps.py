"""ICP Profile Management & AI Generator Endpoints."""

from typing import List
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.ai.services.intelligence_service import IntelligenceService
from app.database import get_db
from app.middleware.tenant import get_current_user_from_header, verify_workspace_access
from app.models.models import ICPProfile, User
from app.schemas.schemas import ICPCreateRequest, ICPGenerateRequest, ICPResponse, ICPUpdateRequest

router = APIRouter(prefix="/icps", tags=["ICP Profiles"])


@router.get("", response_model=List[ICPResponse])
async def list_icps(
    workspace_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """List all Ideal Customer Profiles for a workspace."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)
    stmt = select(ICPProfile).where(ICPProfile.workspace_id == workspace_id).order_by(ICPProfile.created_at.desc())
    res = await db.execute(stmt)
    return res.scalars().all()


@router.post("", response_model=ICPResponse)
async def create_icp(
    body: ICPCreateRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Create a new Ideal Customer Profile (manual mode or review save)."""
    await verify_workspace_access(workspace_id=body.workspace_id, user=user, db=db)
    icp = ICPProfile(
        workspace_id=body.workspace_id,
        name=body.name,
        description=body.description,
        target_industries=body.target_industries,
        target_locations=body.target_locations,
        target_company_sizes=body.target_company_sizes,
        target_job_titles=body.target_job_titles,
        target_departments=body.target_departments,
        target_seniority=body.target_seniority,
        keywords=body.keywords,
        exclusions=body.exclusions,
        pain_points=body.pain_points,
        value_propositions=body.value_propositions,
        status=body.status or "ACTIVE",
        created_by=user.id,
    )
    db.add(icp)
    await db.commit()
    await db.refresh(icp)
    return icp


@router.post("/generate")
async def generate_icp_draft(
    body: ICPGenerateRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Generate structured ICP criteria draft from natural language description (AI Mode)."""
    await verify_workspace_access(workspace_id=body.workspace_id, user=user, db=db)
    intel_svc = IntelligenceService()
    try:
        draft = await intel_svc.generate_icp_criteria(
            db=db,
            workspace_id=body.workspace_id,
            user_description=body.description,
            user_id=user.id,
        )
        return draft
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"AI ICP generation failed: {str(e)}",
        )


@router.get("/{icp_id}", response_model=ICPResponse)
async def get_icp(
    icp_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Get single ICP Profile details."""
    stmt = select(ICPProfile).where(ICPProfile.id == icp_id)
    res = await db.execute(stmt)
    icp = res.scalar_one_or_none()
    if not icp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ICP Profile not found")
    await verify_workspace_access(workspace_id=icp.workspace_id, user=user, db=db)
    return icp


@router.patch("/{icp_id}", response_model=ICPResponse)
async def update_icp(
    icp_id: UUID,
    body: ICPUpdateRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Update ICP Profile criteria."""
    stmt = select(ICPProfile).where(ICPProfile.id == icp_id)
    res = await db.execute(stmt)
    icp = res.scalar_one_or_none()
    if not icp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ICP Profile not found")
    await verify_workspace_access(workspace_id=icp.workspace_id, user=user, db=db)

    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(icp, field, value)

    await db.commit()
    await db.refresh(icp)
    return icp


@router.delete("/{icp_id}")
async def delete_icp(
    icp_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Delete an ICP Profile."""
    stmt = select(ICPProfile).where(ICPProfile.id == icp_id)
    res = await db.execute(stmt)
    icp = res.scalar_one_or_none()
    if not icp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ICP Profile not found")
    await verify_workspace_access(workspace_id=icp.workspace_id, user=user, db=db)

    await db.delete(icp)
    await db.commit()
    return {"message": "ICP Profile deleted successfully"}
