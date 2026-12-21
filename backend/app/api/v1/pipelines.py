"""Engine Pipelines API — Inspect live status, queue depths, recent ticks, and manually trigger pipelines."""

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import async_session, get_db
from app.middleware.tenant import get_current_user_from_header, verify_workspace_access
from app.models.models import User
from app.services import pipeline_runner

router = APIRouter(prefix="/pipelines", tags=["Engine Pipelines"])


class TriggerPipelineRequest(BaseModel):
    pipeline: str = "all"  # all | campaign_scheduler | broadcast_dispatcher | bulk_sender | webhook_dispatcher | mailbox_sync | ai_email_analysis | daily_maintenance
    workspace_id: Optional[UUID] = None


@router.get("/status", response_model=dict)
async def pipeline_status(
    workspace_id: Optional[UUID] = Query(None),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Return live telemetry for all 7 engine pipelines and workspace queue depths."""
    if workspace_id is not None:
        await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)
    return await pipeline_runner.get_pipeline_snapshot(db, workspace_id=workspace_id)


@router.post("/run", response_model=dict)
async def trigger_pipeline(
    body: TriggerPipelineRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Manually run one or all engine pipelines immediately."""
    if body.workspace_id is not None:
        await verify_workspace_access(workspace_id=body.workspace_id, user=user, db=db)
    try:
        results = await pipeline_runner.run_pipeline_by_name(async_session, body.pipeline, trigger="manual")
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
    return {"pipeline": body.pipeline, "results": results}
