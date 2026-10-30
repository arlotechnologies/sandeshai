"""Notifications API — Real event-driven notifications for workspace users."""

from typing import Any, Dict, List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.middleware.tenant import get_current_user_from_header, verify_workspace_access
from app.models.models import Notification, User

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("", response_model=List[Dict[str, Any]])
async def list_notifications(
    workspace_id: UUID = Query(...),
    unread_only: bool = Query(False),
    limit: int = Query(30, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """List real notifications for the authenticated user's workspace."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    stmt = select(Notification).where(Notification.workspace_id == workspace_id)
    if unread_only:
        stmt = stmt.where(Notification.is_read == False)

    stmt = stmt.order_by(Notification.created_at.desc()).limit(limit)
    res = await db.execute(stmt)
    notifications = res.scalars().all()

    out = []
    for n in notifications:
        out.append({
            "id": str(n.id),
            "workspace_id": str(n.workspace_id),
            "type": n.type,
            "title": n.title,
            "message": n.message,
            "link": n.link,
            "is_read": n.is_read,
            "metadata": n.metadata_json,
            "created_at": n.created_at.isoformat(),
        })
    return out


@router.get("/unread-count")
async def get_unread_count(
    workspace_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Get the unread notification badge count."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    stmt = select(func.count(Notification.id)).where(
        Notification.workspace_id == workspace_id,
        Notification.is_read == False,
    )
    res = await db.execute(stmt)
    count = res.scalar() or 0
    return {"unread_count": count}


@router.patch("/{id}/read")
async def mark_notification_read(
    id: UUID,
    workspace_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Mark single notification as read."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    stmt = select(Notification).where(Notification.id == id, Notification.workspace_id == workspace_id)
    res = await db.execute(stmt)
    n = res.scalar_one_or_none()
    if not n:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")

    n.is_read = True
    await db.commit()
    return {"id": str(n.id), "is_read": True}


@router.post("/read-all")
async def mark_all_read(
    workspace_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Mark all workspace notifications as read."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    stmt = select(Notification).where(Notification.workspace_id == workspace_id, Notification.is_read == False)
    res = await db.execute(stmt)
    for n in res.scalars().all():
        n.is_read = True

    await db.commit()
    return {"success": True, "message": "All notifications marked as read"}
