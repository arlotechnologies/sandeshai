"""Outreach Settings & Emergency Outreach Control Endpoints."""

from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.middleware.tenant import get_current_user_from_header, verify_workspace_access
from app.models.models import AuditLog, User, WorkspaceOutreachSettings

router = APIRouter(prefix="/outreach", tags=["Outreach Settings"])


class OutreachSettingsPayload(BaseModel):
    workspace_id: UUID
    sender_name: str
    business_address: str
    default_signature: str
    unsubscribe_text: str
    emergency_paused: bool = False


@router.get("/settings", response_model=dict)
async def get_outreach_settings(
    workspace_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Get workspace outreach configuration and emergency pause status."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)
    stmt = select(WorkspaceOutreachSettings).where(WorkspaceOutreachSettings.workspace_id == workspace_id)
    res = await db.execute(stmt)
    st = res.scalar_one_or_none()

    if not st:
        st = WorkspaceOutreachSettings(
            workspace_id=workspace_id,
            sender_name="Outreach Growth Team",
            business_address="100 Technology Way, San Francisco, CA",
            default_signature="Best regards,\nGrowth Outreach Team",
            unsubscribe_text="If you prefer not to receive future emails, click here to unsubscribe.",
            emergency_paused=False,
        )
        db.add(st)
        await db.commit()
        await db.refresh(st)

    return {
        "id": str(st.id),
        "workspace_id": str(st.workspace_id),
        "sender_name": st.sender_name,
        "business_address": st.business_address,
        "default_signature": st.default_signature,
        "unsubscribe_text": st.unsubscribe_text,
        "emergency_paused": st.emergency_paused,
    }


@router.patch("/settings", response_model=dict)
async def update_outreach_settings(
    body: OutreachSettingsPayload,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Update workspace outreach configuration and footer."""
    await verify_workspace_access(workspace_id=body.workspace_id, user=user, db=db)
    stmt = select(WorkspaceOutreachSettings).where(WorkspaceOutreachSettings.workspace_id == body.workspace_id)
    res = await db.execute(stmt)
    st = res.scalar_one_or_none()

    if not st:
        st = WorkspaceOutreachSettings(workspace_id=body.workspace_id, sender_name=body.sender_name)
        db.add(st)

    st.sender_name = body.sender_name
    st.business_address = body.business_address
    st.default_signature = body.default_signature
    st.unsubscribe_text = body.unsubscribe_text
    st.emergency_paused = body.emergency_paused

    await db.commit()
    await db.refresh(st)
    return {"message": "Outreach settings updated", "emergency_paused": st.emergency_paused}


@router.post("/pause")
async def emergency_pause_outreach(
    workspace_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """EMERGENCY PAUSE ALL OUTREACH for workspace."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)
    stmt = select(WorkspaceOutreachSettings).where(WorkspaceOutreachSettings.workspace_id == workspace_id)
    res = await db.execute(stmt)
    st = res.scalar_one_or_none()

    if not st:
        st = WorkspaceOutreachSettings(workspace_id=workspace_id, sender_name="Growth Team")
        db.add(st)

    st.emergency_paused = True

    db.add(AuditLog(workspace_id=workspace_id, user_id=user.id, action="OUTREACH_EMERGENCY_PAUSED", details={"paused": True}))
    await db.commit()
    return {"emergency_paused": True, "message": "ALL OUTREACH PAUSED IMMEDIATELY"}


@router.post("/resume")
async def emergency_resume_outreach(
    workspace_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Resume outreach operations for workspace."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)
    stmt = select(WorkspaceOutreachSettings).where(WorkspaceOutreachSettings.workspace_id == workspace_id)
    res = await db.execute(stmt)
    st = res.scalar_one_or_none()

    if st:
        st.emergency_paused = False
        db.add(AuditLog(workspace_id=workspace_id, user_id=user.id, action="OUTREACH_RESUMED", details={"paused": False}))
        await db.commit()

    return {"emergency_paused": False, "message": "Outreach operations resumed"}
