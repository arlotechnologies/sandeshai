"""Sender domains: add a domain, get the DNS records to publish, verify them. Verified domains can send mail
(DKIM-signed with the domain's own key) through the transactional API and campaigns."""

from datetime import datetime
from typing import Any, Dict, List
from uuid import UUID

import asyncio
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.middleware.tenant import get_current_user_from_header, verify_workspace_access
from app.models.models import SendingDomain, User
from app.services import domain_service, readiness, warmup

router = APIRouter(prefix="/domains", tags=["Sender Domains"])


class DomainCreate(BaseModel):
    workspace_id: UUID
    name: str = Field(..., min_length=3, max_length=253)


def _present(d: SendingDomain) -> Dict[str, Any]:
    return {
        "id": str(d.id), "workspace_id": str(d.workspace_id), "name": d.name, "status": d.status,
        "spf_verified": d.spf_verified, "dkim_verified": d.dkim_verified, "dmarc_verified": d.dmarc_verified,
        "daily_limit": d.daily_limit, "transport": d.transport,
        "warmup_started_at": d.warmup_started_at.isoformat() if d.warmup_started_at else None,
        "warmup_day": warmup.warmup_day(d.warmup_started_at) or None,
        "effective_daily_cap": (lambda c: None if c >= warmup.UNLIMITED else c)(warmup.effective_daily_cap(d.daily_limit, d.warmup_started_at)),
        "last_checked_at": d.last_checked_at.isoformat() if d.last_checked_at else None,
        "verified_at": d.verified_at.isoformat() if d.verified_at else None,
        "created_at": d.created_at.isoformat() if d.created_at else None,
        "records": domain_service.dns_records(d),
    }


async def _owned_domain(db: AsyncSession, domain_id: UUID, user: User) -> SendingDomain:
    domain = (await db.execute(select(SendingDomain).where(SendingDomain.id == domain_id))).scalar_one_or_none()
    if not domain:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Domain not found")
    await verify_workspace_access(workspace_id=domain.workspace_id, user=user, db=db)
    return domain


class DomainUpdate(BaseModel):
    transport: Optional[str] = Field(None, pattern="^(relay|direct)$")
    daily_limit: Optional[int] = Field(None, ge=0)
    warmup: Optional[bool] = None  # true starts the warm-up schedule now, false removes it


@router.get("/readiness/direct", response_model=dict)
async def direct_readiness(user: User = Depends(get_current_user_from_header)):
    """Can this server run its own sending engine? (port 25, HELO/rDNS, blocklists, bounce domain)"""
    return await asyncio.to_thread(readiness.run_readiness)


@router.post("", response_model=dict, status_code=status.HTTP_201_CREATED)
async def add_domain(payload: DomainCreate, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user_from_header)):
    await verify_workspace_access(workspace_id=payload.workspace_id, user=user, db=db)
    try:
        domain = await domain_service.create_domain(db, payload.workspace_id, payload.name)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
    return _present(domain)


@router.get("", response_model=List[dict])
async def list_domains(workspace_id: UUID = Query(...), db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user_from_header)):
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)
    rows = (await db.execute(select(SendingDomain).where(SendingDomain.workspace_id == workspace_id).order_by(SendingDomain.created_at.desc()))).scalars().all()
    return [_present(d) for d in rows]


@router.get("/{domain_id}", response_model=dict)
async def get_domain(domain_id: UUID, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user_from_header)):
    return _present(await _owned_domain(db, domain_id, user))


@router.patch("/{domain_id}", response_model=dict)
async def update_domain(domain_id: UUID, payload: DomainUpdate, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user_from_header)):
    domain = await _owned_domain(db, domain_id, user)
    if payload.transport is not None:
        domain.transport = payload.transport
    if payload.daily_limit is not None:
        domain.daily_limit = payload.daily_limit or None
    if payload.warmup is not None:
        domain.warmup_started_at = (domain.warmup_started_at or datetime.utcnow()) if payload.warmup else None
    await db.commit()
    await db.refresh(domain)
    return _present(domain)


@router.post("/{domain_id}/verify", response_model=dict)
async def verify(domain_id: UUID, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user_from_header)):
    """Re-check the DNS records now. DNS changes can take minutes to hours to propagate, so this is safe to repeat."""
    domain = await _owned_domain(db, domain_id, user)
    await domain_service.verify_domain(db, domain)
    return _present(domain)


@router.post("/{domain_id}/rotate-dkim", response_model=dict)
async def rotate_dkim(domain_id: UUID, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user_from_header)):
    """Rotate the 2048-bit RSA DKIM keypair. Customer must update the TXT record and re-verify."""
    from app.utils.security import encrypt_secret

    domain = await _owned_domain(db, domain_id, user)
    keys = await asyncio.to_thread(domain_service.generate_dkim_keypair)
    domain.dkim_public_key = keys["public_b64"]
    domain.dkim_private_key_encrypted = encrypt_secret(keys["private_pem"])
    domain.dkim_verified = False
    domain.status = "PENDING"
    domain.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(domain)
    return _present(domain)


@router.delete("/{domain_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_domain(domain_id: UUID, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user_from_header)):
    domain = await _owned_domain(db, domain_id, user)
    await db.delete(domain)
    await db.commit()
