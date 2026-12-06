"""Sender-domain identities: DKIM key generation, the DNS records a customer must publish, and verification.

DNS lookups go through `DNSChecker.txt`, which tests replace with a fake, and which runs in a worker thread so
a slow resolver can never block the event loop.
"""

import asyncio
import base64
import logging
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Callable, Dict, List, Optional
from uuid import UUID

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.models import SendingDomain
from app.utils.security import decrypt_secret, encrypt_secret

logger = logging.getLogger(__name__)

_DOMAIN_RE = re.compile(r"^(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")


def normalize_domain(name: str) -> str:
    return (name or "").strip().lower().rstrip(".")


def is_valid_domain(name: str) -> bool:
    return bool(_DOMAIN_RE.match(normalize_domain(name)))


def domain_of(address: str) -> str:
    """Domain part of 'a@b.com' or 'Name <a@b.com>'."""
    addr = address.rsplit("<", 1)[-1].rstrip("> ").strip()
    return normalize_domain(addr.rsplit("@", 1)[-1]) if "@" in addr else ""


def generate_dkim_keypair() -> Dict[str, str]:
    """2048-bit RSA. Returns the PEM private key and the base64 DER public key for the DNS `p=` tag."""
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL,
                                    serialization.NoEncryption()).decode()
    public_der = key.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    return {"private_pem": private_pem, "public_b64": base64.b64encode(public_der).decode()}


def dns_records(domain: SendingDomain) -> List[Dict[str, str]]:
    """The records the customer must add at their DNS host."""
    s = get_settings()
    include = f" include:{s.mail_spf_include}" if s.mail_spf_include else ""
    rua = s.mail_dmarc_report_address or f"dmarc@{domain.name}"
    return [
        {"type": "TXT", "name": domain.name, "purpose": "SPF", "required": "true", "value": f"v=spf1{include} ~all",
         "note": "If you already have an SPF record, merge the include into it instead of adding a second one."},
        {"type": "TXT", "name": f"{domain.dkim_selector}._domainkey.{domain.name}", "purpose": "DKIM", "required": "true",
         "value": f"v=DKIM1; k=rsa; p={domain.dkim_public_key}", "note": ""},
        {"type": "TXT", "name": f"_dmarc.{domain.name}", "purpose": "DMARC", "required": "false",
         "value": f"v=DMARC1; p=none; rua=mailto:{rua}", "note": "Recommended. Start with p=none, tighten to quarantine/reject later."},
    ]


class DNSChecker:
    """TXT lookups. Replace `txt` in tests."""

    @staticmethod
    def txt(name: str) -> List[str]:
        import dns.exception
        import dns.resolver

        try:
            answers = dns.resolver.resolve(name, "TXT", lifetime=5.0)
        except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer, dns.resolver.NoNameservers, dns.exception.Timeout):
            return []
        return ["".join(part.decode("utf-8", "replace") for part in r.strings) for r in answers]


def _norm_txt(value: str) -> str:
    return re.sub(r"\s+", "", value or "")


def check_records(domain: SendingDomain, txt: Callable[[str], List[str]]) -> Dict[str, bool]:
    s = get_settings()
    spf_values = [v for v in txt(domain.name) if v.lower().startswith("v=spf1")]
    spf_ok = bool(spf_values) and (not s.mail_spf_include or any(f"include:{s.mail_spf_include}".lower() in v.lower() for v in spf_values))
    want_key = domain.dkim_public_key
    dkim_ok = any(want_key in _norm_txt(v) for v in txt(f"{domain.dkim_selector}._domainkey.{domain.name}") if "v=dkim1" in v.lower() or "p=" in v.lower())
    dmarc_ok = any(v.lower().startswith("v=dmarc1") for v in txt(f"_dmarc.{domain.name}"))
    return {"spf": spf_ok, "dkim": dkim_ok, "dmarc": dmarc_ok}


async def create_domain(db: AsyncSession, workspace_id: UUID, name: str) -> SendingDomain:
    name = normalize_domain(name)
    if not is_valid_domain(name):
        raise ValueError("Enter a valid domain such as example.com")
    existing = (await db.execute(select(SendingDomain).where(SendingDomain.name == name))).scalar_one_or_none()
    if existing:
        raise ValueError("This domain is already registered" + (" in your workspace" if existing.workspace_id == workspace_id else ""))
    keys = await asyncio.to_thread(generate_dkim_keypair)  # RSA keygen is CPU-bound: keep it off the event loop
    domain = SendingDomain(workspace_id=workspace_id, name=name, dkim_selector=get_settings().mail_dkim_selector,
                           dkim_public_key=keys["public_b64"], dkim_private_key_encrypted=encrypt_secret(keys["private_pem"]))
    db.add(domain)
    await db.commit()
    return domain


async def verify_domain(db: AsyncSession, domain: SendingDomain, txt: Optional[Callable[[str], List[str]]] = None) -> SendingDomain:
    """Re-check DNS. VERIFIED needs SPF and DKIM; DMARC is recorded but optional."""
    result = await asyncio.to_thread(check_records, domain, txt or DNSChecker.txt)
    now = datetime.utcnow()
    domain.spf_verified, domain.dkim_verified, domain.dmarc_verified = result["spf"], result["dkim"], result["dmarc"]
    domain.last_checked_at = now
    if result["spf"] and result["dkim"]:
        domain.status = "VERIFIED"
        domain.verified_at = domain.verified_at or now
    elif domain.status == "VERIFIED":
        domain.status = "FAILED"  # records that used to pass have disappeared: stop sending from this domain
    await db.commit()
    return domain


async def verified_domain_for(db: AsyncSession, workspace_id: UUID, from_address: str) -> Optional[SendingDomain]:
    name = domain_of(from_address)
    if not name:
        return None
    return (await db.execute(select(SendingDomain).where(
        SendingDomain.workspace_id == workspace_id, SendingDomain.name == name, SendingDomain.status == "VERIFIED"))).scalar_one_or_none()


def dkim_private_key(domain: SendingDomain) -> bytes:
    return decrypt_secret(domain.dkim_private_key_encrypted).encode()
