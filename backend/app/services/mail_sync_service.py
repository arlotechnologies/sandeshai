"""Mailbox Sync Orchestrator Service — Coordinates email synchronization across Gmail, Outlook, and IMAP."""

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import EmailMessage, Mailbox, MailboxSync
from app.services.bounce_parser import parse_bounce
from app.services.email_events import apply_bounce
from app.services.gmail_service import GmailService
from app.services.imap_service import IMAPService
from app.services.outlook_service import OutlookService
from app.utils.security import decrypt_secret, encrypt_secret

logger = logging.getLogger(__name__)


class MailSyncService:
    """Unified service to sync emails from connected mailboxes to EmailMessage store."""

    @classmethod
    async def sync_mailbox(cls, db: AsyncSession, mailbox_id: UUID) -> Dict[str, Any]:
        """Perform synchronization for a single mailbox."""
        stmt = select(Mailbox).where(Mailbox.id == mailbox_id)
        res = await db.execute(stmt)
        mailbox = res.scalar_one_or_none()

        if not mailbox:
            return {"status": "error", "message": "Mailbox not found"}

        if not mailbox.is_active:
            return {"status": "skipped", "message": "Mailbox is inactive"}

        mailbox.sync_status = "SYNCING"
        await db.commit()

        synced_count = 0
        err_msg: Optional[str] = None

        try:
            provider = (mailbox.provider or "").lower()
            auth_type = (mailbox.auth_type or "PASSWORD").upper()

            raw_messages: List[Dict[str, Any]] = []

            # 1. Gmail OAuth
            if "gmail" in provider or (auth_type == "OAUTH2" and "google" in provider):
                if not mailbox.oauth_refresh_token_encrypted:
                    err_msg = "Gmail OAuth refresh token missing"
                else:
                    access_token, expires_in, refresh_err = await GmailService.refresh_access_token(
                        mailbox.oauth_refresh_token_encrypted
                    )
                    if refresh_err or not access_token:
                        err_msg = f"Gmail token refresh failed: {refresh_err}"
                    else:
                        mailbox.oauth_access_token_encrypted = encrypt_secret(access_token)
                        if expires_in:
                            mailbox.oauth_token_expires_at = datetime.utcnow() + timedelta(seconds=int(expires_in))
                        messages, next_token, fetch_err = await GmailService.fetch_messages(
                            access_token=access_token, limit=50
                        )
                        if fetch_err:
                            err_msg = fetch_err
                        else:
                            raw_messages = messages

            # 2. Outlook / Microsoft 365 OAuth
            elif "outlook" in provider or "microsoft" in provider or "365" in provider:
                if not mailbox.oauth_refresh_token_encrypted:
                    err_msg = "Outlook OAuth refresh token missing"
                else:
                    access_token, expires_in, refresh_err = await OutlookService.refresh_access_token(
                        mailbox.oauth_refresh_token_encrypted
                    )
                    if refresh_err or not access_token:
                        err_msg = f"Outlook token refresh failed: {refresh_err}"
                    else:
                        mailbox.oauth_access_token_encrypted = encrypt_secret(access_token)
                        if expires_in:
                            mailbox.oauth_token_expires_at = datetime.utcnow() + timedelta(seconds=int(expires_in))
                        messages, fetch_err = await OutlookService.fetch_messages(
                            access_token=access_token, limit=50
                        )
                        if fetch_err:
                            err_msg = fetch_err
                        else:
                            raw_messages = messages

            # 3. IMAP / SMTP Standard Connection
            else:
                imap_host = mailbox.imap_host or (mailbox.smtp_host.replace("smtp.", "imap.") if mailbox.smtp_host else "")
                imap_port = mailbox.imap_port or 993
                username = mailbox.username or mailbox.email

                if not imap_host or not mailbox.encrypted_password:
                    err_msg = "IMAP configuration or password missing"
                else:
                    # Get last sync UID for this mailbox
                    sync_stmt = (
                        select(MailboxSync)
                        .where(MailboxSync.mailbox_id == mailbox.id, MailboxSync.folder_name == "INBOX")
                        .order_by(MailboxSync.created_at.desc())
                    )
                    sync_res = await db.execute(sync_stmt)
                    last_sync = sync_res.scalars().first()
                    last_uid = last_sync.last_synced_uid if last_sync else None

                    messages, highest_uid, fetch_err = await asyncio.to_thread(
                        IMAPService.fetch_messages,
                        imap_host=imap_host,
                        imap_port=imap_port,
                        username=username,
                        encrypted_password=mailbox.encrypted_password,
                        encryption=mailbox.imap_encryption or "SSL",
                        folder="INBOX",
                        last_synced_uid=last_uid,
                        limit=50,
                    )

                    if fetch_err:
                        err_msg = fetch_err
                    else:
                        raw_messages = messages
                        if highest_uid:
                            db.add(MailboxSync(
                                workspace_id=mailbox.workspace_id,
                                mailbox_id=mailbox.id,
                                folder_name="INBOX",
                                last_synced_uid=highest_uid,
                                status="SUCCESS",
                                messages_synced_count=len(messages),
                            ))

            bounces = []
            new_inbound_ids: List[UUID] = []
            # Store / Upsert messages into Database
            for msg_dict in raw_messages:
                prov_id = msg_dict.get("provider_message_id")
                if not prov_id:
                    continue

                # Check if already exists
                existing_stmt = select(EmailMessage).where(
                    EmailMessage.mailbox_id == mailbox.id,
                    EmailMessage.provider_message_id == prov_id,
                )
                existing_res = await db.execute(existing_stmt)
                existing_msg = existing_res.scalar_one_or_none()

                if existing_msg:
                    # Update status flags
                    existing_msg.is_read = msg_dict.get("is_read", existing_msg.is_read)
                    existing_msg.is_starred = msg_dict.get("is_starred", existing_msg.is_starred)
                    existing_msg.is_archived = msg_dict.get("is_archived", existing_msg.is_archived)
                else:
                    new_msg = EmailMessage(
                        workspace_id=mailbox.workspace_id,
                        mailbox_id=mailbox.id,
                        provider_message_id=prov_id,
                        thread_id=msg_dict.get("thread_id"),
                        from_email=msg_dict.get("from_email", ""),
                        from_name=msg_dict.get("from_name"),
                        to_emails=msg_dict.get("to_emails", []),
                        cc_emails=msg_dict.get("cc_emails", []),
                        bcc_emails=msg_dict.get("bcc_emails", []),
                        reply_to=msg_dict.get("reply_to"),
                        subject=msg_dict.get("subject", ""),
                        body_text=msg_dict.get("body_text", ""),
                        body_html=msg_dict.get("body_html"),
                        snippet=msg_dict.get("snippet"),
                        folder=msg_dict.get("folder", "INBOX"),
                        labels=msg_dict.get("labels", []),
                        is_read=msg_dict.get("is_read", False),
                        is_starred=msg_dict.get("is_starred", False),
                        is_archived=msg_dict.get("is_archived", False),
                        is_spam=msg_dict.get("is_spam", False),
                        is_sent=msg_dict.get("is_sent", False),
                        has_attachments=msg_dict.get("has_attachments", False),
                        attachments=msg_dict.get("attachments", []),
                        message_date=msg_dict.get("message_date", datetime.utcnow()),
                        message_id_header=msg_dict.get("message_id_header"),
                        is_auto_reply=bool(msg_dict.get("is_auto_reply", False)),
                    )
                    db.add(new_msg)
                    await db.flush()
                    synced_count += 1
                    bounce = parse_bounce(new_msg.from_email, new_msg.subject, new_msg.body_text or "")
                    if bounce:
                        bounces.append(bounce)
                    elif not new_msg.is_sent:
                        new_inbound_ids.append(new_msg.id)

            mailbox.last_synced_at = datetime.utcnow()
            if err_msg:
                mailbox.sync_status = "FAILED"
                mailbox.sync_error = err_msg
            else:
                mailbox.sync_status = "SUCCESS"
                mailbox.sync_error = None

            await db.commit()

            for b in bounces:  # bounce notices from remote servers: suppress hard bounces, log the event
                try:
                    await apply_bounce(db, b["recipient"], b["hard"], b["diagnostic"], workspace_id=mailbox.workspace_id, source="DSN")
                except Exception:
                    logger.exception("Could not apply bounce notice")
                    await db.rollback()

            # Trigger AI analysis + reply agent immediately for newly arrived inbound replies (cap per sync)
            analyzed_count = 0
            if new_inbound_ids:
                from app.services.email_analysis_service import EmailAnalysisService

                for mid in new_inbound_ids[:10]:
                    try:
                        if await EmailAnalysisService.analyze_email(db, mid):
                            analyzed_count += 1
                    except Exception:
                        logger.exception(f"Auto-analysis failed for synced message {mid}")
                        await db.rollback()

            return {
                "status": "success" if not err_msg else "partial",
                "synced_count": synced_count,
                "analyzed_count": analyzed_count,
                "error": err_msg,
            }

        except Exception as e:
            logger.error(f"MailSyncService unexpected failure: {e}", exc_info=True)
            mailbox.sync_status = "FAILED"
            mailbox.sync_error = str(e)
            await db.commit()
            return {"status": "error", "message": str(e)}

    @classmethod
    async def sync_all_active_mailboxes(cls, db: AsyncSession) -> Dict[str, Any]:
        """Sync all active mailboxes across all workspaces."""
        stmt = select(Mailbox).where(Mailbox.is_active == True)
        res = await db.execute(stmt)
        mailboxes = res.scalars().all()

        results = {}
        for mb in mailboxes:
            res_dict = await cls.sync_mailbox(db, mb.id)
            results[str(mb.id)] = res_dict

        return results
