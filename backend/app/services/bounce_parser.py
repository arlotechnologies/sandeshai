"""Parse bounce (DSN) messages such as 'Undelivered Mail Returned to Sender' into a structured result."""

import re
from typing import Dict, Optional

_BOUNCE_SENDERS = ("mailer-daemon", "postmaster", "mail delivery", "mailer_daemon")
_BOUNCE_SUBJECTS = ("undelivered mail", "delivery status notification", "mail delivery failed", "returned mail",
                    "failure notice", "delivery failure", "undeliverable", "could not be delivered", "delivery has failed")
_ADDR = r"[A-Za-z0-9._%+\-']+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}"

# Enhanced status codes that mean "this address is bad" (hard) vs temporary or policy problems (soft).
_SOFT_PREFIXES = ("5.2.2", "5.2.3", "5.3.4", "5.4.", "5.5.3", "5.7.", "4.")


def looks_like_bounce(from_email: str, subject: str) -> bool:
    return any(k in (from_email or "").lower() for k in _BOUNCE_SENDERS) or any(k in (subject or "").lower() for k in _BOUNCE_SUBJECTS)


def parse_bounce(from_email: str, subject: str, body: str) -> Optional[Dict[str, object]]:
    """Returns {recipient, status, hard, diagnostic} or None when the message is not a recognisable bounce."""
    if not looks_like_bounce(from_email, subject):
        return None
    text = body or ""

    recipient = None
    for pattern in (rf"Final-Recipient:\s*rfc822;\s*<?({_ADDR})", rf"Original-Recipient:\s*rfc822;\s*<?({_ADDR})",
                    rf"(?:to|for|recipient)[^\n<]{{0,40}}<({_ADDR})>", rf"<({_ADDR})>:", rf"({_ADDR})\s+(?:was not delivered|could not be delivered)"):
        m = re.search(pattern, text, re.IGNORECASE)
        if m:
            recipient = m.group(1).lower()
            break
    if not recipient:
        return None

    status = None
    m = re.search(r"Status:\s*([245]\.\d{1,3}\.\d{1,3})", text, re.IGNORECASE) or re.search(r"\b([245]\.\d{1,3}\.\d{1,3})\b", text)
    if m:
        status = m.group(1)
    diag = re.search(r"Diagnostic-Code:\s*(?:smtp;)?\s*(.+)", text, re.IGNORECASE)
    smtp_code = re.search(r"\b([245]\d{2})[ -]\d?\.?\d?\.?\d?", diag.group(1)) if diag else None
    diagnostic = (diag.group(1).strip() if diag else (text.strip().splitlines() or [""])[0])[:500]

    if status:
        hard = status.startswith("5.") and not status.startswith(_SOFT_PREFIXES)
    elif smtp_code:
        hard = smtp_code.group(1).startswith("5") and smtp_code.group(1) != "552"
    else:
        hard = False  # unknown: do not suppress on a guess
    return {"recipient": recipient, "status": status, "hard": hard, "diagnostic": diagnostic}
