"""Microsoft Graph API Service — Outlook & Microsoft 365 OAuth2 sync and dispatch."""

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
import httpx
from app.config import get_settings
from app.utils.security import decrypt_secret

logger = logging.getLogger(__name__)
settings = get_settings()


class OutlookService:
    """Service to interact with Outlook & Microsoft 365 via Microsoft Graph API."""

    TOKEN_URL = "https://login.microsoftonline.com/common/oauth2/v2.0/token"
    API_BASE = "https://graph.microsoft.com/v1.0/me"

    @classmethod
    async def refresh_access_token(cls, encrypted_refresh_token: str) -> Tuple[Optional[str], Optional[int], Optional[str]]:
        """Refresh Microsoft OAuth2 access token using stored refresh token."""
        try:
            refresh_token = decrypt_secret(encrypted_refresh_token)
            async with httpx.AsyncClient(timeout=15.0) as client:
                res = await client.post(
                    cls.TOKEN_URL,
                    data={
                        "client_id": settings.microsoft_client_id,
                        "client_secret": settings.microsoft_client_secret,
                        "refresh_token": refresh_token,
                        "grant_type": "refresh_token",
                        "scope": "https://graph.microsoft.com/Mail.ReadWrite https://graph.microsoft.com/Mail.Send offline_access",
                    },
                )
                if res.status_code == 200:
                    data = res.json()
                    return data.get("access_token"), data.get("expires_in", 3600), None
                else:
                    return None, None, f"Microsoft token refresh failed: {res.text}"
        except Exception as e:
            logger.error(f"Outlook refresh_access_token error: {e}")
            return None, None, str(e)

    @classmethod
    async def exchange_code(cls, auth_code: str, redirect_uri: Optional[str] = None) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        """Exchange authorization code for Microsoft Graph tokens."""
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                res = await client.post(
                    cls.TOKEN_URL,
                    data={
                        "client_id": settings.microsoft_client_id,
                        "client_secret": settings.microsoft_client_secret,
                        "code": auth_code,
                        "grant_type": "authorization_code",
                        "redirect_uri": redirect_uri or settings.microsoft_redirect_uri,
                        "scope": "https://graph.microsoft.com/Mail.ReadWrite https://graph.microsoft.com/Mail.Send offline_access",
                    },
                )
                if res.status_code == 200:
                    return res.json(), None
                return None, f"Microsoft OAuth exchange failed: {res.text}"
        except Exception as e:
            return None, str(e)

    @classmethod
    async def get_user_profile(cls, access_token: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        """Fetch user's Outlook/M365 profile info."""
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                res = await client.get(
                    cls.API_BASE,
                    headers={"Authorization": f"Bearer {access_token}"},
                )
                if res.status_code == 200:
                    return res.json(), None
                return None, f"Failed to get Microsoft profile: {res.text}"
        except Exception as e:
            return None, str(e)

    @classmethod
    async def fetch_messages(
        cls,
        access_token: str,
        limit: int = 50,
        folder: str = "inbox",
    ) -> Tuple[List[Dict[str, Any]], Optional[str]]:
        """Fetch messages from Microsoft Graph API."""
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                endpoint = f"{cls.API_BASE}/mailFolders/{folder}/messages" if folder != "all" else f"{cls.API_BASE}/messages"
                params = {
                    "$top": min(limit, 50),
                    "$orderby": "receivedDateTime desc",
                    "$select": "id,conversationId,subject,bodyPreview,body,from,toRecipients,ccRecipients,bccRecipients,replyTo,isRead,flag,hasAttachments,receivedDateTime,sentDateTime,categories",
                }

                res = await client.get(
                    endpoint,
                    headers={"Authorization": f"Bearer {access_token}"},
                    params=params,
                )

                if res.status_code != 200:
                    return [], f"Failed to fetch Outlook messages: {res.text}"

                data = res.json()
                raw_messages = data.get("value", [])

                parsed_messages: List[Dict[str, Any]] = []
                for item in raw_messages:
                    parsed = cls._parse_outlook_message(item, folder)
                    if parsed:
                        parsed_messages.append(parsed)

                return parsed_messages, None

        except Exception as e:
            logger.error(f"Outlook fetch_messages error: {e}", exc_info=True)
            return [], str(e)

    @classmethod
    def _parse_outlook_message(cls, item: Dict[str, Any], folder: str) -> Optional[Dict[str, Any]]:
        """Parse Microsoft Graph message item into standard dictionary format."""
        try:
            msg_id = item.get("id", "")
            conv_id = item.get("conversationId", msg_id)
            subject = item.get("subject") or "(No Subject)"
            snippet = item.get("bodyPreview") or ""

            body_obj = item.get("body", {})
            content_type = body_obj.get("contentType", "text")
            raw_body = body_obj.get("content", "")

            body_html = raw_body if content_type.lower() == "html" else ""
            body_text = raw_body if content_type.lower() == "text" else ""

            if not body_text and body_html:
                import re
                body_text = re.sub(r"<[^>]+>", " ", body_html).strip()

            from_obj = item.get("from", {}).get("emailAddress", {})
            from_name = from_obj.get("name")
            from_email = from_obj.get("address", "")

            to_emails = [r.get("emailAddress", {}).get("address") for r in item.get("toRecipients", []) if r.get("emailAddress", {}).get("address")]
            cc_emails = [r.get("emailAddress", {}).get("address") for r in item.get("ccRecipients", []) if r.get("emailAddress", {}).get("address")]
            bcc_emails = [r.get("emailAddress", {}).get("address") for r in item.get("bccRecipients", []) if r.get("emailAddress", {}).get("address")]

            reply_to_list = item.get("replyTo", [])
            reply_to = reply_to_list[0].get("emailAddress", {}).get("address") if reply_to_list else None

            is_read = item.get("isRead", False)
            flag_status = item.get("flag", {}).get("flagStatus", "")
            is_starred = flag_status == "flagged"
            has_attachments = item.get("hasAttachments", False)

            received_dt_str = item.get("receivedDateTime")
            msg_date = datetime.now(timezone.utc).replace(tzinfo=None)
            if received_dt_str:
                try:
                    dt = datetime.fromisoformat(received_dt_str.replace("Z", "+00:00"))
                    msg_date = dt.astimezone(timezone.utc).replace(tzinfo=None)
                except Exception:
                    pass

            categories = item.get("categories", [])
            is_sent = folder.lower() in ("sentitems", "sent")

            return {
                "provider_message_id": msg_id,
                "thread_id": conv_id,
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
                "folder": folder.upper(),
                "labels": categories or [folder.upper()],
                "is_read": is_read,
                "is_starred": is_starred,
                "is_archived": folder.lower() == "archive",
                "is_spam": folder.lower() in ("junkemail", "junk"),
                "is_sent": is_sent,
                "has_attachments": has_attachments,
                "attachments": [],
                "message_date": msg_date,
            }
        except Exception as e:
            logger.error(f"Failed to parse Outlook message: {e}")
            return None
