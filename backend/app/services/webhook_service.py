"""Webhook Delivery Service — HMAC-SHA256 signature signing and SSRF security protection."""

import hmac
import hashlib
import ipaddress
import json
import logging
import socket
import time
import urllib.request
import urllib.error
from typing import Any, Dict, Tuple
from urllib.parse import urlparse
from app.utils.security import decrypt_secret

logger = logging.getLogger(__name__)

try:
    import httpx
    HAS_HTTPX = True
except ImportError:
    HAS_HTTPX = False

# Private and cloud metadata IP networks to block for SSRF prevention
BLOCKED_IP_NETWORKS = [
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("169.254.0.0/16"), # Link-local / AWS metadata (169.254.169.254)
    ipaddress.ip_network("0.0.0.0/8"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("fc00::/7"),
    ipaddress.ip_network("fe80::/10"),
]


class WebhookService:
    """Service for validating, signing, and delivering customer outbound webhooks."""

    @staticmethod
    def is_safe_webhook_url(url: str, allow_localhost_dev: bool = False) -> Tuple[bool, str]:
        """Validate destination URL against SSRF vulnerabilities and private IP ranges."""
        try:
            parsed = urlparse(url)
            if parsed.scheme not in ("http", "https"):
                return False, "Invalid URL scheme. Only HTTP and HTTPS are permitted."

            hostname = parsed.hostname
            if not hostname:
                return False, "Invalid hostname in destination URL."

            lowered = hostname.lower()
            is_loopback_name = lowered in ("localhost", "127.0.0.1", "::1")
            if lowered == "0.0.0.0":
                return False, "Requests to 0.0.0.0 are forbidden."
            if not allow_localhost_dev and is_loopback_name:
                return False, "Requests to localhost or loopback addresses are strictly forbidden."

            # Resolve all DNS records (IPv4 & IPv6) and fail closed on resolution error
            try:
                infos = socket.getaddrinfo(hostname, None)
                ips = {ipaddress.ip_address(info[4][0].split("%")[0]) for info in infos}
            except Exception:
                return False, f"Unable to resolve webhook hostname: {hostname}"

            if not ips:
                return False, f"No IP addresses resolved for webhook hostname: {hostname}"

            loopback_nets = (ipaddress.ip_network("127.0.0.0/8"), ipaddress.ip_network("::1/128"))
            for ip_addr in ips:
                if allow_localhost_dev and any(ip_addr in ln for ln in loopback_nets):
                    continue
                for net in BLOCKED_IP_NETWORKS:
                    if ip_addr in net:
                        return False, f"Destination IP address {ip_addr} belongs to a restricted internal network."

            return True, "URL validated"

        except Exception as exc:
            return False, f"URL validation error: {exc}"

    @staticmethod
    async def deliver_webhook(
        target_url: str,
        secret_or_encrypted: str,
        event_id: str,
        event_type: str,
        workspace_id: str,
        payload: Dict[str, Any],
        allow_dev_localhost: bool = False,
    ) -> Tuple[bool, int, str]:
        """Sign payload with HMAC-SHA256 and deliver HTTP POST request to customer endpoint."""
        is_safe, reason = WebhookService.is_safe_webhook_url(target_url, allow_localhost_dev=allow_dev_localhost)
        if not is_safe:
            logger.warning(f"[Webhook] SSRF Protection blocked delivery to {target_url}: {reason}")
            return False, 400, f"SSRF Protection Blocked Destination: {reason}"

        # Decrypt secret if encrypted
        try:
            secret = decrypt_secret(secret_or_encrypted)
        except Exception:
            secret = secret_or_encrypted

        timestamp = str(int(time.time()))
        formatted_payload = {
            "event_id": event_id,
            "event_type": event_type,
            "workspace_id": workspace_id,
            "timestamp": timestamp,
            "data": payload,
        }

        raw_bytes = json.dumps(formatted_payload, sort_keys=True).encode("utf-8")
        sign_base = f"{timestamp}.{event_id}.".encode("utf-8") + raw_bytes
        signature = hmac.new(secret.encode("utf-8"), sign_base, hashlib.sha256).hexdigest()

        headers = {
            "Content-Type": "application/json",
            "X-Nexsas-Signature": f"t={timestamp},v1={signature}",
            "X-Nexsas-Timestamp": timestamp,
            "X-Nexsas-Event-Id": event_id,
            "X-Nexsas-Event-Type": event_type,
            "X-Nexsas-Workspace-Id": workspace_id,
        }

        if HAS_HTTPX:
            try:
                async with httpx.AsyncClient(timeout=10.0, follow_redirects=False) as client:
                    res = await client.post(target_url, content=raw_bytes, headers=headers)
                    ok = 200 <= res.status_code < 300
                    return ok, res.status_code, res.text[:500]
            except Exception as exc:
                return False, 500, str(exc)
        else:
            try:
                req = urllib.request.Request(target_url, data=raw_bytes, headers=headers, method="POST")
                with urllib.request.urlopen(req, timeout=10) as response:
                    res_text = response.read().decode("utf-8")
                    return True, response.getcode(), res_text[:500]
            except urllib.error.HTTPError as exc:
                return False, exc.code, f"HTTP Error {exc.code}"
            except Exception as exc:
                return False, 500, str(exc)
