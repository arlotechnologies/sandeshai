"""Suppression List API Endpoints — Opt-out & bounce management."""

from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.middleware.tenant import get_current_user_from_header, verify_workspace_access
from app.models.models import AuditLog, Lead, LeadStatus, SuppressionList, User

router = APIRouter(prefix="/suppressions", tags=["Suppression List"])


class SuppressionCreatePayload(BaseModel):
    workspace_id: UUID
    email: str = Field(..., min_length=3)
    reason: Optional[str] = "MANUAL"


@router.get("", response_model=List[dict])
async def list_suppressions(
    workspace_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """List all suppressed email addresses for a workspace."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)
    stmt = select(SuppressionList).where(SuppressionList.workspace_id == workspace_id).order_by(SuppressionList.created_at.desc())
    res = await db.execute(stmt)
    items = res.scalars().all()

    return [{
        "id": str(i.id),
        "workspace_id": str(i.workspace_id),
        "email": i.email,
        "reason": i.reason,
        "source": i.source,
        "created_at": i.created_at.isoformat(),
    } for i in items]


@router.post("", response_model=dict)
async def add_suppression(
    body: SuppressionCreatePayload,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Add email address to suppression list."""
    await verify_workspace_access(workspace_id=body.workspace_id, user=user, db=db)
    norm_email = body.email.strip().lower()

    stmt = select(SuppressionList).where(SuppressionList.workspace_id == body.workspace_id, SuppressionList.email == norm_email)
    res = await db.execute(stmt)
    existing = res.scalar_one_or_none()

    if not existing:
        existing = SuppressionList(
            workspace_id=body.workspace_id,
            email=norm_email,
            reason=body.reason or "MANUAL",
            source="MANUAL",
        )
        db.add(existing)

        # Update matching lead status to UNSUBSCRIBED if found
        l_stmt = select(Lead).where(Lead.workspace_id == body.workspace_id, Lead.email == norm_email)
        l_res = await db.execute(l_stmt)
        lead = l_res.scalar_one_or_none()
        if lead:
            lead.status = LeadStatus.UNSUBSCRIBED

        db.add(AuditLog(workspace_id=body.workspace_id, user_id=user.id, action="SUPPRESSION_ADDED", details={"email": norm_email}))
        await db.commit()
        await db.refresh(existing)

    return {"id": str(existing.id), "email": existing.email, "reason": existing.reason}


@router.delete("/{suppression_id}")
async def delete_suppression(
    suppression_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Remove email from suppression list."""
    stmt = select(SuppressionList).where(SuppressionList.id == suppression_id)
    res = await db.execute(stmt)
    item = res.scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Suppression entry not found")

    await verify_workspace_access(workspace_id=item.workspace_id, user=user, db=db)
    await db.delete(item)
    await db.commit()
    return {"message": "Suppression entry removed"}
