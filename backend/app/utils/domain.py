"""Domain normalization and formula injection prevention utilities."""

import re
from typing import Optional
from urllib.parse import urlparse


def normalize_domain(input_str: Optional[str]) -> Optional[str]:
    """Normalize website URLs or domain strings to canonical domain format.
    
    Examples:
        https://www.example.com/path -> example.com
        http://domain.co.uk:8080/foo -> domain.co.uk
        WWW.EXAMPLE.COM -> example.com
    """
    if not input_str or not input_str.strip():
        return None

    raw = input_str.strip().lower()

    # Add scheme if missing to allow urllib.parse.urlparse to extract netloc
    if not raw.startswith("http://") and not raw.startswith("https://"):
        raw = "http://" + raw

    try:
        parsed = urlparse(raw)
        host = parsed.netloc or parsed.path
        # Remove port if present
        host = host.split(":")[0]
        # Remove leading www.
        if host.startswith("www."):
            host = host[4:]
        # Remove trailing slashes or path artifacts
        host = host.split("/")[0].strip()
        
        # Simple domain validation pattern
        if re.match(r"^[a-z0-9.-]+\.[a-z]{2,}$", host):
            return host
        return host if host else None
    except Exception:
        return input_str.strip().lower()


def sanitize_csv_cell(value: Optional[str]) -> Optional[str]:
    """Mitigate formula injection in exported CSV cells.
    
    Prevents executable formula triggers in Excel/Google Sheets by prefixing dangerous
    leading characters (=, +, -, @, \t, \r) with an apostrophe.
    """
    if not value or not isinstance(value, str):
        return value

    stripped = value.strip()
    if stripped.startswith(("=", "+", "-", "@", "\t", "\r")):
        return f"'{value}"
    return value
