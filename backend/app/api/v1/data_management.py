"""Data Export, Account Deletion & Organization Deletion API Endpoints."""

import datetime
import json
import os
import tempfile
from pathlib import Path
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.config import get_settings
from app.database import get_db
from app.middleware.rbac import require_permission
from app.middleware.tenant import get_current_user_from_header, verify_workspace_access
from app.models.models import (
    AuditLog,
    Campaign,
    CampaignStatus,
    Company,
    DataExportJob,
    Deal,
    Lead,
    MemberRole,
    Organization,
    OrganizationMember,
    User,
    Workspace,
)

router = APIRouter(prefix="/data", tags=["Data Management & Security"])
EXPORT_DIR = Path(tempfile.gettempdir()) / "sandesh_exports"
EXPORT_DIR.mkdir(parents=True, exist_ok=True)


class ExportRequestPayload(BaseModel):
    workspace_id: UUID


@router.post("/export", response_model=dict)
async def trigger_workspace_export(
    body: ExportRequestPayload,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Generate a real JSON archive of workspace CRM, leads, companies, campaigns, and deals."""
    await verify_workspace_access(workspace_id=body.workspace_id, user=user, db=db)

    leads = (await db.execute(select(Lead).where(Lead.workspace_id == body.workspace_id))).scalars().all()
    companies = (await db.execute(select(Company).where(Company.workspace_id == body.workspace_id))).scalars().all()
    campaigns = (await db.execute(select(Campaign).where(Campaign.workspace_id == body.workspace_id))).scalars().all()
    deals = (await db.execute(select(Deal).where(Deal.workspace_id == body.workspace_id))).scalars().all()

    payload = {
        "workspace_id": str(body.workspace_id),
        "exported_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "counts": {
            "leads": len(leads),
            "companies": len(companies),
            "campaigns": len(campaigns),
            "deals": len(deals),
        },
        "leads": [
            {
                "id": str(l.id),
                "first_name": l.first_name,
                "last_name": l.last_name,
                "email": l.email,
                "job_title": l.job_title,
                "status": l.status.value if hasattr(l.status, "value") else str(l.status),
                "ai_score": l.ai_score,
            }
            for l in leads
        ],
        "companies": [
            {"id": str(c.id), "name": c.name, "domain": c.domain, "industry": c.industry, "company_size": c.company_size}
            for c in companies
        ],
        "campaigns": [
            {
                "id": str(c.id),
                "name": c.name,
                "status": c.status.value if hasattr(c.status, "value") else str(c.status),
                "sent_count": c.sent_count,
                "replies_count": c.replies_count,
            }
            for c in campaigns
        ],
        "deals": [
            {"id": str(d.id), "title": d.title, "value": float(d.value or 0.0)}
            for d in deals
        ],
    }

    settings = get_settings()
    job = DataExportJob(
        workspace_id=body.workspace_id,
        requested_by=user.id,
        status="COMPLETED",
        expires_at=datetime.datetime.utcnow() + datetime.timedelta(days=1),
    )
    db.add(job)
    await db.flush()

    export_path = EXPORT_DIR / f"{job.id}.json"
    export_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    job.download_url = f"{settings.backend_url.rstrip('/')}/api/v1/data/download/{job.id}"
    await db.commit()
    await db.refresh(job)

    return {
        "job_id": str(job.id),
        "status": job.status,
        "download_url": job.download_url,
        "counts": payload["counts"],
        "expires_at": job.expires_at.isoformat(),
    }


@router.get("/download/{job_id}")
async def download_workspace_export(
    job_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Download a completed workspace export archive (tenant-verified)."""
    job = (await db.execute(select(DataExportJob).where(DataExportJob.id == job_id))).scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Export job not found")
    await verify_workspace_access(workspace_id=job.workspace_id, user=user, db=db)

    export_path = EXPORT_DIR / f"{job.id}.json"
    if not export_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Export file expired or missing")

    return FileResponse(
        path=str(export_path),
        media_type="application/json",
        filename=f"sandesh-export-{job.workspace_id}.json",
    )


@router.post("/account-delete")
async def delete_user_account(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Delete current user account while enforcing sole-owner protection."""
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
    """Owner-only: Set organization status to DELETION_PENDING and pause active campaigns."""
    stmt = select(Organization).where(Organization.id == organization_id)
    res = await db.execute(stmt)
    org = res.scalar_one_or_none()
    if not org:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")

    org.status = "DELETION_PENDING"
    ws_ids = (await db.execute(select(Workspace.id).where(Workspace.organization_id == org.id))).scalars().all()
    paused = 0
    if ws_ids:
        active_cmps = (await db.execute(
            select(Campaign).where(Campaign.workspace_id.in_(ws_ids), Campaign.status == CampaignStatus.ACTIVE)
        )).scalars().all()
        for cmp in active_cmps:
            cmp.status = CampaignStatus.PAUSED
            paused += 1

    db.add(AuditLog(
        organization_id=org.id,
        user_id=user.id,
        action="ORGANIZATION_DELETION_REQUESTED",
        details={"name": org.name, "paused_campaigns": paused},
    ))
    await db.commit()

    return {"message": f"Organization set to DELETION_PENDING state. {paused} active campaign(s) paused."}
