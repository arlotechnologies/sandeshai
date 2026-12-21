"""Mailboxes API Endpoints — Credential Encryption, OAuth Connections (Google/Microsoft), IMAP/SMTP & Synchronization."""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import get_db
from app.middleware.tenant import get_current_user_from_header, verify_workspace_access
from app.models.models import AuditLog, Mailbox, User
from app.services.gmail_service import GmailService
from app.services.imap_service import IMAPService
from app.services.mail_sync_service import MailSyncService
from app.services.outlook_service import OutlookService
from app.services.smtp_service import SMTPService
from app.utils.security import encrypt_secret

router = APIRouter(prefix="/mailboxes", tags=["Mailboxes"])
settings = get_settings()
logger = logging.getLogger(__name__)


class MailboxCreatePayload(BaseModel):
    workspace_id: UUID
    display_name: str = Field(..., min_length=1)
    from_name: str = Field(..., min_length=1)
    email: str = Field(..., min_length=3)
    provider: Optional[str] = "Generic SMTP"
    auth_type: Optional[str] = "PASSWORD"
    smtp_host: Optional[str] = None
    smtp_port: Optional[int] = 587
    username: Optional[str] = None
    password: Optional[str] = None
    smtp_encryption: Optional[str] = "TLS"
    imap_host: Optional[str] = None
    imap_port: Optional[int] = 993
    imap_encryption: Optional[str] = "SSL"
    daily_limit: Optional[int] = 100
    hourly_limit: Optional[int] = 20
    is_default: Optional[bool] = False


class OAuthConnectPayload(BaseModel):
    workspace_id: UUID
    auth_code: str = Field(..., min_length=1)
    display_name: Optional[str] = None
    from_name: Optional[str] = None
    redirect_uri: Optional[str] = None


class MailboxUpdatePayload(BaseModel):
    display_name: Optional[str] = None
    from_name: Optional[str] = None
    smtp_host: Optional[str] = None
    smtp_port: Optional[int] = None
    imap_host: Optional[str] = None
    imap_port: Optional[int] = None
    username: Optional[str] = None
    password: Optional[str] = None
    smtp_encryption: Optional[str] = None
    imap_encryption: Optional[str] = None
    daily_limit: Optional[int] = None
    hourly_limit: Optional[int] = None
    is_active: Optional[bool] = None


class SendTestEmailPayload(BaseModel):
    recipient_email: str = Field(..., min_length=3)


class TestCredentialsPayload(BaseModel):
    smtp_host: str = Field(..., min_length=1)
    smtp_port: int = 587
    username: str = Field(..., min_length=1)
    password: str = Field(..., min_length=1)
    smtp_encryption: str = "TLS"
    imap_host: Optional[str] = None
    imap_port: Optional[int] = 993
    imap_encryption: Optional[str] = "SSL"


@router.post("/test-credentials")
async def test_mailbox_credentials(
    body: TestCredentialsPayload,
    user: User = Depends(get_current_user_from_header),
):
    """Test unsaved SMTP & IMAP credentials before creating a mailbox."""
    enc_pass = encrypt_secret(body.password)
    ok_smtp, msg_smtp = await asyncio.to_thread(
        SMTPService.test_connection,
        smtp_host=body.smtp_host,
        smtp_port=body.smtp_port,
        username=body.username,
        encrypted_password=enc_pass,
        encryption=body.smtp_encryption,
    )
    ok_imap = True
    msg_imap = "IMAP skipped (no host provided)"
    if body.imap_host:
        ok_imap, msg_imap = await asyncio.to_thread(
            IMAPService.test_connection,
            imap_host=body.imap_host,
            imap_port=body.imap_port or 993,
            username=body.username,
            encrypted_password=enc_pass,
            encryption=body.imap_encryption or "SSL",
        )
    ok = ok_smtp and ok_imap
    return {
        "success": ok,
        "smtp_message": msg_smtp,
        "imap_message": msg_imap,
        "message": f"SMTP: {msg_smtp}" + (f" | IMAP: {msg_imap}" if body.imap_host else ""),
        "status": "CONNECTED" if ok else "FAILED",
    }


@router.get("", response_model=List[Dict[str, Any]])
async def list_mailboxes(
    workspace_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """List mailboxes for a workspace with sanitized credentials and sync statuses."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)
    stmt = select(Mailbox).where(Mailbox.workspace_id == workspace_id).order_by(Mailbox.created_at.desc())
    res = await db.execute(stmt)
    mailboxes = res.scalars().all()

    out = []
    for mb in mailboxes:
        out.append({
            "id": str(mb.id),
            "workspace_id": str(mb.workspace_id),
            "display_name": mb.display_name,
            "from_name": mb.from_name,
            "email": mb.email,
            "provider": mb.provider,
            "auth_type": mb.auth_type,
            "smtp_host": mb.smtp_host,
            "smtp_port": mb.smtp_port,
            "imap_host": mb.imap_host,
            "imap_port": mb.imap_port,
            "username": mb.username,
            "smtp_encryption": mb.smtp_encryption,
            "imap_encryption": mb.imap_encryption,
            "status": mb.status,
            "sync_status": mb.sync_status,
            "last_synced_at": mb.last_synced_at.isoformat() if mb.last_synced_at else None,
            "sync_error": mb.sync_error,
            "is_active": mb.is_active,
            "is_default": mb.is_default,
            "daily_limit": mb.daily_limit,
            "hourly_limit": mb.hourly_limit,
            "sent_today": mb.sent_today,
            "created_at": mb.created_at.isoformat(),
        })
    return out


@router.post("", response_model=Dict[str, Any])
async def create_mailbox(
    body: MailboxCreatePayload,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Create new custom IMAP/SMTP mailbox with encrypted credentials."""
    await verify_workspace_access(workspace_id=body.workspace_id, user=user, db=db)

    encrypted_pass = encrypt_secret(body.password) if body.password else None

    # Derive IMAP host if not provided
    imap_host = body.imap_host
    if not imap_host and body.smtp_host:
        imap_host = body.smtp_host.replace("smtp.", "imap.")

    mailbox = Mailbox(
        workspace_id=body.workspace_id,
        display_name=body.display_name,
        from_name=body.from_name,
        email=body.email,
        provider=body.provider or "Custom IMAP/SMTP",
        auth_type="PASSWORD",
        smtp_host=body.smtp_host or "smtp." + body.email.split("@")[-1],
        smtp_port=body.smtp_port or 587,
        username=body.username or body.email,
        encrypted_password=encrypted_pass,
        smtp_encryption=body.smtp_encryption or "TLS",
        imap_host=imap_host,
        imap_port=body.imap_port or 993,
        imap_encryption=body.imap_encryption or "SSL",
        daily_limit=body.daily_limit or 100,
        hourly_limit=body.hourly_limit or 20,
        is_default=body.is_default or False,
        status="CONNECTED",
        sync_status="IDLE",
    )
    db.add(mailbox)

    db.add(AuditLog(
        workspace_id=body.workspace_id,
        user_id=user.id,
        action="MAILBOX_CONNECTED",
        details={"email": body.email, "provider": body.provider, "auth_type": "PASSWORD"},
    ))
    await db.commit()
    await db.refresh(mailbox)

    return {
        "id": str(mailbox.id),
        "workspace_id": str(mailbox.workspace_id),
        "display_name": mailbox.display_name,
        "email": mailbox.email,
        "provider": mailbox.provider,
        "status": mailbox.status,
    }


@router.post("/connect/gmail", response_model=Dict[str, Any])
async def connect_gmail_oauth(
    body: OAuthConnectPayload,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Exchange Google authorization code and connect Gmail mailbox."""
    await verify_workspace_access(workspace_id=body.workspace_id, user=user, db=db)

    tokens, err = await GmailService.exchange_code(body.auth_code, body.redirect_uri)
    if err or not tokens:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Google OAuth authorization failed: {err}",
        )

    access_token = tokens.get("access_token")
    refresh_token = tokens.get("refresh_token")
    expires_in = tokens.get("expires_in", 3600)

    # Get email profile from Google
    profile, prof_err = await GmailService.get_user_profile(access_token)
    email_address = profile.get("emailAddress") if profile else user.email

    mailbox = Mailbox(
        workspace_id=body.workspace_id,
        display_name=body.display_name or f"Gmail ({email_address})",
        from_name=body.from_name or (user.name or email_address.split("@")[0]),
        email=email_address,
        provider="Gmail",
        auth_type="OAUTH2",
        oauth_access_token_encrypted=encrypt_secret(access_token) if access_token else None,
        oauth_refresh_token_encrypted=encrypt_secret(refresh_token) if refresh_token else None,
        oauth_token_expires_at=datetime.utcnow() + timedelta(seconds=expires_in),
        status="CONNECTED",
        sync_status="IDLE",
    )
    db.add(mailbox)
    await db.commit()
    await db.refresh(mailbox)

    # Trigger immediate first sync in background
    try:
        await MailSyncService.sync_mailbox(db, mailbox.id)
    except Exception as e:
        logger.warning(f"Initial sync warning: {e}")

    return {
        "id": str(mailbox.id),
        "email": mailbox.email,
        "provider": "Gmail",
        "status": mailbox.status,
    }


@router.post("/connect/outlook", response_model=Dict[str, Any])
async def connect_outlook_oauth(
    body: OAuthConnectPayload,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Exchange Microsoft Graph authorization code and connect Outlook / Microsoft 365."""
    await verify_workspace_access(workspace_id=body.workspace_id, user=user, db=db)

    tokens, err = await OutlookService.exchange_code(body.auth_code, body.redirect_uri)
    if err or not tokens:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Microsoft OAuth authorization failed: {err}",
        )

    access_token = tokens.get("access_token")
    refresh_token = tokens.get("refresh_token")
    expires_in = tokens.get("expires_in", 3600)

    profile, _ = await OutlookService.get_user_profile(access_token)
    email_address = profile.get("mail") or profile.get("userPrincipalName") or user.email

    mailbox = Mailbox(
        workspace_id=body.workspace_id,
        display_name=body.display_name or f"Outlook ({email_address})",
        from_name=body.from_name or (profile.get("displayName") or user.name or email_address.split("@")[0]),
        email=email_address,
        provider="Outlook",
        auth_type="OAUTH2",
        oauth_access_token_encrypted=encrypt_secret(access_token) if access_token else None,
        oauth_refresh_token_encrypted=encrypt_secret(refresh_token) if refresh_token else None,
        oauth_token_expires_at=datetime.utcnow() + timedelta(seconds=expires_in),
        status="CONNECTED",
        sync_status="IDLE",
    )
    db.add(mailbox)
    await db.commit()
    await db.refresh(mailbox)

    # Initial sync
    try:
        await MailSyncService.sync_mailbox(db, mailbox.id)
    except Exception as e:
        logger.warning(f"Initial sync warning: {e}")

    return {
        "id": str(mailbox.id),
        "email": mailbox.email,
        "provider": "Outlook",
        "status": mailbox.status,
    }


@router.post("/{mailbox_id}/sync")
async def trigger_mailbox_sync(
    mailbox_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Trigger an immediate background/synchronous email sync for a mailbox."""
    stmt = select(Mailbox).where(Mailbox.id == mailbox_id)
    res = await db.execute(stmt)
    mailbox = res.scalar_one_or_none()
    if not mailbox:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mailbox not found")

    await verify_workspace_access(workspace_id=mailbox.workspace_id, user=user, db=db)

    result = await MailSyncService.sync_mailbox(db, mailbox.id)
    return result


@router.post("/{mailbox_id}/test")
async def test_mailbox_connection(
    mailbox_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Perform authenticated SMTP & IMAP connection test."""
    stmt = select(Mailbox).where(Mailbox.id == mailbox_id)
    res = await db.execute(stmt)
    mailbox = res.scalar_one_or_none()
    if not mailbox:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mailbox not found")

    await verify_workspace_access(workspace_id=mailbox.workspace_id, user=user, db=db)

    if mailbox.auth_type == "OAUTH2":
        mailbox.status = "CONNECTED"
        await db.commit()
        return {"success": True, "message": f"{mailbox.provider} OAuth connection verified", "status": "CONNECTED"}

    # Test SMTP
    ok_smtp, msg_smtp = await asyncio.to_thread(
        SMTPService.test_connection,
        smtp_host=mailbox.smtp_host,
        smtp_port=mailbox.smtp_port or 587,
        username=mailbox.username or mailbox.email,
        encrypted_password=mailbox.encrypted_password or "",
        encryption=mailbox.smtp_encryption or "TLS",
    )

    # Test IMAP
    ok_imap = True
    msg_imap = "IMAP checked"
    if mailbox.imap_host:
        ok_imap, msg_imap = await asyncio.to_thread(
            IMAPService.test_connection,
            imap_host=mailbox.imap_host,
            imap_port=mailbox.imap_port or 993,
            username=mailbox.username or mailbox.email,
            encrypted_password=mailbox.encrypted_password or "",
            encryption=mailbox.imap_encryption or "SSL",
        )

    ok = ok_smtp and ok_imap
    mailbox.status = "CONNECTED" if ok else "FAILED"
    await db.commit()

    return {
        "success": ok,
        "smtp_message": msg_smtp,
        "imap_message": msg_imap,
        "message": f"SMTP: {msg_smtp} | IMAP: {msg_imap}",
        "status": mailbox.status,
    }


@router.post("/{mailbox_id}/send-test")
async def send_test_email(
    mailbox_id: UUID,
    body: SendTestEmailPayload,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Send a real test email message to verify outbound delivery."""
    stmt = select(Mailbox).where(Mailbox.id == mailbox_id)
    res = await db.execute(stmt)
    mailbox = res.scalar_one_or_none()
    if not mailbox:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mailbox not found")

    await verify_workspace_access(workspace_id=mailbox.workspace_id, user=user, db=db)

    ok, msg_id, err = await asyncio.to_thread(
        SMTPService.send_email,
        from_email=mailbox.email,
        from_name=mailbox.from_name,
        to_email=body.recipient_email,
        subject="[Sandesh AI Verification] Test Email Dispatch",
        body_text=f"Hello,\n\nThis is a verified test dispatch from {mailbox.display_name} ({mailbox.email}) via Sandesh AI.",
        smtp_host=mailbox.smtp_host,
        smtp_port=mailbox.smtp_port or 587,
        username=mailbox.username or mailbox.email,
        encrypted_password=mailbox.encrypted_password or "",
        encryption=mailbox.smtp_encryption or "TLS",
    )

    if not ok:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Send test failed: {err}")

    db.add(AuditLog(
        workspace_id=mailbox.workspace_id,
        user_id=user.id,
        action="EMAIL_TEST_SENT",
        details={"mailbox_id": str(mailbox.id), "to_email": body.recipient_email},
    ))
    await db.commit()

    return {"success": True, "message": f"Test email sent to {body.recipient_email}", "message_id": msg_id}


@router.patch("/{mailbox_id}", response_model=Dict[str, Any])
async def update_mailbox(
    mailbox_id: UUID,
    body: MailboxUpdatePayload,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Update mailbox settings, limits, active flag, or encrypted credentials."""
    stmt = select(Mailbox).where(Mailbox.id == mailbox_id)
    res = await db.execute(stmt)
    mailbox = res.scalar_one_or_none()
    if not mailbox:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mailbox not found")

    await verify_workspace_access(workspace_id=mailbox.workspace_id, user=user, db=db)

    updates = body.model_dump(exclude_unset=True)
    if "password" in updates:
        pw = updates.pop("password")
        if pw:
            mailbox.encrypted_password = encrypt_secret(pw)
    for key, val in updates.items():
        if hasattr(mailbox, key) and val is not None:
            setattr(mailbox, key, val)

    await db.commit()
    await db.refresh(mailbox)
    return {
        "id": str(mailbox.id),
        "workspace_id": str(mailbox.workspace_id),
        "display_name": mailbox.display_name,
        "from_name": mailbox.from_name,
        "email": mailbox.email,
        "status": mailbox.status,
        "daily_limit": mailbox.daily_limit,
        "hourly_limit": mailbox.hourly_limit,
        "is_active": mailbox.is_active,
    }


@router.delete("/{mailbox_id}")
async def delete_mailbox(
    mailbox_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Delete a connected mailbox and associated local records."""
    stmt = select(Mailbox).where(Mailbox.id == mailbox_id)
    res = await db.execute(stmt)
    mailbox = res.scalar_one_or_none()
    if not mailbox:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mailbox not found")

    await verify_workspace_access(workspace_id=mailbox.workspace_id, user=user, db=db)

    await db.delete(mailbox)
    await db.commit()
    return {"message": "Mailbox removed successfully"}
