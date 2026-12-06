"""Human-confirmed Copilot actions.

The model can only *propose* changes. A proposal is wrapped in an HMAC-signed, expiring,
single-use token bound to (workspace, user). The UI sends the token back on Confirm, and only
then is the action executed — through the same validated step actions the automation engine uses.
"""

import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Any, Dict
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.models import AuditLog, Event
from app.services.automation_engine import AutomationEngineService

TOKEN_TTL_SECONDS = 15 * 60
ALLOWED_ACTIONS = {"CREATE_TASK", "CHANGE_LEAD_STATUS", "ADD_TAG"}

_used_nonces: Dict[str, float] = {}  # process-local replay guard; tokens also expire after 15 minutes


class ActionTokenError(ValueError):
    pass


def _sign(body: bytes) -> str:
    return hmac.new(get_settings().auth_secret.encode(), body, hashlib.sha256).hexdigest()


def create_action_token(workspace_id: UUID, user_id: UUID, action_type: str, args: Dict[str, Any]) -> str:
    if action_type not in ALLOWED_ACTIONS:
        raise ActionTokenError(f"Unsupported action '{action_type}'")
    payload = {"w": str(workspace_id), "u": str(user_id), "t": action_type, "a": args,
               "e": int(time.time()) + TOKEN_TTL_SECONDS, "n": secrets.token_hex(8)}
    body = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode())
    return f"{body.decode()}.{_sign(body)}"


def verify_action_token(token: str, workspace_id: UUID, user_id: UUID) -> Dict[str, Any]:
    """Return the payload if the token is authentic, unexpired, unused and bound to this user/workspace."""
    try:
        body_s, sig = token.rsplit(".", 1)
        body = body_s.encode()
        if not hmac.compare_digest(sig, _sign(body)):
            raise ActionTokenError("Invalid action token")
        payload = json.loads(base64.urlsafe_b64decode(body))
    except ActionTokenError:
        raise
    except Exception as exc:
        raise ActionTokenError("Malformed action token") from exc

    now = time.time()
    for n in [n for n, exp in _used_nonces.items() if exp < now]:
        del _used_nonces[n]
    if payload.get("e", 0) < now:
        raise ActionTokenError("This proposal expired. Ask the Copilot again.")
    if payload.get("w") != str(workspace_id) or payload.get("u") != str(user_id):
        raise ActionTokenError("This proposal belongs to a different user or workspace")
    if payload.get("n") in _used_nonces:
        raise ActionTokenError("This proposal was already confirmed")
    if payload.get("t") not in ALLOWED_ACTIONS:
        raise ActionTokenError("Unsupported action")
    return payload


async def execute_confirmed_action(db: AsyncSession, workspace_id: UUID, user_id: UUID, token: str) -> Dict[str, Any]:
    payload = verify_action_token(token, workspace_id, user_id)
    action_type, args = payload["t"], dict(payload["a"])

    # Transient (never persisted) event: carries the lead context into the shared step executor.
    lead_id = args.get("lead_id")
    event = Event(workspace_id=workspace_id, type="COPILOT_ACTION", entity_type="LEAD" if lead_id else None,
                  entity_id=UUID(lead_id) if lead_id else None, payload={"lead_id": lead_id} if lead_id else {})
    result = await AutomationEngineService._execute_step_action(db, workspace_id, action_type, args, event)
    if result.get("skipped"):
        raise ActionTokenError(result.get("reason") or "Action could not be applied")

    _used_nonces[payload["n"]] = float(payload["e"])
    db.add(AuditLog(workspace_id=workspace_id, user_id=user_id, action="COPILOT_ACTION",
                    details={"type": action_type, "args": args, "result": result}))
    await db.commit()
    return result
