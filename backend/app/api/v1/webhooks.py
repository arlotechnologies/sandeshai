"""Webhooks API Endpoints — Outgoing HMAC-signed webhooks & incoming webhook receivers."""

import secrets
from datetime import datetime
from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.config import get_settings
from app.database import async_session, get_db
from app.middleware.api_key_auth import hash_api_key
from app.middleware.tenant import get_current_user_from_header, verify_workspace_access
from app.models.models import APIKey, AuditLog, Event, User, WebhookDelivery, WebhookEndpoint
from app.schemas.schemas import WebhookCreatePayload, WebhookEndpointResponse, WebhookUpdatePayload
from app.services.event_bus import EventBusService
from app.services.webhook_service import WebhookService
from app.utils.security import encrypt_secret

router = APIRouter(prefix="/webhooks", tags=["Webhooks"])


@router.get("", response_model=List[dict])
async def list_webhooks(
    workspace_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """List outgoing webhook endpoints without revealing raw secrets."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)
    stmt = select(WebhookEndpoint).where(WebhookEndpoint.workspace_id == workspace_id).order_by(WebhookEndpoint.created_at.desc())
    res = await db.execute(stmt)
    endpoints = res.scalars().all()

    out = []
    for ep in endpoints:
        out.append({
            "id": str(ep.id),
            "workspace_id": str(ep.workspace_id),
            "name": ep.name,
            "url": ep.url,
            "status": ep.status,
            "events_subscribed": ep.events_subscribed or ["*"],
            "created_at": ep.created_at.isoformat(),
            "updated_at": ep.updated_at.isoformat(),
        })

    return out


@router.post("", response_model=dict)
async def create_webhook(
    body: WebhookCreatePayload,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Create a new signed webhook subscription endpoint."""
    await verify_workspace_access(workspace_id=body.workspace_id, user=user, db=db)

    # Validate destination URL for SSRF protection (loopback allowed only in dev/debug)
    is_dev = get_settings().debug and get_settings().env_name.lower() == "development"
    is_safe, reason = WebhookService.is_safe_webhook_url(body.url, allow_localhost_dev=is_dev)
    if not is_safe:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"SSRF Protection: {reason}")

    raw_secret = f"whsec_{secrets.token_hex(24)}"
    encrypted_secret = encrypt_secret(raw_secret)

    ep = WebhookEndpoint(
        workspace_id=body.workspace_id,
        name=body.name,
        url=body.url,
        secret_encrypted=encrypted_secret,
        status="ACTIVE",
        events_subscribed=body.events_subscribed or ["*"],
    )
    db.add(ep)
    db.add(AuditLog(
        workspace_id=body.workspace_id,
        user_id=user.id,
        action="WEBHOOK_CREATED",
        details={"name": body.name, "url": body.url},
    ))
    await db.commit()
    await db.refresh(ep)

    return {
        "id": str(ep.id),
        "workspace_id": str(ep.workspace_id),
        "name": ep.name,
        "url": ep.url,
        "status": ep.status,
        "signing_secret": raw_secret, # Displayed ONCE upon creation
        "events_subscribed": ep.events_subscribed,
        "created_at": ep.created_at.isoformat(),
    }


@router.post("/{webhook_id}/test")
async def test_webhook_delivery(
    webhook_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Perform test dispatch payload to webhook endpoint."""
    stmt = select(WebhookEndpoint).where(WebhookEndpoint.id == webhook_id)
    res = await db.execute(stmt)
    ep = res.scalar_one_or_none()
    if not ep:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Webhook endpoint not found")

    await verify_workspace_access(workspace_id=ep.workspace_id, user=user, db=db)

    ok, http_code, body_text = await WebhookService.deliver_webhook(
        target_url=ep.url,
        secret_or_encrypted=ep.secret_encrypted,
        event_id=f"evt_test_{secrets.token_hex(8)}",
        event_type="WEBHOOK_TEST",
        workspace_id=str(ep.workspace_id),
        payload={"message": "This is a test webhook payload from Nexsas Outreach Engine."},
        allow_dev_localhost=(get_settings().debug and get_settings().env_name.lower() == "development"),
    )

    delivery = WebhookDelivery(
        workspace_id=ep.workspace_id,
        webhook_endpoint_id=ep.id,
        status="DELIVERED" if ok else "FAILED",
        http_status=http_code,
        attempt_count=1,
    )
    db.add(delivery)
    await db.commit()

    return {
        "success": ok,
        "http_status": http_code,
        "response_body": body_text[:300],
        "endpoint_url": ep.url,
    }


@router.post("/incoming/{token}")
async def receive_incoming_webhook(
    token: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Authenticated incoming webhook receiver validated by active API key token or n8n webhook secret."""
    import hmac
    settings = get_settings()
    try:
        body_json = await request.json()
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid JSON payload")

    # Resolve workspace from hashed API key token (never trust raw workspace_id unauthenticated)
    token_hash = hash_api_key(token)
    api_key_row = (await db.execute(
        select(APIKey).where(APIKey.key_hash == token_hash, APIKey.status == "ACTIVE")
    )).scalar_one_or_none()

    if api_key_row:
        ws_id = api_key_row.workspace_id
    elif settings.n8n_webhook_secret and settings.n8n_webhook_secret != "change-me" and hmac.compare_digest(token, settings.n8n_webhook_secret):
        workspace_id_str = body_json.get("workspace_id")
        if not workspace_id_str:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing workspace_id in webhook payload")
        try:
            ws_id = UUID(str(workspace_id_str))
        except Exception:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid workspace_id format")
    else:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or inactive webhook token")

    event_type = body_json.get("event_type", "INCOMING_WEBHOOK")
    idempotency_key = body_json.get("idempotency_key") or f"inc_wh_{token_hash[:12]}_{secrets.token_hex(8)}"

    event = await EventBusService.publish_event(
        db=db,
        workspace_id=ws_id,
        event_type=event_type,
        entity_type=body_json.get("entity_type", "EXTERNAL_LEAD"),
        payload=body_json.get("data", body_json),
        idempotency_key=idempotency_key,
    )

    return {
        "success": True,
        "event_id": str(event.id),
        "status": "ACCEPTED",
        "message": "Incoming webhook processed and domain event published",
    }


@router.patch("/{webhook_id}", response_model=dict)
async def update_webhook(
    webhook_id: UUID,
    body: WebhookUpdatePayload,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Update webhook endpoint name, URL (with SSRF check), status, or subscribed events."""
    ep = (await db.execute(select(WebhookEndpoint).where(WebhookEndpoint.id == webhook_id))).scalar_one_or_none()
    if not ep:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Webhook endpoint not found")
    await verify_workspace_access(workspace_id=ep.workspace_id, user=user, db=db)

    if body.url is not None:
        is_dev = get_settings().debug and get_settings().env_name.lower() == "development"
        is_safe, reason = WebhookService.is_safe_webhook_url(body.url, allow_localhost_dev=is_dev)
        if not is_safe:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"SSRF Protection: {reason}")
        ep.url = body.url
    if body.name is not None:
        ep.name = body.name
    if body.status is not None:
        ep.status = body.status.upper()
    if body.events_subscribed is not None:
        ep.events_subscribed = body.events_subscribed
    ep.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(ep)
    return {
        "id": str(ep.id),
        "workspace_id": str(ep.workspace_id),
        "name": ep.name,
        "url": ep.url,
        "status": ep.status,
        "events_subscribed": ep.events_subscribed or ["*"],
        "updated_at": ep.updated_at.isoformat(),
    }


@router.get("/{webhook_id}/deliveries", response_model=List[dict])
async def list_webhook_deliveries(
    webhook_id: UUID,
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """List delivery logs for a webhook endpoint."""
    ep = (await db.execute(select(WebhookEndpoint).where(WebhookEndpoint.id == webhook_id))).scalar_one_or_none()
    if not ep:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Webhook endpoint not found")
    await verify_workspace_access(workspace_id=ep.workspace_id, user=user, db=db)

    rows = (
        await db.execute(
            select(WebhookDelivery)
            .where(WebhookDelivery.webhook_endpoint_id == webhook_id)
            .order_by(WebhookDelivery.created_at.desc())
            .limit(limit)
        )
    ).scalars().all()
    return [
        {
            "id": str(d.id),
            "event_type": d.event_type,
            "status": d.status,
            "http_status": d.http_status,
            "attempt_count": d.attempt_count,
            "last_error": d.last_error,
            "last_attempt_at": d.last_attempt_at.isoformat() if d.last_attempt_at else None,
            "next_retry_at": d.next_retry_at.isoformat() if d.next_retry_at else None,
            "created_at": d.created_at.isoformat() if d.created_at else None,
            "payload": d.payload,
        }
        for d in rows
    ]


@router.post("/deliveries/{delivery_id}/replay", response_model=dict)
async def replay_webhook_delivery(
    delivery_id: UUID,
    background: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Re-queue a webhook delivery for immediate redelivery."""
    d = (await db.execute(select(WebhookDelivery).where(WebhookDelivery.id == delivery_id))).scalar_one_or_none()
    if not d:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Webhook delivery not found")
    await verify_workspace_access(workspace_id=d.workspace_id, user=user, db=db)
    if not d.event_type:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Delivery has no replayable event payload.")
    d.status = "QUEUED"
    d.attempt_count = 0
    d.next_retry_at = datetime.utcnow()
    d.last_error = None
    await db.commit()
    from app.services.email_events import dispatch_webhooks
    background.add_task(dispatch_webhooks, async_session)
    return {"id": str(d.id), "status": "QUEUED", "message": "Webhook delivery queued for replay."}


@router.delete("/{webhook_id}")
async def delete_webhook(
    webhook_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Delete a webhook endpoint subscription."""
    stmt = select(WebhookEndpoint).where(WebhookEndpoint.id == webhook_id)
    res = await db.execute(stmt)
    ep = res.scalar_one_or_none()
    if not ep:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Webhook endpoint not found")

    await verify_workspace_access(workspace_id=ep.workspace_id, user=user, db=db)

    db.add(AuditLog(
        workspace_id=ep.workspace_id,
        user_id=user.id,
        action="WEBHOOK_DELETED",
        details={"name": ep.name},
    ))
    await db.delete(ep)
    await db.commit()

    return {"message": "Webhook endpoint deleted successfully"}
