"""Resend-style Audiences & Contacts API (dual auth: X-API-Key or Dashboard JWT)."""

import re
from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.middleware.dual_auth import resolve_principal
from app.models.models import Audience, AudienceContact

router = APIRouter(prefix="/audiences", tags=["Audiences & Contacts"])
_bearer = HTTPBearer(auto_error=False)
_EMAIL_RE = re.compile(r"^[^@\s<>]+@[^@\s<>]+\.[^@\s<>]{2,}$")


class AudienceCreate(BaseModel):
    workspace_id: Optional[UUID] = None
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None


class ContactCreate(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    first_name: Optional[str] = Field(None, max_length=120)
    last_name: Optional[str] = Field(None, max_length=120)
    unsubscribed: bool = False
    properties: Optional[Dict[str, Any]] = Field(default_factory=dict)


class ContactUpdate(BaseModel):
    first_name: Optional[str] = Field(None, max_length=120)
    last_name: Optional[str] = Field(None, max_length=120)
    unsubscribed: Optional[bool] = None
    properties: Optional[Dict[str, Any]] = None


class ContactBulkCreate(BaseModel):
    contacts: List[ContactCreate] = Field(..., min_length=1, max_length=5000)


def _present_contact(c: AudienceContact) -> Dict[str, Any]:
    return {
        "id": str(c.id),
        "audience_id": str(c.audience_id),
        "email": c.email,
        "first_name": c.first_name,
        "last_name": c.last_name,
        "unsubscribed": bool(c.unsubscribed),
        "properties": c.properties or {},
        "created_at": c.created_at.isoformat() if c.created_at else None,
        "updated_at": c.updated_at.isoformat() if c.updated_at else None,
    }


async def _audience_counts(db: AsyncSession, audience_ids: List[UUID]) -> Dict[UUID, Dict[str, int]]:
    if not audience_ids:
        return {}
    rows = (
        await db.execute(
            select(
                AudienceContact.audience_id,
                func.count(AudienceContact.id),
                func.sum(case((AudienceContact.unsubscribed == True, 1), else_=0)),  # noqa: E712
            )
            .where(AudienceContact.audience_id.in_(audience_ids))
            .group_by(AudienceContact.audience_id)
        )
    ).all()
    return {aid: {"total": int(tot or 0), "unsubscribed": int(unsub or 0)} for aid, tot, unsub in rows}


async def _get_owned_audience(db: AsyncSession, audience_id: UUID, workspace_id: UUID) -> Audience:
    aud = (
        await db.execute(select(Audience).where(Audience.id == audience_id, Audience.workspace_id == workspace_id))
    ).scalar_one_or_none()
    if not aud:
        raise HTTPException(status_code=404, detail="Audience not found")
    return aud


@router.get("", response_model=List[dict])
async def list_audiences(
    workspace_id: Optional[UUID] = Query(None),
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    auth: Optional[HTTPAuthorizationCredentials] = Security(_bearer),
    db: AsyncSession = Depends(get_db),
):
    principal = await resolve_principal(db, "audiences:read", workspace_id, x_api_key, auth)
    rows = (
        await db.execute(select(Audience).where(Audience.workspace_id == principal.workspace_id).order_by(Audience.created_at.desc()))
    ).scalars().all()
    counts = await _audience_counts(db, [a.id for a in rows])
    return [
        {
            "id": str(a.id),
            "workspace_id": str(a.workspace_id),
            "name": a.name,
            "description": a.description,
            "contact_count": counts.get(a.id, {}).get("total", 0),
            "unsubscribed_count": counts.get(a.id, {}).get("unsubscribed", 0),
            "created_at": a.created_at.isoformat() if a.created_at else None,
        }
        for a in rows
    ]


@router.post("", response_model=dict, status_code=status.HTTP_201_CREATED)
async def create_audience(
    body: AudienceCreate,
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    auth: Optional[HTTPAuthorizationCredentials] = Security(_bearer),
    db: AsyncSession = Depends(get_db),
):
    principal = await resolve_principal(db, "audiences:write", body.workspace_id, x_api_key, auth)
    aud = Audience(workspace_id=principal.workspace_id, name=body.name.strip(), description=body.description)
    db.add(aud)
    await db.commit()
    await db.refresh(aud)
    return {
        "id": str(aud.id),
        "workspace_id": str(aud.workspace_id),
        "name": aud.name,
        "description": aud.description,
        "contact_count": 0,
        "unsubscribed_count": 0,
        "created_at": aud.created_at.isoformat() if aud.created_at else None,
    }


@router.get("/{audience_id}", response_model=dict)
async def get_audience(
    audience_id: UUID,
    workspace_id: Optional[UUID] = Query(None),
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    auth: Optional[HTTPAuthorizationCredentials] = Security(_bearer),
    db: AsyncSession = Depends(get_db),
):
    if workspace_id is None and not x_api_key and not (auth and auth.credentials.startswith("nx_")):
        existing = (await db.execute(select(Audience.workspace_id).where(Audience.id == audience_id))).scalar_one_or_none()
        if not existing:
            raise HTTPException(status_code=404, detail="Audience not found")
        workspace_id = existing
    principal = await resolve_principal(db, "audiences:read", workspace_id, x_api_key, auth)
    aud = await _get_owned_audience(db, audience_id, principal.workspace_id)
    counts = await _audience_counts(db, [aud.id])
    return {
        "id": str(aud.id),
        "workspace_id": str(aud.workspace_id),
        "name": aud.name,
        "description": aud.description,
        "contact_count": counts.get(aud.id, {}).get("total", 0),
        "unsubscribed_count": counts.get(aud.id, {}).get("unsubscribed", 0),
        "created_at": aud.created_at.isoformat() if aud.created_at else None,
    }


@router.delete("/{audience_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_audience(
    audience_id: UUID,
    workspace_id: Optional[UUID] = Query(None),
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    auth: Optional[HTTPAuthorizationCredentials] = Security(_bearer),
    db: AsyncSession = Depends(get_db),
):
    if workspace_id is None and not x_api_key and not (auth and auth.credentials.startswith("nx_")):
        existing = (await db.execute(select(Audience.workspace_id).where(Audience.id == audience_id))).scalar_one_or_none()
        if not existing:
            raise HTTPException(status_code=404, detail="Audience not found")
        workspace_id = existing
    principal = await resolve_principal(db, "audiences:write", workspace_id, x_api_key, auth)
    aud = await _get_owned_audience(db, audience_id, principal.workspace_id)
    await db.delete(aud)
    await db.commit()


@router.get("/{audience_id}/contacts", response_model=List[dict])
async def list_contacts(
    audience_id: UUID,
    workspace_id: Optional[UUID] = Query(None),
    q: Optional[str] = None,
    unsubscribed: Optional[bool] = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    auth: Optional[HTTPAuthorizationCredentials] = Security(_bearer),
    db: AsyncSession = Depends(get_db),
):
    if workspace_id is None and not x_api_key and not (auth and auth.credentials.startswith("nx_")):
        existing = (await db.execute(select(Audience.workspace_id).where(Audience.id == audience_id))).scalar_one_or_none()
        if not existing:
            raise HTTPException(status_code=404, detail="Audience not found")
        workspace_id = existing
    principal = await resolve_principal(db, "audiences:read", workspace_id, x_api_key, auth)
    await _get_owned_audience(db, audience_id, principal.workspace_id)
    stmt = select(AudienceContact).where(
        AudienceContact.audience_id == audience_id,
        AudienceContact.workspace_id == principal.workspace_id,
    )
    if unsubscribed is not None:
        stmt = stmt.where(AudienceContact.unsubscribed == unsubscribed)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(AudienceContact.email.ilike(like) | AudienceContact.first_name.ilike(like) | AudienceContact.last_name.ilike(like))
    rows = (await db.execute(stmt.order_by(AudienceContact.created_at.desc()).limit(limit).offset(offset))).scalars().all()
    return [_present_contact(c) for c in rows]


@router.post("/{audience_id}/contacts", response_model=dict, status_code=status.HTTP_201_CREATED)
async def upsert_contact(
    audience_id: UUID,
    body: ContactCreate,
    workspace_id: Optional[UUID] = Query(None),
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    auth: Optional[HTTPAuthorizationCredentials] = Security(_bearer),
    db: AsyncSession = Depends(get_db),
):
    norm_email = body.email.strip().lower()
    if not _EMAIL_RE.match(norm_email):
        raise HTTPException(status_code=422, detail="Invalid email address.")
    if workspace_id is None and not x_api_key and not (auth and auth.credentials.startswith("nx_")):
        existing_ws = (await db.execute(select(Audience.workspace_id).where(Audience.id == audience_id))).scalar_one_or_none()
        if not existing_ws:
            raise HTTPException(status_code=404, detail="Audience not found")
        workspace_id = existing_ws
    principal = await resolve_principal(db, "audiences:write", workspace_id, x_api_key, auth)
    await _get_owned_audience(db, audience_id, principal.workspace_id)

    c = (
        await db.execute(
            select(AudienceContact).where(AudienceContact.audience_id == audience_id, AudienceContact.email == norm_email)
        )
    ).scalar_one_or_none()
    if c:
        c.first_name = body.first_name if body.first_name is not None else c.first_name
        c.last_name = body.last_name if body.last_name is not None else c.last_name
        c.unsubscribed = body.unsubscribed
        if body.properties:
            c.properties = {**(c.properties or {}), **body.properties}
        c.updated_at = datetime.utcnow()
    else:
        c = AudienceContact(
            workspace_id=principal.workspace_id,
            audience_id=audience_id,
            email=norm_email,
            first_name=body.first_name,
            last_name=body.last_name,
            unsubscribed=body.unsubscribed,
            properties=body.properties or {},
        )
        db.add(c)
    await db.commit()
    await db.refresh(c)
    return _present_contact(c)


@router.post("/{audience_id}/contacts/bulk", response_model=dict)
async def bulk_upsert_contacts(
    audience_id: UUID,
    body: ContactBulkCreate,
    workspace_id: Optional[UUID] = Query(None),
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    auth: Optional[HTTPAuthorizationCredentials] = Security(_bearer),
    db: AsyncSession = Depends(get_db),
):
    if workspace_id is None and not x_api_key and not (auth and auth.credentials.startswith("nx_")):
        existing_ws = (await db.execute(select(Audience.workspace_id).where(Audience.id == audience_id))).scalar_one_or_none()
        if not existing_ws:
            raise HTTPException(status_code=404, detail="Audience not found")
        workspace_id = existing_ws
    principal = await resolve_principal(db, "audiences:write", workspace_id, x_api_key, auth)
    await _get_owned_audience(db, audience_id, principal.workspace_id)

    valid_map: Dict[str, ContactCreate] = {}
    invalid = 0
    for item in body.contacts:
        norm = item.email.strip().lower()
        if _EMAIL_RE.match(norm):
            valid_map[norm] = item
        else:
            invalid += 1

    existing = {
        c.email: c
        for c in (
            await db.execute(
                select(AudienceContact).where(
                    AudienceContact.audience_id == audience_id,
                    AudienceContact.email.in_(list(valid_map.keys())),
                )
            )
        ).scalars().all()
    } if valid_map else {}

    created, updated = 0, 0
    for email, item in valid_map.items():
        if email in existing:
            c = existing[email]
            if item.first_name is not None:
                c.first_name = item.first_name
            if item.last_name is not None:
                c.last_name = item.last_name
            c.unsubscribed = item.unsubscribed
            if item.properties:
                c.properties = {**(c.properties or {}), **item.properties}
            updated += 1
        else:
            db.add(
                AudienceContact(
                    workspace_id=principal.workspace_id,
                    audience_id=audience_id,
                    email=email,
                    first_name=item.first_name,
                    last_name=item.last_name,
                    unsubscribed=item.unsubscribed,
                    properties=item.properties or {},
                )
            )
            created += 1
    await db.commit()
    return {"created": created, "updated": updated, "invalid": invalid}


@router.patch("/{audience_id}/contacts/{contact_id}", response_model=dict)
async def update_contact(
    audience_id: UUID,
    contact_id: UUID,
    body: ContactUpdate,
    workspace_id: Optional[UUID] = Query(None),
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    auth: Optional[HTTPAuthorizationCredentials] = Security(_bearer),
    db: AsyncSession = Depends(get_db),
):
    if workspace_id is None and not x_api_key and not (auth and auth.credentials.startswith("nx_")):
        existing_ws = (await db.execute(select(Audience.workspace_id).where(Audience.id == audience_id))).scalar_one_or_none()
        if not existing_ws:
            raise HTTPException(status_code=404, detail="Audience not found")
        workspace_id = existing_ws
    principal = await resolve_principal(db, "audiences:write", workspace_id, x_api_key, auth)
    c = (
        await db.execute(
            select(AudienceContact).where(
                AudienceContact.id == contact_id,
                AudienceContact.audience_id == audience_id,
                AudienceContact.workspace_id == principal.workspace_id,
            )
        )
    ).scalar_one_or_none()
    if not c:
        raise HTTPException(status_code=404, detail="Contact not found")
    if body.first_name is not None:
        c.first_name = body.first_name
    if body.last_name is not None:
        c.last_name = body.last_name
    if body.unsubscribed is not None:
        c.unsubscribed = body.unsubscribed
    if body.properties is not None:
        c.properties = body.properties
    c.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(c)
    return _present_contact(c)


@router.delete("/{audience_id}/contacts/{contact_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_contact(
    audience_id: UUID,
    contact_id: UUID,
    workspace_id: Optional[UUID] = Query(None),
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    auth: Optional[HTTPAuthorizationCredentials] = Security(_bearer),
    db: AsyncSession = Depends(get_db),
):
    if workspace_id is None and not x_api_key and not (auth and auth.credentials.startswith("nx_")):
        existing_ws = (await db.execute(select(Audience.workspace_id).where(Audience.id == audience_id))).scalar_one_or_none()
        if not existing_ws:
            raise HTTPException(status_code=404, detail="Audience not found")
        workspace_id = existing_ws
    principal = await resolve_principal(db, "audiences:write", workspace_id, x_api_key, auth)
    c = (
        await db.execute(
            select(AudienceContact).where(
                AudienceContact.id == contact_id,
                AudienceContact.audience_id == audience_id,
                AudienceContact.workspace_id == principal.workspace_id,
            )
        )
    ).scalar_one_or_none()
    if not c:
        raise HTTPException(status_code=404, detail="Contact not found")
    await db.delete(c)
    await db.commit()
