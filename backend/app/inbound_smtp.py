"""Inbound SMTP receiver for bounce notices (the return-path side of our own sending engine).

Mail sent through the direct engine uses a per-message VERP envelope sender `b+<email id>@<return-path domain>`.
When a remote server bounces it later, the notice arrives here addressed to that VERP address, so we know exactly
which message failed. Point the return-path domain's MX at this server (port 25, or forward it to inbound_smtp_port).
"""

import asyncio
import logging
import re
from email import message_from_bytes
from email.policy import default as default_policy
from typing import Any, Optional
from uuid import UUID

from sqlalchemy import select

from app.models.models import Email
from app.services.bounce_parser import parse_bounce
from app.services.email_events import apply_bounce

logger = logging.getLogger(__name__)
_VERP = re.compile(r"^b\+([0-9a-f]{32})@", re.IGNORECASE)


def decode_verp(address: str) -> Optional[UUID]:
    m = _VERP.match((address or "").strip().strip("<>"))
    if not m:
        return None
    try:
        return UUID(m.group(1))
    except ValueError:
        return None


def _body_text(raw: bytes) -> str:
    msg = message_from_bytes(raw, policy=default_policy)
    parts = []
    for part in msg.walk():
        if part.get_content_maintype() == "multipart":
            continue
        try:
            if part.get_content_type() in ("text/plain", "message/delivery-status", "text/rfc822-headers") or part.get_content_maintype() == "message":
                payload = part.get_payload(decode=False)
                parts.append(part.get_content() if isinstance(payload, str) else str(payload))
        except Exception:
            continue
    return "\n".join(parts) or raw.decode("utf-8", "replace")


async def handle_bounce_message(session_factory, rcpt: str, raw: bytes) -> bool:
    """Apply one inbound bounce. Returns True when it matched one of our emails."""
    email_id = decode_verp(rcpt)
    if email_id is None:
        return False
    async with session_factory() as db:
        email = (await db.execute(select(Email).where(Email.id == email_id))).scalar_one_or_none()
        if email is None:
            return False
        parsed = parse_bounce("mailer-daemon@" + (rcpt.split("@")[-1] or "x"), "Undelivered Mail", _body_text(raw)) or {}
        # The VERP address already identifies the message, so a notice without a parsable recipient is still a bounce;
        # only suppress the address when the notice is clearly permanent.
        hard = bool(parsed.get("hard"))
        diagnostic = str(parsed.get("diagnostic") or "Bounce notice received")
        await apply_bounce(db, email.to_email, hard, diagnostic, workspace_id=email.workspace_id, source="VERP")
        return True


class BounceHandler:
    def __init__(self, session_factory):
        self.session_factory = session_factory

    async def handle_DATA(self, server: Any, session: Any, envelope: Any) -> str:
        try:
            handled = [await handle_bounce_message(self.session_factory, r, envelope.content) for r in envelope.rcpt_tos]
            return "250 OK" if any(handled) else "550 5.1.1 Unknown recipient"
        except Exception:
            logger.exception("[InboundSMTP] failed to process bounce")
            return "451 4.3.0 Temporary processing error"


def start_inbound_smtp(session_factory, host: str, port: int):
    """Start the aiosmtpd controller (runs in its own thread, posts work to the running loop)."""
    from aiosmtpd.controller import Controller

    loop = asyncio.get_running_loop()

    class _Bridge(BounceHandler):
        async def handle_DATA(self, server, session, envelope):
            fut = asyncio.run_coroutine_threadsafe(super().handle_DATA(server, session, envelope), loop)
            return await asyncio.wrap_future(fut)

    controller = Controller(_Bridge(session_factory), hostname=host, port=port)
    controller.start()
    logger.info(f"[InboundSMTP] listening on {host}:{port}")
    return controller
