"""Resend-style Broadcasts API — one-off mass emails to Audiences or Smart Lists (dual auth: API key or JWT)."""

import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Query, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import async_session, get_db
from app.middleware.dual_auth import resolve_principal
from app.models.models import Audience, Broadcast, Email, EmailStatus, SmartList
from app.services import bulk_sender
from app.services import send_providers as sp
from app.services.broadcast_service import enqueue_broadcast
from app.services.domain_service import domain_of, verified_domain_for

router = APIRouter(prefix="/broadcasts", tags=["Broadcasts"])
_bearer = HTTPBearer(auto_error=False)
_EMAIL_RE = re.compile(r"^[^@\s<>]+@[^@\s<>]+\.[^@\s<>]{2,}$")


class BroadcastTag(BaseModel):
    name: str = Field(..., min_length=1, max_length=256)
    value: str = Field(..., min_length=1, max_length=256)


class BroadcastCreate(BaseModel):
    workspace_id: Optional[UUID] = None
    audience_id: Optional[UUID] = None
    smart_list_id: Optional[UUID] = None
    template_id: Optional[UUID] = None
    name: str = Field(..., min_length=1, max_length=255)
    from_: str = Field(..., alias="from")
    reply_to: Optional[str] = None
    subject: str = Field(..., min_length=1, max_length=512)
    html: Optional[str] = None
    text: Optional[str] = None
    track_opens: bool = True
    track_clicks: bool = True
    tags: Optional[List[BroadcastTag]] = None
    scheduled_at: Optional[datetime] = None

    model_config = {"populate_by_name": True}


class BroadcastUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    subject: Optional[str] = Field(None, min_length=1, max_length=512)
    html: Optional[str] = None
    text: Optional[str] = None
    scheduled_at: Optional[datetime] = None
    track_opens: Optional[bool] = None
    track_clicks: Optional[bool] = None


def _split_from(value: str):
    value = value.strip()
    if "<" in value and value.endswith(">"):
        name, addr = value.rsplit("<", 1)
        return name.strip().strip('"'), addr.rstrip(">").strip()
    return "", value


def _to_naive_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


async def _present(db: AsyncSession, b: Broadcast, include_stats: bool = False) -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "id": str(b.id),
        "workspace_id": str(b.workspace_id),
        "audience_id": str(b.audience_id) if b.audience_id else None,
        "smart_list_id": str(b.smart_list_id) if b.smart_list_id else None,
        "template_id": str(b.template_id) if b.template_id else None,
        "name": b.name,
        "from": f"{b.from_name} <{b.from_email}>" if b.from_name else b.from_email,
        "from_email": b.from_email,
        "reply_to": b.reply_to,
        "subject": b.subject,
        "status": b.status,
        "track_opens": b.track_opens,
        "track_clicks": b.track_clicks,
        "tags": b.tags or [],
        "total_recipients": b.total_recipients,
        "queued_count": b.queued_count,
        "suppressed_count": b.suppressed_count,
        "scheduled_at": b.scheduled_at.isoformat() if b.scheduled_at else None,
        "sent_at": b.sent_at.isoformat() if b.sent_at else None,
        "created_at": b.created_at.isoformat() if b.created_at else None,
    }
    if include_stats:
        by_status = {
            s.value: n
            for s, n in (
                await db.execute(
                    select(Email.status, func.count(Email.id)).where(Email.broadcast_id == b.id).group_by(Email.status)
                )
            ).all()
        }
        opens = (await db.execute(select(func.sum(Email.open_count)).where(Email.broadcast_id == b.id))).scalar() or 0
        clicks = (await db.execute(select(func.sum(Email.click_count)).where(Email.broadcast_id == b.id))).scalar() or 0
        out["stats"] = {"by_status": by_status, "opens": int(opens), "clicks": int(clicks)}
        out["html"] = b.body_html
        out["text"] = b.body_text
    return out


async def _ws_for_jwt(db: AsyncSession, broadcast_id: UUID, workspace_id: Optional[UUID], x_api_key, auth):
    if workspace_id is None and not x_api_key and not (auth and auth.credentials.startswith("nx_")):
        existing = (await db.execute(select(Broadcast.workspace_id).where(Broadcast.id == broadcast_id))).scalar_one_or_none()
        if not existing:
            raise HTTPException(status_code=404, detail="Broadcast not found")
        return existing
    return workspace_id


@router.get("", response_model=List[dict])
async def list_broadcasts(
    workspace_id: Optional[UUID] = Query(None),
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    auth: Optional[HTTPAuthorizationCredentials] = Security(_bearer),
    db: AsyncSession = Depends(get_db),
):
    principal = await resolve_principal(db, "broadcasts:read", workspace_id, x_api_key, auth)
    rows = (
        await db.execute(select(Broadcast).where(Broadcast.workspace_id == principal.workspace_id).order_by(Broadcast.created_at.desc()))
    ).scalars().all()
    return [await _present(db, b) for b in rows]


@router.post("", response_model=dict, status_code=status.HTTP_201_CREATED)
async def create_broadcast(
    body: BroadcastCreate,
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    auth: Optional[HTTPAuthorizationCredentials] = Security(_bearer),
    db: AsyncSession = Depends(get_db),
):
    principal = await resolve_principal(db, "broadcasts:write", body.workspace_id, x_api_key, auth)
    if not body.audience_id and not body.smart_list_id:
        raise HTTPException(status_code=422, detail="Provide 'audience_id' and/or 'smart_list_id'.")
    if not (body.html or body.text or body.template_id):
        raise HTTPException(status_code=422, detail="Provide 'html', 'text', or 'template_id'.")

    from_name, from_addr = _split_from(body.from_)
    if not _EMAIL_RE.match(from_addr):
        raise HTTPException(status_code=422, detail="Invalid 'from' address.")

    if body.audience_id:
        if not (await db.execute(select(Audience.id).where(Audience.id == body.audience_id, Audience.workspace_id == principal.workspace_id))).first():
            raise HTTPException(status_code=404, detail="Audience not found in workspace.")
    if body.smart_list_id:
        if not (await db.execute(select(SmartList.id).where(SmartList.id == body.smart_list_id, SmartList.workspace_id == principal.workspace_id))).first():
            raise HTTPException(status_code=404, detail="Smart list not found in workspace.")

    sched = _to_naive_utc(body.scheduled_at)
    status_val = "SCHEDULED" if (sched and sched > datetime.utcnow()) else "DRAFT"
    b = Broadcast(
        workspace_id=principal.workspace_id,
        audience_id=body.audience_id,
        smart_list_id=body.smart_list_id,
        template_id=body.template_id,
        name=body.name.strip(),
        from_email=from_addr,
        from_name=from_name or None,
        reply_to=body.reply_to,
        subject=body.subject.strip(),
        body_html=body.html,
        body_text=body.text,
        track_opens=body.track_opens,
        track_clicks=body.track_clicks,
        tags=[{"name": t.name.strip(), "value": t.value.strip()} for t in body.tags] if body.tags else None,
        scheduled_at=sched,
        status=status_val,
    )
    db.add(b)
    await db.commit()
    await db.refresh(b)
    return await _present(db, b, include_stats=True)


@router.get("/{broadcast_id}", response_model=dict)
async def get_broadcast(
    broadcast_id: UUID,
    workspace_id: Optional[UUID] = Query(None),
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    auth: Optional[HTTPAuthorizationCredentials] = Security(_bearer),
    db: AsyncSession = Depends(get_db),
):
    ws = await _ws_for_jwt(db, broadcast_id, workspace_id, x_api_key, auth)
    principal = await resolve_principal(db, "broadcasts:read", ws, x_api_key, auth)
    b = (await db.execute(select(Broadcast).where(Broadcast.id == broadcast_id, Broadcast.workspace_id == principal.workspace_id))).scalar_one_or_none()
    if not b:
        raise HTTPException(status_code=404, detail="Broadcast not found")
    return await _present(db, b, include_stats=True)


@router.patch("/{broadcast_id}", response_model=dict)
async def update_broadcast(
    broadcast_id: UUID,
    body: BroadcastUpdate,
    workspace_id: Optional[UUID] = Query(None),
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    auth: Optional[HTTPAuthorizationCredentials] = Security(_bearer),
    db: AsyncSession = Depends(get_db),
):
    ws = await _ws_for_jwt(db, broadcast_id, workspace_id, x_api_key, auth)
    principal = await resolve_principal(db, "broadcasts:write", ws, x_api_key, auth)
    b = (await db.execute(select(Broadcast).where(Broadcast.id == broadcast_id, Broadcast.workspace_id == principal.workspace_id))).scalar_one_or_none()
    if not b:
        raise HTTPException(status_code=404, detail="Broadcast not found")
    if b.status not in ("DRAFT", "SCHEDULED"):
        raise HTTPException(status_code=409, detail=f"Cannot modify broadcast in status '{b.status}'.")
    if body.name is not None:
        b.name = body.name.strip()
    if body.subject is not None:
        b.subject = body.subject.strip()
    if body.html is not None:
        b.body_html = body.html
    if body.text is not None:
        b.body_text = body.text
    if body.track_opens is not None:
        b.track_opens = body.track_opens
    if body.track_clicks is not None:
        b.track_clicks = body.track_clicks
    if body.scheduled_at is not None:
        sched = _to_naive_utc(body.scheduled_at)
        b.scheduled_at = sched
        b.status = "SCHEDULED" if (sched and sched > datetime.utcnow()) else "DRAFT"
    await db.commit()
    await db.refresh(b)
    return await _present(db, b, include_stats=True)


@router.post("/{broadcast_id}/send", response_model=dict, status_code=status.HTTP_202_ACCEPTED)
async def send_broadcast(
    broadcast_id: UUID,
    background: BackgroundTasks,
    workspace_id: Optional[UUID] = Query(None),
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    auth: Optional[HTTPAuthorizationCredentials] = Security(_bearer),
    db: AsyncSession = Depends(get_db),
):
    ws = await _ws_for_jwt(db, broadcast_id, workspace_id, x_api_key, auth)
    principal = await resolve_principal(db, "broadcasts:write", ws, x_api_key, auth)
    b = (await db.execute(select(Broadcast).where(Broadcast.id == broadcast_id, Broadcast.workspace_id == principal.workspace_id))).scalar_one_or_none()
    if not b:
        raise HTTPException(status_code=404, detail="Broadcast not found")
    if b.status not in ("DRAFT", "SCHEDULED"):
        raise HTTPException(status_code=409, detail=f"Broadcast is already in status '{b.status}'.")

    settings = get_settings()
    if settings.mail_require_verified_domain and not sp.is_development_mode():
        if not await verified_domain_for(db, b.workspace_id, b.from_email):
            raise HTTPException(status_code=403, detail=f"Domain '{domain_of(b.from_email)}' is not verified for this workspace.")

    try:
        res = await enqueue_broadcast(db, b)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    if res.get("queued", 0) > 0:
        background.add_task(bulk_sender.run_send_cycle, async_session, 15)

    return {"id": str(b.id), "status": b.status, **res}


@router.post("/{broadcast_id}/cancel", response_model=dict)
async def cancel_broadcast(
    broadcast_id: UUID,
    workspace_id: Optional[UUID] = Query(None),
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    auth: Optional[HTTPAuthorizationCredentials] = Security(_bearer),
    db: AsyncSession = Depends(get_db),
):
    ws = await _ws_for_jwt(db, broadcast_id, workspace_id, x_api_key, auth)
    principal = await resolve_principal(db, "broadcasts:write", ws, x_api_key, auth)
    b = (await db.execute(select(Broadcast).where(Broadcast.id == broadcast_id, Broadcast.workspace_id == principal.workspace_id))).scalar_one_or_none()
    if not b:
        raise HTTPException(status_code=404, detail="Broadcast not found")
    if b.status not in ("DRAFT", "SCHEDULED", "SENDING"):
        raise HTTPException(status_code=409, detail=f"Cannot cancel broadcast in status '{b.status}'.")
    now = datetime.utcnow()
    b.status = "CANCELLED"
    res = await db.execute(
        update(Email)
        .where(Email.broadcast_id == b.id, Email.status == EmailStatus.QUEUED)
        .values(status=EmailStatus.FAILED, failed_at=now, cancelled_at=now, failure_code="CANCELLED", failure_message="Broadcast cancelled.")
        .execution_options(synchronize_session=False)
    )
    await db.commit()
    return {"id": str(b.id), "status": "CANCELLED", "cancelled_emails": res.rowcount or 0}


@router.delete("/{broadcast_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_broadcast(
    broadcast_id: UUID,
    workspace_id: Optional[UUID] = Query(None),
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    auth: Optional[HTTPAuthorizationCredentials] = Security(_bearer),
    db: AsyncSession = Depends(get_db),
):
    ws = await _ws_for_jwt(db, broadcast_id, workspace_id, x_api_key, auth)
    principal = await resolve_principal(db, "broadcasts:write", ws, x_api_key, auth)
    b = (await db.execute(select(Broadcast).where(Broadcast.id == broadcast_id, Broadcast.workspace_id == principal.workspace_id))).scalar_one_or_none()
    if not b:
        raise HTTPException(status_code=404, detail="Broadcast not found")
    await db.delete(b)
    await db.commit()
