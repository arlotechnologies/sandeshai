"""Cryptographic HMAC-SHA256 Token generator & verifier for recipient unsubscribes."""

import base64
import hashlib
import hmac
import json
import logging
from typing import Optional, Tuple
from app.config import get_settings

logger = logging.getLogger(__name__)


def generate_unsubscribe_token(workspace_id: str, lead_id: str, email: str) -> str:
    """Generate a secure, tamper-proof URL token for recipient opt-outs."""
    settings = get_settings()
    payload = {
        "ws": str(workspace_id),
        "lid": str(lead_id),
        "em": email.strip().lower(),
    }
    payload_bytes = json.dumps(payload, sort_keys=True).encode("utf-8")
    b64_payload = base64.urlsafe_b64encode(payload_bytes).decode("utf-8").rstrip("=")

    signature = hmac.new(
        settings.auth_secret.encode("utf-8"),
        b64_payload.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()[:16]

    return f"{b64_payload}.{signature}"


def verify_unsubscribe_token(token: str) -> Optional[Tuple[str, str, str]]:
    """
    Verify tamper-proof unsubscribe token.
    Returns: (workspace_id, lead_id, email) or None if invalid/tampered.
    """
    if not token or "." not in token:
        return None

    settings = get_settings()
    try:
        b64_payload, signature = token.rsplit(".", 1)
        expected_sig = hmac.new(
            settings.auth_secret.encode("utf-8"),
            b64_payload.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()[:16]

        if not hmac.compare_digest(signature, expected_sig):
            logger.warning("Unsubscribe token signature mismatch")
            return None

        # Add padding back if necessary
        padded_b64 = b64_payload + "=" * (-len(b64_payload) % 4)
        payload_bytes = base64.urlsafe_b64decode(padded_b64)
        payload = json.loads(payload_bytes.decode("utf-8"))

        return payload.get("ws"), payload.get("lid"), payload.get("em")
    except Exception as e:
        logger.error(f"Failed to verify unsubscribe token: {e}")
        return None
