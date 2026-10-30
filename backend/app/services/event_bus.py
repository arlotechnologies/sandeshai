"""Event Bus Service — Asynchronous domain event publishing and idempotency enforcement."""

import logging
from datetime import datetime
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

        # Trigger background processing task asynchronously
        try:
            from app.worker import process_domain_event_task
            process_domain_event_task.delay(str(event.id))
        except Exception as exc:
            logger.warning(f"[EventBus] Could not dispatch Celery task directly (fallback to inline/periodic): {exc}")

        return event
