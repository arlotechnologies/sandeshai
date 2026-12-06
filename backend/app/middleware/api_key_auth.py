"""API Key Authentication & Scoped Authorization Middleware."""

import hashlib
import logging
from datetime import datetime
from typing import List, Optional
from uuid import UUID
from fastapi import Depends, Header, HTTPException, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.models.models import APIKey

logger = logging.getLogger(__name__)
security_bearer = HTTPBearer(auto_error=False)


def hash_api_key(raw_key: str) -> str:
    """Generate SHA-256 hash of raw API key for secure database lookup."""
    return hashlib.sha256(raw_key.strip().encode("utf-8")).hexdigest()


_limiters = {}


def _limiter(limit: int):
    from app.config import get_settings
    from app.utils.rate_limit import make_limiter

    url = get_settings().rate_limit_redis_url
    if (limit, url) not in _limiters:
        _limiters[(limit, url)] = make_limiter(limit, url)
    return _limiters[(limit, url)]


class APIKeyContext:
    """Validated API Key Context object containing tenant workspace and granted scopes."""

    def __init__(self, api_key_obj: APIKey):
        self.id = api_key_obj.id
        self.workspace_id = api_key_obj.workspace_id
        self.name = api_key_obj.name
        self.permissions = api_key_obj.permissions or []


async def verify_api_key(
    required_scope: Optional[str] = None,
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    auth_credentials: Optional[HTTPAuthorizationCredentials] = Security(security_bearer),
    db: AsyncSession = Depends(get_db),
) -> APIKeyContext:
    """Verify workspace API key, check expiration/revocation, update last_used, and validate scope."""
    raw_key = None
    if x_api_key:
        raw_key = x_api_key
    elif auth_credentials and auth_credentials.credentials:
        raw_key = auth_credentials.credentials

    if not raw_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing API Key. Provide X-API-Key header or Bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    key_hash = hash_api_key(raw_key)

    stmt = select(APIKey).where(
        APIKey.key_hash == key_hash,
        APIKey.revoked_at.is_(None),
    )
    res = await db.execute(stmt)
    api_key_obj = res.scalar_one_or_none()

    if not api_key_obj:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or revoked API Key.",
        )

    # Expiration Check
    if api_key_obj.expires_at and api_key_obj.expires_at < datetime.utcnow():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API Key has expired.",
        )

    # Scope Authorization Check
    permissions = api_key_obj.permissions or []
    if required_scope and required_scope not in permissions and "*" not in permissions:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"API Key lacks required scope permission: '{required_scope}'.",
        )

    # Per-key rate limit (after auth so unauthenticated noise can't burn a real key's budget)
    from app.config import get_settings

    allowed, retry_after = _limiter(get_settings().api_rate_per_minute).allow(str(api_key_obj.id))
    if not allowed:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Rate limit exceeded for this API key.",
                            headers={"Retry-After": str(retry_after)})

    # Update last_used_at timestamp
    api_key_obj.last_used_at = datetime.utcnow()
    await db.commit()

    return APIKeyContext(api_key_obj)


def require_scope(scope: str):
    """Dependency helper to enforce specific API key permission scopes."""
    async def _scope_checker(
        x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
        auth_credentials: Optional[HTTPAuthorizationCredentials] = Security(security_bearer),
        db: AsyncSession = Depends(get_db),
    ) -> APIKeyContext:
        return await verify_api_key(required_scope=scope, x_api_key=x_api_key, auth_credentials=auth_credentials, db=db)
    return _scope_checker
