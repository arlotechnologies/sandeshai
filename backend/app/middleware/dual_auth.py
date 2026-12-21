"""Dual-authentication helper: allows endpoints to accept EITHER a workspace API key (X-API-Key / Bearer nx_*)
OR a dashboard JWT user session (Authorization: Bearer <jwt>). Enforces strict tenant isolation in both modes.
"""

from dataclasses import dataclass
from typing import Optional
from uuid import UUID

from fastapi import Header, HTTPException, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.middleware.api_key_auth import verify_api_key
from app.middleware.tenant import get_current_user_from_header, verify_workspace_access

_bearer = HTTPBearer(auto_error=False)


@dataclass
class AuthPrincipal:
    workspace_id: UUID
    mode: str  # "api_key" | "jwt"
    user_id: Optional[UUID] = None
    api_key_id: Optional[UUID] = None


async def resolve_principal(
    db: AsyncSession,
    required_scope: str,
    workspace_id: Optional[UUID],
    x_api_key: Optional[str],
    auth_credentials: Optional[HTTPAuthorizationCredentials],
) -> AuthPrincipal:
    """Resolve caller identity using API key first, then JWT."""
    token = auth_credentials.credentials if auth_credentials else None
    is_api_key = bool(x_api_key) or bool(token and token.startswith("nx_"))

    if is_api_key:
        ctx = await verify_api_key(
            required_scope=required_scope,
            x_api_key=x_api_key,
            auth_credentials=auth_credentials,
            db=db,
        )
        if workspace_id is not None and workspace_id != ctx.workspace_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="API key is not authorized for the requested workspace.",
            )
        return AuthPrincipal(workspace_id=ctx.workspace_id, mode="api_key", api_key_id=ctx.id)

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication. Provide X-API-Key header or Bearer JWT token.",
        )

    user = await get_current_user_from_header(authorization=f"Bearer {token}", db=db)
    if workspace_id is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="workspace_id is required when authenticating with a user token.",
        )
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)
    return AuthPrincipal(workspace_id=workspace_id, mode="jwt", user_id=user.id)
