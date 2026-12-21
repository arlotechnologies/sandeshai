"""Lead Enrichment & Duplicate Merge API Endpoints."""

from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.middleware.tenant import get_current_user_from_header, verify_workspace_access
from app.models.models import User
from app.services.enrichment_service import EnrichmentService

router = APIRouter(prefix="/enrichment", tags=["Lead Enrichment"])


class MergeLeadsPayload(BaseModel):
    workspace_id: UUID
    primary_lead_id: UUID
    duplicate_lead_id: UUID


@router.get("/duplicates")
async def find_workspace_duplicates(
    workspace_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Scan workspace leads for duplicate email & name signals."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)
    return await EnrichmentService.find_duplicates_for_workspace(db, workspace_id)


@router.post("/merge")
async def merge_duplicate_leads(
    body: MergeLeadsPayload,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Merge duplicate lead into primary lead, preserving all deals, tasks, notes, and activity history."""
    await verify_workspace_access(workspace_id=body.workspace_id, user=user, db=db)
    try:
        return await EnrichmentService.merge_leads(
            db=db,
            workspace_id=body.workspace_id,
            primary_lead_id=body.primary_lead_id,
            duplicate_lead_id=body.duplicate_lead_id,
            user_id=user.id,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
