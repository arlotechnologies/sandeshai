"""API Keys Management API Endpoints — Secure Key Hashing, Scoped Permissions & Single-Display Generation."""

import secrets
from datetime import datetime, timedelta
from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.middleware.api_key_auth import hash_api_key
from app.middleware.tenant import get_current_user_from_header, verify_workspace_access
from app.models.models import APIKey, AuditLog, User
from app.schemas.schemas import APIKeyCreatePayload, APIKeyCreateResponse, APIKeyResponse

router = APIRouter(prefix="/api-keys", tags=["API Keys"])


@router.get("", response_model=List[dict])
async def list_api_keys(
    workspace_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """List API keys for workspace. Raw key and secret hashes are never exposed."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)
    stmt = select(APIKey).where(
        APIKey.workspace_id == workspace_id,
        APIKey.revoked_at.is_(None),
    ).order_by(APIKey.created_at.desc())
    res = await db.execute(stmt)
    keys = res.scalars().all()

    out = []
    for k in keys:
        out.append({
            "id": str(k.id),
            "workspace_id": str(k.workspace_id),
            "name": k.name,
            "key_prefix": k.key_prefix,
            "permissions": k.permissions or [],
            "last_used_at": k.last_used_at.isoformat() if k.last_used_at else None,
            "expires_at": k.expires_at.isoformat() if k.expires_at else None,
            "created_at": k.created_at.isoformat(),
        })

    return out


@router.post("", response_model=dict)
async def create_api_key(
    body: APIKeyCreatePayload,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Generate a new workspace API key. Returns full raw_key ONCE for secure client storage."""
    await verify_workspace_access(workspace_id=body.workspace_id, user=user, db=db)

    random_suffix = secrets.token_hex(20) # 40 chars
    prefix = f"nx_live_{random_suffix[:6]}"
    raw_key = f"{prefix}_{random_suffix}"
    key_hash = hash_api_key(raw_key)

    expires_at = None
    if body.expires_in_days:
        expires_at = datetime.utcnow() + timedelta(days=body.expires_in_days)

    api_key_obj = APIKey(
        workspace_id=body.workspace_id,
        name=body.name,
        key_hash=key_hash,
        key_prefix=prefix,
        permissions=body.permissions,
        created_by=user.id,
        expires_at=expires_at,
    )
    db.add(api_key_obj)
    db.add(AuditLog(
        workspace_id=body.workspace_id,
        user_id=user.id,
        action="API_KEY_CREATED",
        details={"name": body.name, "permissions": body.permissions, "key_prefix": prefix},
    ))
    await db.commit()
    await db.refresh(api_key_obj)

    return {
        "id": str(api_key_obj.id),
        "workspace_id": str(api_key_obj.workspace_id),
        "name": api_key_obj.name,
        "raw_key": raw_key, # DISPLAYED ONCE ONLY
        "key_prefix": prefix,
        "permissions": api_key_obj.permissions,
        "created_at": api_key_obj.created_at.isoformat(),
        "expires_at": expires_at.isoformat() if expires_at else None,
        "warning": "Save this key now. You will not be able to view it again.",
    }


@router.delete("/{api_key_id}")
async def revoke_api_key(
    api_key_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Revoke an API key."""
    stmt = select(APIKey).where(APIKey.id == api_key_id)
    res = await db.execute(stmt)
    key_obj = res.scalar_one_or_none()
    if not key_obj:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="API key not found")

    await verify_workspace_access(workspace_id=key_obj.workspace_id, user=user, db=db)

    key_obj.revoked_at = datetime.utcnow()
    db.add(AuditLog(
        workspace_id=key_obj.workspace_id,
        user_id=user.id,
        action="API_KEY_REVOKED",
        details={"name": key_obj.name, "key_prefix": key_obj.key_prefix},
    ))
    await db.commit()

    return {"message": "API key revoked successfully"}
