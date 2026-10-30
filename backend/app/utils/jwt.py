"""JSON Web Token (JWT) Generation and Verification Utilities."""

import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional
import jwt
from app.config import get_settings

logger = logging.getLogger(__name__)


def create_access_token(
    subject: str,
    claims: Optional[Dict[str, Any]] = None,
    expires_delta: Optional[timedelta] = None,
) -> str:
    """Create a cryptographically signed JWT access token.

    Args:
        subject: The unique identifier (e.g. user id or email).
        claims: Additional payload claims (e.g. email, name, role).
        expires_delta: Token expiration duration.
    """
    settings = get_settings()
    now = datetime.now(timezone.utc)

    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=settings.access_token_expire_minutes)

    to_encode: Dict[str, Any] = {
        "sub": str(subject),
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }

    if claims:
        to_encode.update(claims)

    encoded_jwt = jwt.encode(
        to_encode,
        settings.auth_secret,
        algorithm=settings.jwt_algorithm,
    )
    return encoded_jwt


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    """Decode and cryptographically verify a JWT access token.

    Returns payload dict if valid, or None if expired/invalid.
    """
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.auth_secret,
            algorithms=[settings.jwt_algorithm],
            options={"verify_exp": True},
        )
        return payload
    except jwt.ExpiredSignatureError:
        logger.warning("Access token signature has expired.")
        return None
    except jwt.InvalidTokenError as e:
        logger.warning(f"Invalid access token: {e}")
        return None
    except Exception as e:
        logger.error(f"Error decoding access token: {e}")
        return None
