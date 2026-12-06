"""Event Bus Service — Asynchronous domain event publishing and idempotency enforcement."""

import logging
import socket
import time
from datetime import datetime
from urllib.parse import urlparse
from typing import Any, Dict, Optional
from uuid import UUID
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.models import Event

logger = logging.getLogger(__name__)

# Sensitive keys to sanitize from domain event payloads
SENSITIVE_KEYS = {"password", "secret", "token", "api_key", "encrypted_password", "key_hash"}


def _sanitize_payload(payload: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Remove raw secrets and credentials from event payload prior to persistence."""
    if not payload:
        return {}
    clean = {}
    for k, v in payload.items():
        if any(sk in k.lower() for sk in SENSITIVE_KEYS):
            clean[k] = "[REDACTED]"
        elif isinstance(v, dict):
            clean[k] = _sanitize_payload(v)
        else:
            clean[k] = v
    return clean


_broker_probe: Dict[str, Any] = {"ok": False, "checked_at": 0.0}


def _broker_reachable(ttl_seconds: float = 20.0) -> bool:
    """Cheap TCP probe of the Celery broker so a missing Valkey never stalls a request.

    Celery's own publish retries can block for a minute or more when the broker is down;
    probing first lets us fall back to inline processing immediately.
    """
    now = time.monotonic()
    if now - _broker_probe["checked_at"] < ttl_seconds:
        return bool(_broker_probe["ok"])
    try:
        from app.config import get_settings

        parsed = urlparse(get_settings().valkey_url)
        with socket.create_connection((parsed.hostname or "localhost", parsed.port or 6379), timeout=0.4):
            ok = True
    except Exception:
        ok = False
    _broker_probe.update(ok=ok, checked_at=now)
    return ok


class EventBusService:
    """Central Application Event Bus Service for multi-tenant domain events."""

    @staticmethod
    async def publish_event(
        db: AsyncSession,
        workspace_id: UUID,
        event_type: str,
        entity_type: Optional[str] = None,
        entity_id: Optional[UUID] = None,
        payload: Optional[Dict[str, Any]] = None,
        idempotency_key: Optional[str] = None,
    ) -> Event:
        """Publish a domain event, enforce idempotency, and dispatch background workers."""
        if idempotency_key:
            stmt = select(Event).where(Event.idempotency_key == idempotency_key)
            res = await db.execute(stmt)
            existing = res.scalar_one_or_none()
            if existing:
                logger.info(f"[EventBus] Event with idempotency key '{idempotency_key}' already exists. Skipping duplicate.")
                return existing

        sanitized_payload = _sanitize_payload(payload)

        event = Event(
            workspace_id=workspace_id,
            type=event_type,
            entity_type=entity_type,
            entity_id=entity_id,
            payload=sanitized_payload,
            idempotency_key=idempotency_key,
            occurred_at=datetime.utcnow(),
        )
        db.add(event)
        await db.commit()
        await db.refresh(event)

        logger.info(f"[EventBus] Event published: {event_type} (ID: {event.id}, Workspace: {workspace_id})")

        # Hand off to the Celery worker when the broker is up; otherwise (or on any
        # dispatch error) process inline so automations still run in dev / degraded mode.
        dispatched = False
        if _broker_reachable():
            try:
                from app.worker import process_domain_event_task

                process_domain_event_task.apply_async(args=[str(event.id)], retry=False, ignore_result=True)
                dispatched = True
            except Exception as exc:
                logger.warning(f"[EventBus] Celery dispatch failed ({exc}); running event {event.id} inline.")
        if not dispatched:
            try:
                from app.services.automation_engine import AutomationEngineService

                await AutomationEngineService.process_event(db, event.id)
            except Exception as inline_exc:
                logger.error(f"[EventBus] Inline processing failed for event {event.id}: {inline_exc}")

        return event

    @staticmethod
    async def publish_safely(
        db: AsyncSession,
        workspace_id: UUID,
        event_type: str,
        entity_type: Optional[str] = None,
        entity_id: Optional[UUID] = None,
        payload: Optional[Dict[str, Any]] = None,
        idempotency_key: Optional[str] = None,
    ) -> Optional[Event]:
        """Publish a trigger event without ever raising.

        Business flows (saving a lead, syncing mail, sending email) must not fail
        because automation dispatch had a problem.
        """
        try:
            return await EventBusService.publish_event(
                db=db,
                workspace_id=workspace_id,
                event_type=event_type,
                entity_type=entity_type,
                entity_id=entity_id,
                payload=payload,
                idempotency_key=idempotency_key,
            )
        except Exception as exc:
            logger.error(f"[EventBus] Could not publish {event_type} for workspace {workspace_id}: {exc}")
            try:
                await db.rollback()
            except Exception:
                pass
            return None
