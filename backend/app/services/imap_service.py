"""IMAP Email Sync Service — Connects to IMAP servers, fetches and parses messages incrementally."""

import email
from email.header import decode_header
import imaplib
import logging
import ssl
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from app.utils.security import decrypt_secret

logger = logging.getLogger(__name__)


def _decode_str(header_val: Any) -> str:
    """Decode encoded email header value to unicode string."""
    if not header_val:
        return ""
    if isinstance(header_val, bytes):
        try:
            return header_val.decode("utf-8", errors="replace")
        except Exception:
            return str(header_val)
    decoded_fragments = decode_header(header_val)
    parts = []
    for fragment, encoding in decoded_fragments:
        if isinstance(fragment, bytes):
            if encoding:
                try:
                    parts.append(fragment.decode(encoding, errors="replace"))
                except Exception:
                    parts.append(fragment.decode("utf-8", errors="replace"))
            else:
                parts.append(fragment.decode("utf-8", errors="replace"))
        else:
            parts.append(str(fragment))
    return "".join(parts).strip()


class IMAPService:
    """Service to connect, test, and sync emails via standard IMAP4 (SSL/TLS)."""

    @classmethod
    def test_connection(
        cls,
        imap_host: str,
        imap_port: int,
        username: str,
        encrypted_password: str,
        encryption: str = "SSL",
    ) -> Tuple[bool, str]:
        """Test authentication against an IMAP server."""
        try:
            password = decrypt_secret(encrypted_password)
            client = cls._connect(imap_host, imap_port, encryption)
            client.login(username, password)
            client.logout()
            return True, "IMAP connection successful"
        except Exception as e:
            logger.warning(f"IMAP test connection failed: {e}")
            return False, f"IMAP connection failed: {str(e)}"

    @classmethod
    def _connect(cls, imap_host: str, imap_port: int, encryption: str = "SSL") -> imaplib.IMAP4:
        """Establish IMAP connection with appropriate SSL/TLS settings."""
        if encryption.upper() == "SSL" or imap_port == 993:
            ctx = ssl.create_default_context()
            return imaplib.IMAP4_SSL(imap_host, imap_port, ssl_context=ctx, timeout=30)
        else:
            client = imaplib.IMAP4(imap_host, imap_port, timeout=30)
            if encryption.upper() == "STARTTLS":
                ctx = ssl.create_default_context()
                client.starttls(ssl_context=ctx)
            return client

    @classmethod
    def fetch_messages(
        cls,
        imap_host: str,
        imap_port: int,
        username: str,
        encrypted_password: str,
        encryption: str = "SSL",
        folder: str = "INBOX",
        last_synced_uid: Optional[str] = None,
        limit: int = 50,
    ) -> Tuple[List[Dict[str, Any]], Optional[str], Optional[str]]:
        """Fetch emails from IMAP folder incrementally.
        
        Returns:
            (messages_list, highest_uid, error_message)
        """
        try:
            password = decrypt_secret(encrypted_password)
            client = cls._connect(imap_host, imap_port, encryption)
            client.login(username, password)
            
            # Select folder (read-only to avoid accidentally altering flags during fetch)
            status, count_data = client.select(f'"{folder}"', readonly=True)
            if status != "OK":
                client.logout()
                return [], last_synced_uid, f"Failed to select folder {folder}"

            # Search for UIDs
            if last_synced_uid:
                search_crit = f"UID {int(last_synced_uid) + 1}:*"
            else:
                search_crit = "ALL"

            status, data = client.uid("SEARCH", None, search_crit)
            if status != "OK" or not data or not data[0]:
                client.logout()
                return [], last_synced_uid, None

            uids = data[0].split()
            if not uids:
                client.logout()
                return [], last_synced_uid, None

            # Sort ascending and take the latest `limit`
            if len(uids) > limit:
                uids = uids[-limit:]

            fetched_messages: List[Dict[str, Any]] = []
            highest_uid = last_synced_uid

            for uid_bytes in uids:
                uid_str = uid_bytes.decode("ascii")
                status, msg_data = client.uid("FETCH", uid_str, "(BODY.PEEK[] FLAGS)")
                if status != "OK" or not msg_data:
                    continue

                raw_email = None
                flags_str = ""
                for part in msg_data:
                    if isinstance(part, tuple) and len(part) >= 2:
                        raw_email = part[1]
                        if isinstance(part[0], bytes):
                            flags_str = part[0].decode("latin-1", errors="ignore")
                        break

                if not raw_email:
                    continue

                parsed = cls._parse_email_bytes(raw_email, uid_str, folder, flags_str)
                if parsed:
                    fetched_messages.append(parsed)
                    highest_uid = uid_str

            client.logout()
            return fetched_messages, highest_uid, None

        except Exception as e:
            logger.error(f"Error fetching IMAP messages: {e}", exc_info=True)
            return [], last_synced_uid, str(e)

    @classmethod
    def _parse_email_bytes(
        cls, raw_bytes: bytes, uid_str: str, folder: str, flags_str: str
    ) -> Optional[Dict[str, Any]]:
        """Parse raw email bytes into structured dictionary."""
        try:
            msg = email.message_from_bytes(raw_bytes)

            subject = _decode_str(msg.get("Subject", "(No Subject)"))
            from_hdr = _decode_str(msg.get("From", ""))
            to_hdr = _decode_str(msg.get("To", ""))
            cc_hdr = _decode_str(msg.get("Cc", ""))
            bcc_hdr = _decode_str(msg.get("Bcc", ""))
            reply_to = _decode_str(msg.get("Reply-To", ""))
            msg_id = msg.get("Message-ID", uid_str)
            thread_id = msg.get("References") or msg.get("In-Reply-To") or msg_id

            # Parse sender address and name
            from_name, from_email = email.utils.parseaddr(from_hdr)
            if not from_email:
                from_email = from_hdr

            # Parse To list
            to_emails = [addr[1] for addr in email.utils.getaddresses([to_hdr]) if addr[1]]
            cc_emails = [addr[1] for addr in email.utils.getaddresses([cc_hdr]) if addr[1]]
            bcc_emails = [addr[1] for addr in email.utils.getaddresses([bcc_hdr]) if addr[1]]

            # Date parsing
            date_hdr = msg.get("Date")
            msg_date = datetime.now(timezone.utc).replace(tzinfo=None)
            if date_hdr:
                try:
                    parsed_tuple = email.utils.parsedate_to_datetime(date_hdr)
                    if parsed_tuple:
                        msg_date = parsed_tuple.astimezone(timezone.utc).replace(tzinfo=None)
                except Exception:
                    pass

            # Extract body (plain text & HTML) and attachments metadata
            body_text = ""
            body_html = ""
            attachments = []

            if msg.is_multipart():
                for part in msg.walk():
                    content_type = part.get_content_type()
                    disposition = str(part.get("Content-Disposition", ""))

                    if "attachment" in disposition.lower():
                        filename = _decode_str(part.get_filename() or "attachment")
                        payload = part.get_payload(decode=True)
                        size = len(payload) if payload else 0
                        attachments.append({
                            "filename": filename,
                            "content_type": content_type,
                            "size": size,
                        })
                    elif content_type == "text/plain" and not body_text:
                        payload = part.get_payload(decode=True)
                        charset = part.get_content_charset() or "utf-8"
                        body_text = payload.decode(charset, errors="replace") if payload else ""
                    elif content_type == "text/html" and not body_html:
                        payload = part.get_payload(decode=True)
                        charset = part.get_content_charset() or "utf-8"
                        body_html = payload.decode(charset, errors="replace") if payload else ""
            else:
                content_type = msg.get_content_type()
                payload = msg.get_payload(decode=True)
                charset = msg.get_content_charset() or "utf-8"
                content = payload.decode(charset, errors="replace") if payload else ""
                if content_type == "text/html":
                    body_html = content
                else:
                    body_text = content

            if not body_text and body_html:
                import re
                body_text = re.sub(r"<[^>]+>", " ", body_html).strip()

            snippet = body_text[:200].replace("\n", " ").strip() if body_text else ""
            is_read = "\\Seen" in flags_str
            is_starred = "\\Flagged" in flags_str

            auto_hdr = (msg.get("Auto-Submitted", "") or "").lower()
            is_auto_reply = bool(
                (auto_hdr and auto_hdr != "no")
                or (msg.get("Precedence", "") or "").lower() in ("bulk", "junk", "auto_reply", "list")
                or msg.get("X-Autoreply") or msg.get("X-Autorespond") or msg.get("List-Id")
            )
            return {
                "message_id_header": str(msg_id)[:512] if msg.get("Message-ID") else None,
                "is_auto_reply": is_auto_reply,
                "provider_message_id": uid_str,
                "thread_id": thread_id,
                "from_email": from_email,
                "from_name": from_name or from_email.split("@")[0],
                "to_emails": to_emails,
                "cc_emails": cc_emails,
                "bcc_emails": bcc_emails,
                "reply_to": reply_to,
                "subject": subject,
                "body_text": body_text,
                "body_html": body_html,
                "snippet": snippet,
                "folder": folder,
                "labels": [folder],
                "is_read": is_read,
                "is_starred": is_starred,
                "is_archived": folder.lower() in ("archive", "all mail"),
                "is_spam": folder.lower() in ("junk", "spam"),
                "is_sent": folder.lower() in ("sent", "sent items"),
                "has_attachments": len(attachments) > 0,
                "attachments": attachments,
                "message_date": msg_date,
            }
        except Exception as e:
            logger.error(f"Failed to parse email message UID {uid_str}: {e}")
            return None
