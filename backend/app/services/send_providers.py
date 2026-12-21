"""Outbound transport for the bulk sender: SMTP relay sessions, rate limiting, error classification.

Works with any provider that exposes SMTP (Amazon SES, Resend, Postmark, Mailgun, SendGrid, Google/Microsoft
mailboxes) — the provider is chosen purely by configuration. Everything here is synchronous and meant to run
in worker threads (see bulk_sender), so a slow or hung server can never block the event loop.
"""

import base64
import json
import logging
import os
import smtplib
import ssl
import threading
import time
from dataclasses import dataclass
from email import encoders
from email.mime.base import MIMEBase
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formatdate, make_msgid, formataddr
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger(__name__)

# Result kinds
SENT = "sent"
BOUNCE = "bounce"          # permanent recipient failure: suppress, never retry
TRANSIENT = "transient"    # temporary failure: retry with backoff
FATAL = "fatal"            # provider/account/config problem: not the recipient's fault, stop and hold
DEFERRED = "deferred"      # never attempted (batch stopped early): requeue without using an attempt

# Provider/config problems that must not be mistaken for a recipient bounce, even on a 5xx.
_FATAL_HINTS = ("not verified", "authentication", "relay access denied", "suspended",
                "sending quota", "daily sending", "sender address rejected", "account is")
_FATAL_CODES = {530, 534, 535, 538}
# Rejections that blame OUR ip/domain rather than the recipient. Never treat these as a bad address (that would
# suppress good recipients); retry later and let the operator fix the reputation problem.
_BLOCK_HINTS = ("spamhaus", "blocklist", "blacklist", "dnsbl", "rbl", "poor reputation", "ip reputation", "has been blocked",
                "blocked using", "sender ip", "rate limited", "too many", "temporarily deferred", "greylist", "try again")
_MAX_CONSECUTIVE_PROVIDER_FAILURES = 5


@dataclass
class TransportConfig:
    host: str
    port: int = 587
    username: str = ""
    password: str = ""
    encryption: str = "TLS"  # TLS (STARTTLS) | SSL | NONE
    timeout: int = 20
    mode: str = "smtp"       # smtp (one relay host) | direct (look up each recipient's MX)

    @property
    def key(self) -> str:
        return "direct" if self.mode == "direct" else f"{self.host}:{self.port}:{self.username}"


@dataclass
class DKIMKey:
    domain: str
    selector: str
    private_key_pem: bytes


@dataclass
class OutboundMessage:
    id: str
    from_email: str
    from_name: str
    to_email: str
    subject: str
    body_text: str
    body_html: Optional[str] = None
    unsubscribe_url: Optional[str] = None
    reply_to: Optional[str] = None
    in_reply_to: Optional[str] = None
    references: Optional[str] = None
    envelope_from: Optional[str] = None  # SMTP MAIL FROM (bounce address); defaults to from_email
    dkim: Optional[DKIMKey] = None
    cc_emails: Optional[List[str]] = None
    bcc_emails: Optional[List[str]] = None
    custom_headers: Optional[Dict[str, str]] = None
    tags: Optional[List[Dict[str, str]]] = None
    attachments: Optional[List[Dict[str, Any]]] = None


@dataclass
class SendResult:
    id: str
    kind: str
    message_id: Optional[str] = None
    code: Optional[int] = None
    error: Optional[str] = None

    @property
    def ok(self) -> bool:
        return self.kind == SENT


class TokenBucket:
    """Thread-safe token bucket. rate <= 0 means unlimited."""

    def __init__(self, rate_per_second: float, burst: Optional[float] = None):
        self.rate = float(rate_per_second)
        self.capacity = float(burst if burst is not None else max(1.0, self.rate))
        self._tokens = self.capacity
        self._stamp = time.monotonic()
        self._lock = threading.Lock()

    def acquire(self, n: float = 1.0, sleep: Callable[[float], None] = time.sleep) -> None:
        if self.rate <= 0:
            return
        while True:
            with self._lock:
                now = time.monotonic()
                self._tokens = min(self.capacity, self._tokens + (now - self._stamp) * self.rate)
                self._stamp = now
                if self._tokens >= n:
                    self._tokens -= n
                    return
                wait = (n - self._tokens) / self.rate
            sleep(min(wait, 0.25))


_limiters: Dict[float, TokenBucket] = {}
_limiters_lock = threading.Lock()


def get_limiter(rate_per_second: float) -> TokenBucket:
    """One shared limiter per rate within a process, so parallel connections share the budget."""
    with _limiters_lock:
        if rate_per_second not in _limiters:
            _limiters[rate_per_second] = TokenBucket(rate_per_second)
        return _limiters[rate_per_second]


def classify_error(code: Optional[int], text: str) -> str:
    t = (text or "").lower()
    if code in _FATAL_CODES or any(h in t for h in _FATAL_HINTS):
        return FATAL
    if any(h in t for h in _BLOCK_HINTS):
        return TRANSIENT
    if code is not None and 500 <= code < 600:
        return TRANSIENT if code == 552 else BOUNCE  # 552 = mailbox full: soft failure
    return TRANSIENT


_RESERVED_HEADERS = {
    "from", "to", "cc", "bcc", "subject", "date", "message-id", "content-type", "mime-version",
    "dkim-signature", "return-path", "received", "content-transfer-encoding",
}


def _safe_header_value(val: str) -> str:
    return str(val).replace("\r", " ").replace("\n", " ").strip()


def build_mime(msg: OutboundMessage) -> MIMEMultipart:
    alt = MIMEMultipart("alternative")
    alt.attach(MIMEText(msg.body_text, "plain", "utf-8"))
    if msg.body_html:
        alt.attach(MIMEText(msg.body_html, "html", "utf-8"))

    has_attachments = bool(msg.attachments)
    if has_attachments:
        mime = MIMEMultipart("mixed")
        has_inline = any(bool(a.get("content_id")) for a in (msg.attachments or []))
        if has_inline:
            related = MIMEMultipart("related")
            related.attach(alt)
            for att in msg.attachments or []:
                if att.get("content_id"):
                    related.attach(_build_attachment_part(att))
            mime.attach(related)
            for att in msg.attachments or []:
                if not att.get("content_id"):
                    mime.attach(_build_attachment_part(att))
        else:
            mime.attach(alt)
            for att in msg.attachments or []:
                mime.attach(_build_attachment_part(att))
    else:
        mime = alt

    mime["Subject"] = _safe_header_value(msg.subject)
    mime["From"] = formataddr((_safe_header_value(msg.from_name), msg.from_email)) if msg.from_name else msg.from_email
    mime["To"] = msg.to_email
    if msg.cc_emails:
        mime["Cc"] = ", ".join(_safe_header_value(a) for a in msg.cc_emails if a)
    mime["Date"] = formatdate(localtime=False)
    mime["Message-ID"] = make_msgid(domain=msg.from_email.split("@")[-1] or None)
    if msg.reply_to:
        mime["Reply-To"] = _safe_header_value(msg.reply_to)
    if msg.in_reply_to:  # keeps the reply in the same thread in the recipient's mail client
        mime["In-Reply-To"] = _safe_header_value(msg.in_reply_to)
        mime["References"] = _safe_header_value(msg.references or msg.in_reply_to)
    if msg.unsubscribe_url:
        # RFC 8058 one-click unsubscribe — required by Gmail/Yahoo for bulk senders
        mime["List-Unsubscribe"] = f"<{_safe_header_value(msg.unsubscribe_url)}>"
        mime["List-Unsubscribe-Post"] = "List-Unsubscribe=One-Click"
    if msg.tags:
        try:
            mime["X-Sandesh-Tags"] = _safe_header_value(json.dumps(msg.tags, separators=(",", ":")))
        except Exception:
            pass
    if msg.custom_headers:
        for k, v in msg.custom_headers.items():
            hk = _safe_header_value(k)
            if not hk or hk.lower() in _RESERVED_HEADERS or ":" in hk:
                continue
            mime[hk] = _safe_header_value(v)
    return mime


def _build_attachment_part(att: Dict[str, Any]) -> MIMEBase:
    content_type = str(att.get("content_type") or "application/octet-stream")
    if "/" in content_type:
        maintype, subtype = content_type.split("/", 1)
    else:
        maintype, subtype = "application", "octet-stream"
    part = MIMEBase(maintype.strip() or "application", subtype.strip() or "octet-stream")
    raw_content = att.get("content") or ""
    if isinstance(raw_content, bytes):
        data = raw_content
    else:
        data = base64.b64decode(str(raw_content))
    part.set_payload(data)
    encoders.encode_base64(part)
    filename = _safe_header_value(str(att.get("filename") or "attachment"))
    cid = att.get("content_id")
    if cid:
        part.add_header("Content-ID", f"<{_safe_header_value(str(cid)).strip('<>')}>")
        part.add_header("Content-Disposition", "inline", filename=filename)
    else:
        part.add_header("Content-Disposition", "attachment", filename=filename)
    return part


_SIGNED_HEADERS = [b"from", b"to", b"cc", b"subject", b"date", b"message-id", b"reply-to", b"in-reply-to", b"references", b"list-unsubscribe", b"list-unsubscribe-post", b"mime-version", b"content-type"]


def serialize_message(msg: OutboundMessage, mime: Optional[MIMEMultipart] = None) -> bytes:
    """Wire format (CRLF). DKIM-signs with the sender domain's key when one is attached; if signing fails the
    mail is still sent unsigned rather than lost."""
    mime = mime or build_mime(msg)
    raw = mime.as_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    if msg.dkim:
        try:
            import dkim

            present = {k.lower().encode() for k in mime.keys()}
            signature = dkim.sign(raw, msg.dkim.selector.encode(), msg.dkim.domain.encode(), msg.dkim.private_key_pem,
                                  include_headers=[h for h in _SIGNED_HEADERS if h in present])
            raw = signature + raw
        except Exception as exc:
            logger.error(f"DKIM signing failed for {msg.dkim.domain}: {exc}")
    return raw


class SMTPSession:
    """One reusable SMTP connection that reconnects on demand."""

    def __init__(self, cfg: TransportConfig):
        self.cfg = cfg
        self._server: Optional[smtplib.SMTP] = None

    def _connect(self) -> smtplib.SMTP:
        cfg = self.cfg
        ctx = ssl.create_default_context()
        if cfg.encryption.upper() == "SSL" or cfg.port == 465:
            server: smtplib.SMTP = smtplib.SMTP_SSL(cfg.host, cfg.port, timeout=cfg.timeout, context=ctx)
        else:
            server = smtplib.SMTP(cfg.host, cfg.port, timeout=cfg.timeout)
            server.ehlo()
            if cfg.encryption.upper() == "TLS":
                server.starttls(context=ctx)
                server.ehlo()
        if cfg.username:
            server.login(cfg.username, cfg.password)
        return server

    def close(self) -> None:
        if self._server is not None:
            try:
                self._server.quit()
            except Exception:
                try:
                    self._server.close()
                except Exception:
                    pass
            self._server = None

    def send(self, msg: OutboundMessage) -> SendResult:
        mime = build_mime(msg)
        try:
            if self._server is None:
                self._server = self._connect()
            recipients: List[str] = []
            seen_rcpts = set()
            for addr in [msg.to_email, *(msg.cc_emails or []), *(msg.bcc_emails or [])]:
                norm = (addr or "").strip()
                if norm and norm.lower() not in seen_rcpts:
                    seen_rcpts.add(norm.lower())
                    recipients.append(norm)
            refused = self._server.sendmail(msg.envelope_from or msg.from_email, recipients, serialize_message(msg, mime))
            if refused and (len(refused) == len(recipients) or msg.to_email in refused):  # primary/all rejected
                code, text = next(iter(refused.values()))
                return SendResult(msg.id, classify_error(code, _text(text)), code=code, error=_text(text))
            return SendResult(msg.id, SENT, message_id=mime["Message-ID"])
        except smtplib.SMTPRecipientsRefused as exc:
            code, text = next(iter(exc.recipients.values()), (None, b"recipient refused"))
            self._reset()
            return SendResult(msg.id, classify_error(code, _text(text)), code=code, error=_text(text))
        except smtplib.SMTPResponseException as exc:  # includes SenderRefused, DataError, AuthenticationError
            self._reset()
            return SendResult(msg.id, classify_error(exc.smtp_code, _text(exc.smtp_error)), code=exc.smtp_code, error=_text(exc.smtp_error))
        except (smtplib.SMTPServerDisconnected, smtplib.SMTPConnectError, ConnectionError, TimeoutError, OSError, ssl.SSLError) as exc:
            self.close()
            return SendResult(msg.id, TRANSIENT, error=f"{type(exc).__name__}: {exc}"[:500])
        except Exception as exc:  # never let one message kill the batch
            self.close()
            return SendResult(msg.id, TRANSIENT, error=f"{type(exc).__name__}: {exc}"[:500])

    def _reset(self) -> None:
        try:
            if self._server is not None:
                self._server.rset()
        except Exception:
            self.close()


def _text(value) -> str:
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    return str(value)


def send_chunk(
    cfg: TransportConfig,
    messages: List[OutboundMessage],
    limiter: TokenBucket,
    session_factory: Callable[[TransportConfig], "SMTPSession"] = SMTPSession,
) -> List[SendResult]:
    """Send messages sequentially over one connection. Runs in a worker thread.

    Stops early — marking the rest DEFERRED — when the provider itself is failing (auth/quota/outage),
    so a broken relay is never hammered and the batch can't hang on 500 slow timeouts.
    """
    if cfg.mode == "direct":
        from app.services.direct_transport import send_direct

        return send_direct(cfg, messages, limiter)
    session = session_factory(cfg)
    results: List[SendResult] = []
    provider_failures = 0
    try:
        for i, msg in enumerate(messages):
            limiter.acquire()
            res = session.send(msg)
            results.append(res)
            if res.kind in (FATAL, TRANSIENT) and (res.code is None or res.kind == FATAL):
                provider_failures += 1
            elif res.kind in (SENT, BOUNCE):
                provider_failures = 0
            if res.kind == FATAL or provider_failures >= _MAX_CONSECUTIVE_PROVIDER_FAILURES:
                results.extend(SendResult(m.id, DEFERRED, error="Batch stopped: provider unavailable") for m in messages[i + 1:])
                break
    finally:
        session.close()
    return results


def dev_mailpit_config() -> TransportConfig:
    """Development safety: all mail goes to the local Mailpit catcher, never to real recipients."""
    from app.config import get_settings

    s = get_settings()
    return TransportConfig(host=s.smtp_test_host, port=s.smtp_test_port, encryption="NONE", timeout=10)


def is_development_mode() -> bool:
    return os.getenv("EMAIL_MODE", "development").lower() == "development"
