"""Email logs + deliverability stats for the dashboard (JWT-authenticated; the API-key equivalents live in transactional.py)."""

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import async_session, get_db
from app.middleware.tenant import get_current_user_from_header, verify_workspace_access
from app.models.models import Email, EmailEvent, EmailStatus, User
from app.services import bulk_sender

router = APIRouter(prefix="/email-logs", tags=["Email Logs"])


def _row(e: Email) -> Dict[str, Any]:
    now = datetime.utcnow()
    disp_status = "CANCELLED" if (e.cancelled_at is not None or e.failure_code == "CANCELLED") else (
        "SCHEDULED" if (e.status == EmailStatus.QUEUED and e.scheduled_at and e.scheduled_at > now) else e.status.value
    )
    return {"id": str(e.id), "to_email": e.to_email, "from_email": e.from_email, "subject": e.subject, "status": disp_status,
            "category": e.category, "priority": e.priority, "tags": e.tags or [], "open_count": e.open_count or 0, "click_count": e.click_count or 0,
            "failure_code": e.failure_code, "failure_message": e.failure_message, "attempt_count": e.attempt_count,
            "scheduled_at": e.scheduled_at.isoformat() if e.scheduled_at else None,
            "sent_at": e.sent_at.isoformat() if e.sent_at else None, "created_at": e.created_at.isoformat() if e.created_at else None}


@router.get("", response_model=List[dict])
async def list_logs(workspace_id: UUID = Query(...), status_filter: Optional[str] = Query(None, alias="status"), q: Optional[str] = None,
                    category: Optional[str] = None, limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
                    db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user_from_header)):
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)
    stmt = select(Email).where(Email.workspace_id == workspace_id)
    if status_filter:
        try:
            stmt = stmt.where(Email.status == EmailStatus(status_filter.upper()))
        except ValueError:
            raise HTTPException(status_code=422, detail="Unknown status")
    if category:
        stmt = stmt.where(Email.category == category)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(Email.to_email.ilike(like) | Email.subject.ilike(like))
    rows = (await db.execute(stmt.order_by(Email.created_at.desc()).limit(limit).offset(offset))).scalars().all()
    return [_row(e) for e in rows]


@router.get("/stats", response_model=dict)
async def stats(workspace_id: UUID = Query(...), days: int = Query(7, ge=1, le=90), db: AsyncSession = Depends(get_db),
                user: User = Depends(get_current_user_from_header)):
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)
    since = datetime.utcnow() - timedelta(days=days)
    by_status = {s.value: n for s, n in (await db.execute(
        select(Email.status, func.count(Email.id)).where(Email.workspace_id == workspace_id, Email.created_at >= since).group_by(Email.status))).all()}
    events = {t: n for t, n in (await db.execute(
        select(EmailEvent.type, func.count(EmailEvent.id)).where(EmailEvent.workspace_id == workspace_id, EmailEvent.created_at >= since).group_by(EmailEvent.type))).all()}
    delivered = by_status.get("SENT", 0) + by_status.get("DELIVERED", 0) + by_status.get("BOUNCED", 0)
    pct = lambda n: round(100.0 * n / delivered, 2) if delivered else 0.0  # noqa: E731
    return {"days": days, "by_status": by_status, "events": events, "attempted": delivered,
            "bounce_rate": pct(by_status.get("BOUNCED", 0)), "complaint_rate": pct(events.get("email.complained", 0)),
            "open_rate": pct(events.get("email.opened", 0)), "click_rate": pct(events.get("email.clicked", 0)),
            "queued": by_status.get("QUEUED", 0) + by_status.get("SENDING", 0), "failed": by_status.get("FAILED", 0)}


@router.get("/{email_id}/events", response_model=List[dict])
async def email_events(email_id: UUID, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user_from_header)):
    e = (await db.execute(select(Email).where(Email.id == email_id))).scalar_one_or_none()
    if not e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Email not found")
    await verify_workspace_access(workspace_id=e.workspace_id, user=user, db=db)
    rows = (await db.execute(select(EmailEvent).where(EmailEvent.email_id == email_id).order_by(EmailEvent.created_at.asc()))).scalars().all()
    return [{"type": r.type, "created_at": r.created_at.isoformat(), "data": r.data} for r in rows]


@router.post("/{email_id}/cancel", response_model=dict)
async def cancel_email_log(email_id: UUID, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user_from_header)):
    e = (await db.execute(select(Email).where(Email.id == email_id))).scalar_one_or_none()
    if not e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Email not found")
    await verify_workspace_access(workspace_id=e.workspace_id, user=user, db=db)
    if e.status != EmailStatus.QUEUED:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Cannot cancel email in status '{e.status.value}'.")
    now = datetime.utcnow()
    e.status = EmailStatus.FAILED
    e.failed_at = now
    e.cancelled_at = now
    e.failure_code = "CANCELLED"
    e.failure_message = "Cancelled from dashboard before sending."
    await db.commit()
    return _row(e)


@router.post("/{email_id}/resend", response_model=dict, status_code=status.HTTP_202_ACCEPTED)
async def resend_email_log(email_id: UUID, background: BackgroundTasks, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user_from_header)):
    orig = (await db.execute(select(Email).where(Email.id == email_id))).scalar_one_or_none()
    if not orig:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Email not found")
    await verify_workspace_access(workspace_id=orig.workspace_id, user=user, db=db)
    now = datetime.utcnow()
    copy = Email(
        workspace_id=orig.workspace_id, to_email=orig.to_email, from_email=orig.from_email, from_name=orig.from_name,
        reply_to=orig.reply_to, cc_emails=orig.cc_emails, bcc_emails=orig.bcc_emails, custom_headers=orig.custom_headers,
        tags=orig.tags, attachments_json=orig.attachments_json, template_id=orig.template_id, subject=orig.subject,
        body=orig.body, body_html=orig.body_html, category=orig.category or "transactional", priority=10,
        track_opens=orig.track_opens, track_clicks=orig.track_clicks, status=EmailStatus.QUEUED,
        scheduled_at=now, queued_at=now,
    )
    db.add(copy)
    await db.commit()
    background.add_task(bulk_sender.send_now, async_session, [copy.id])
    return _row(copy)
