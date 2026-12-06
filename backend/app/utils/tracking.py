"""Open/click tracking: signed tokens, link rewriting and the tracking pixel.

Tokens are HMAC-signed and carry the destination URL, so the click endpoint can only ever redirect to a URL
that was in the original email (never an open redirect).
"""

import base64
import hashlib
import hmac
import html as html_lib
import json
import re
from typing import Optional, Tuple

from app.config import get_settings

_HREF_RE = re.compile(r'(<a\s[^>]*?href\s*=\s*)(["\'])(https?://[^"\']+)\2', re.IGNORECASE)
_PIXEL_GIF = base64.b64decode("R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7")


def pixel_bytes() -> bytes:
    return _PIXEL_GIF


def _sign(payload_b64: str) -> str:
    key = ("trk:" + get_settings().auth_secret).encode()
    return hmac.new(key, payload_b64.encode(), hashlib.sha256).hexdigest()[:32]


def make_token(email_id: str, workspace_id: str, url: Optional[str] = None) -> str:
    body = {"e": str(email_id), "w": str(workspace_id)}
    if url:
        body["u"] = url
    b64 = base64.urlsafe_b64encode(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).decode().rstrip("=")
    return f"{b64}.{_sign(b64)}"


def read_token(token: str) -> Optional[Tuple[str, str, Optional[str]]]:
    """(email_id, workspace_id, url) or None if forged / malformed."""
    try:
        b64, sig = token.rsplit(".", 1)
        if not hmac.compare_digest(sig, _sign(b64)):
            return None
        data = json.loads(base64.urlsafe_b64decode(b64 + "=" * (-len(b64) % 4)))
        return data["e"], data["w"], data.get("u")
    except Exception:
        return None


def tracking_base() -> str:
    s = get_settings()
    return (s.public_api_url or f"{s.backend_url}/api/v1").rstrip("/")


def apply_tracking(html: Optional[str], email_id: str, workspace_id: str, opens: bool, clicks: bool) -> Optional[str]:
    """Rewrite http(s) links to the click tracker (except unsubscribe links) and append the open pixel."""
    if not html or not (opens or clicks):
        return html
    base = tracking_base()

    if clicks:
        def sub(m):
            url = html_lib.unescape(m.group(3))
            if "/unsubscribe" in url.lower():
                return m.group(0)
            tracked = f"{base}/t/c/{make_token(email_id, workspace_id, url)}"
            return f"{m.group(1)}{m.group(2)}{html_lib.escape(tracked, quote=True)}{m.group(2)}"

        html = _HREF_RE.sub(sub, html)

    if opens:
        pixel = f'<img src="{base}/t/o/{make_token(email_id, workspace_id)}.gif" width="1" height="1" alt="" style="display:none">'
        html = html.replace("</body>", pixel + "</body>", 1) if "</body>" in html.lower() else html + pixel
    return html
