"""Audit Logging Search & Filtering API Endpoints."""

from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.middleware.rbac import require_permission
from app.middleware.tenant import get_current_user_from_header
from app.models.models import AuditLog, MemberRole, User

router = APIRouter(prefix="/audit-logs", tags=["Audit Logs"])


@router.get("", response_model=List[dict])
async def list_audit_logs(
    organization_id: UUID = Query(...),
    action: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
    _: MemberRole = Depends(require_permission("audit_logs:read")),
):
    """Query searchable organization audit logs (secrets sanitized)."""
    stmt = (
        select(AuditLog)
        .where(AuditLog.organization_id == organization_id)
        .order_by(AuditLog.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    if action:
        stmt = stmt.where(AuditLog.action.ilike(f"%{action}%"))

    res = await db.execute(stmt)
    logs = res.scalars().all()

    return [
        {
            "id": str(log.id),
            "organization_id": str(log.organization_id) if log.organization_id else None,
            "workspace_id": str(log.workspace_id) if log.workspace_id else None,
            "user_id": str(log.user_id) if log.user_id else None,
            "action": log.action,
            "details": log.details or {},
            "created_at": log.created_at.isoformat(),
        }
        for log in logs
    ]
