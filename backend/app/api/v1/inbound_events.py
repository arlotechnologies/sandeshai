"""Inbound delivery events from the mail provider (Resend webhooks, Svix-signed): delivered, bounced, complained."""

import base64
import hashlib
import hmac
import json
import logging
import time
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import get_db
from app.services import email_events

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/inbound", tags=["Inbound Events"])

TOLERANCE_SECONDS = 300


def verify_svix(secret: str, msg_id: str, timestamp: str, signature_header: str, body: bytes, now: Optional[float] = None) -> bool:
    try:
        key = base64.b64decode(secret.split("_", 1)[1]) if secret.startswith("whsec_") else secret.encode()
        if abs((now or time.time()) - int(timestamp)) > TOLERANCE_SECONDS:
            return False  # replay protection
        expected = base64.b64encode(hmac.new(key, f"{msg_id}.{timestamp}.".encode() + body, hashlib.sha256).digest()).decode()
        return any(hmac.compare_digest(expected, part.split(",", 1)[1]) for part in signature_header.split() if part.startswith("v1,"))
    except Exception:
        return False


@router.post("/resend")
async def resend_webhook(
    request: Request,
    svix_id: str = Header("", alias="svix-id"),
    svix_timestamp: str = Header("", alias="svix-timestamp"),
    svix_signature: str = Header("", alias="svix-signature"),
    db: AsyncSession = Depends(get_db),
):
    secret = get_settings().resend_webhook_secret
    if not secret:
        raise HTTPException(status_code=503, detail="Inbound provider webhooks are not configured (RESEND_WEBHOOK_SECRET).")
    body = await request.body()
    if not verify_svix(secret, svix_id, svix_timestamp, svix_signature, body):
        raise HTTPException(status_code=401, detail="Invalid signature")
    try:
        event = json.loads(body)
        etype, data = event.get("type", ""), event.get("data") or {}
        recipients = data.get("to") or []
        recipient = recipients[0] if isinstance(recipients, list) and recipients else (recipients if isinstance(recipients, str) else "")
    except Exception:
        raise HTTPException(status_code=400, detail="Malformed payload")
    if not recipient:
        return {"ok": True, "ignored": "no recipient"}

    handled = None
    if etype == "email.bounced":
        bounce = data.get("bounce") or {}
        hard = str(bounce.get("type", "Permanent")).lower() in ("permanent", "hard")
        handled = await email_events.apply_bounce(db, recipient, hard, bounce.get("message", ""), source="PROVIDER")
    elif etype == "email.complained":
        handled = await email_events.apply_complaint(db, recipient, source="PROVIDER")
    elif etype == "email.delivered":
        handled = await email_events.apply_delivered(db, recipient)
    else:
        return {"ok": True, "ignored": etype}
    return {"ok": True, "matched": handled is not None}
