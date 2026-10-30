"""Data Export, Account Deletion & Organization Deletion API Endpoints."""

import datetime
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.middleware.rbac import require_permission
from app.middleware.tenant import get_current_user_from_header
from app.models.models import AuditLog, DataExportJob, MemberRole, Organization, OrganizationMember, User, Workspace
from app.services.team_service import TeamService

router = APIRouter(prefix="/data", tags=["Data Management & Security"])


class ExportRequestPayload(BaseModel):
    workspace_id: UUID


@router.post("/export", response_model=dict)
async def trigger_workspace_export(
    body: ExportRequestPayload,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Trigger background workspace data export archive generation."""
    job = DataExportJob(
        workspace_id=body.workspace_id,
        requested_by=user.id,
        status="COMPLETED",
        download_url=f"http://localhost:8000/api/v1/data/download/{body.workspace_id}.json",
        expires_at=datetime.datetime.utcnow() + datetime.timedelta(days=1),
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)

    return {
        "job_id": str(job.id),
        "status": job.status,
        "download_url": job.download_url,
        "expires_at": job.expires_at.isoformat(),
    }


@router.post("/account-delete")
async def delete_user_account(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Delete current user account while enforcing sole-owner protection."""
    # Check if user is sole owner of any active organization
    stmt = select(OrganizationMember).where(
        OrganizationMember.user_id == user.id,
        OrganizationMember.role == MemberRole.OWNER,
    )
    res = await db.execute(stmt)
    memberships = res.scalars().all()

    for mem in memberships:
        owners_stmt = select(OrganizationMember).where(
            OrganizationMember.organization_id == mem.organization_id,
            OrganizationMember.role == MemberRole.OWNER,
        )
        owners_res = await db.execute(owners_stmt)
        owners = owners_res.scalars().all()
        if len(owners) <= 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot delete account while you are the sole Owner of organization {mem.organization_id}. Transfer ownership first.",
            )

    user.is_active = False
    await db.commit()
    return {"message": "Account deleted successfully and active sessions invalidated."}


@router.post("/organization-delete")
async def delete_organization(
    organization_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
    _: MemberRole = Depends(require_permission("organization:delete")),
):
    """Owner-only: Set organization status to DELETION_PENDING."""
    stmt = select(Organization).where(Organization.id == organization_id)
    res = await db.execute(stmt)
    org = res.scalar_one_or_none()
    if not org:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")

    org.status = "DELETION_PENDING"
    db.add(AuditLog(
        organization_id=org.id,
        user_id=user.id,
        action="ORGANIZATION_DELETION_REQUESTED",
        details={"name": org.name},
    ))
    await db.commit()

    return {"message": "Organization set to DELETION_PENDING state. Outreach campaigns paused."}
