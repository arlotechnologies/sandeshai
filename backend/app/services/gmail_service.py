"""Gmail API Service — Google OAuth2 token handling, message sync, and dispatch via Gmail REST API."""

import base64
import email
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
import httpx
from app.config import get_settings
from app.utils.security import decrypt_secret, encrypt_secret

logger = logging.getLogger(__name__)
settings = get_settings()


class GmailService:
    """Service to interact with Gmail via Google OAuth2 REST API."""

    TOKEN_URL = "https://oauth2.googleapis.com/token"
    API_BASE = "https://gmail.googleapis.com/gmail/v1/users/me"

    @classmethod
    async def refresh_access_token(cls, encrypted_refresh_token: str) -> Tuple[Optional[str], Optional[int], Optional[str]]:
        """Refresh Google OAuth2 access token using stored refresh token.
        
        Returns:
            (new_access_token, expires_in_seconds, error_message)
        """
        try:
            refresh_token = decrypt_secret(encrypted_refresh_token)
            async with httpx.AsyncClient(timeout=15.0) as client:
                res = await client.post(
                    cls.TOKEN_URL,
                    data={
                        "client_id": settings.google_client_id,
                        "client_secret": settings.google_client_secret,
                        "refresh_token": refresh_token,
                        "grant_type": "refresh_token",
                    },
                )
                if res.status_code == 200:
                    data = res.json()
                    return data.get("access_token"), data.get("expires_in", 3600), None
                else:
                    return None, None, f"Google token refresh failed: {res.text}"
        except Exception as e:
            logger.error(f"Gmail refresh_access_token error: {e}")
            return None, None, str(e)

    @classmethod
    async def exchange_code(cls, auth_code: str, redirect_uri: Optional[str] = None) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        """Exchange OAuth authorization code for access and refresh tokens."""
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                res = await client.post(
                    cls.TOKEN_URL,
                    data={
                        "client_id": settings.google_client_id,
                        "client_secret": settings.google_client_secret,
                        "code": auth_code,
                        "grant_type": "authorization_code",
                        "redirect_uri": redirect_uri or settings.google_redirect_uri,
                    },
                )
                if res.status_code == 200:
                    return res.json(), None
                return None, f"Google OAuth exchange failed: {res.text}"
        except Exception as e:
            return None, str(e)

    @classmethod
    async def get_user_profile(cls, access_token: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        """Fetch user's Gmail email address and profile info."""
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                res = await client.get(
                    f"{cls.API_BASE}/profile",
                    headers={"Authorization": f"Bearer {access_token}"},
                )
                if res.status_code == 200:
                    return res.json(), None
                return None, f"Failed to get Gmail profile: {res.text}"
        except Exception as e:
            return None, str(e)

    @classmethod
    async def fetch_messages(
        cls,
        access_token: str,
        limit: int = 50,
        query: str = "in:inbox OR in:sent",
        page_token: Optional[str] = None,
    ) -> Tuple[List[Dict[str, Any]], Optional[str], Optional[str]]:
        """Fetch messages from Gmail API and parse them into standard format."""
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                params: Dict[str, Any] = {"maxResults": min(limit, 50), "q": query}
                if page_token:
                    params["pageToken"] = page_token

                list_res = await client.get(
                    f"{cls.API_BASE}/messages",
                    headers={"Authorization": f"Bearer {access_token}"},
                    params=params,
                )

                if list_res.status_code != 200:
                    return [], None, f"Failed to list Gmail messages: {list_res.text}"

                list_data = list_res.json()
                msg_refs = list_data.get("messages", [])
                next_page_token = list_data.get("nextPageToken")

                parsed_messages: List[Dict[str, Any]] = []

                for ref in msg_refs:
                    msg_id = ref.get("id")
                    if not msg_id:
                        continue

                    detail_res = await client.get(
                        f"{cls.API_BASE}/messages/{msg_id}",
                        headers={"Authorization": f"Bearer {access_token}"},
                        params={"format": "full"},
                    )
                    if detail_res.status_code != 200:
                        continue

                    msg_data = detail_res.json()
                    parsed = cls._parse_gmail_message(msg_data)
                    if parsed:
                        parsed_messages.append(parsed)

                return parsed_messages, next_page_token, None

        except Exception as e:
            logger.error(f"Gmail fetch_messages error: {e}", exc_info=True)
            return [], None, str(e)

    @classmethod
    def _parse_gmail_message(cls, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Parse raw Gmail message payload into standard dictionary format."""
        try:
            msg_id = data.get("id", "")
            thread_id = data.get("threadId", msg_id)
            label_ids = data.get("labelIds", [])
            snippet = data.get("snippet", "")
            internal_date_ms = int(data.get("internalDate", 0))

            msg_date = (
                datetime.fromtimestamp(internal_date_ms / 1000.0, tz=timezone.utc).replace(tzinfo=None)
                if internal_date_ms > 0
                else datetime.now(timezone.utc).replace(tzinfo=None)
            )

            payload = data.get("payload", {})
            headers_list = payload.get("headers", [])
            headers = {h.get("name", "").lower(): h.get("value", "") for h in headers_list}

            subject = headers.get("subject", "(No Subject)")
            from_hdr = headers.get("from", "")
            to_hdr = headers.get("to", "")
            cc_hdr = headers.get("cc", "")
            bcc_hdr = headers.get("bcc", "")
            reply_to = headers.get("reply-to", "")

            from_name, from_email = email.utils.parseaddr(from_hdr)
            if not from_email:
                from_email = from_hdr

            to_emails = [addr[1] for addr in email.utils.getaddresses([to_hdr]) if addr[1]]
            cc_emails = [addr[1] for addr in email.utils.getaddresses([cc_hdr]) if addr[1]]
            bcc_emails = [addr[1] for addr in email.utils.getaddresses([bcc_hdr]) if addr[1]]

            body_text, body_html, attachments = cls._extract_parts(payload)

            is_read = "UNREAD" not in label_ids
            is_starred = "STARRED" in label_ids
            is_sent = "SENT" in label_ids
            is_spam = "SPAM" in label_ids
            is_archived = "INBOX" not in label_ids and not is_sent

            folder = "SENT" if is_sent else ("SPAM" if is_spam else "INBOX")

            return {
                "provider_message_id": msg_id,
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
                "labels": label_ids,
                "is_read": is_read,
                "is_starred": is_starred,
                "is_archived": is_archived,
                "is_spam": is_spam,
                "is_sent": is_sent,
                "has_attachments": len(attachments) > 0,
                "attachments": attachments,
                "message_date": msg_date,
            }
        except Exception as e:
            logger.error(f"Failed to parse Gmail message: {e}")
            return None

    @classmethod
    def _extract_parts(cls, payload: Dict[str, Any]) -> Tuple[str, str, List[Dict[str, Any]]]:
        """Extract text, HTML, and attachments from Gmail payload tree."""
        body_text = ""
        body_html = ""
        attachments = []

        def _walk(part: Dict[str, Any]):
            nonlocal body_text, body_html, attachments
            mime_type = part.get("mimeType", "")
            filename = part.get("filename", "")
            body = part.get("body", {})

            if filename:
                size = body.get("size", 0)
                attachments.append({
                    "filename": filename,
                    "content_type": mime_type,
                    "size": size,
                })

            data_str = body.get("data")
            if data_str:
                try:
                    decoded = base64.urlsafe_b64decode(data_str.encode("ASCII")).decode("utf-8", errors="replace")
                    if mime_type == "text/plain" and not body_text:
                        body_text = decoded
                    elif mime_type == "text/html" and not body_html:
                        body_html = decoded
                except Exception:
                    pass

            for subpart in part.get("parts", []):
                _walk(subpart)

        _walk(payload)
        return body_text, body_html, attachments
