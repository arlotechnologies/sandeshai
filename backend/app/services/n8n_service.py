"""n8n Integration Service — Secure backend integration with self-hosted n8n workflow engine."""

import hmac
import hashlib
import json
import logging
import urllib.request
import urllib.error
from typing import Any, Dict, Tuple
from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

try:
    import httpx
    HAS_HTTPX = True
except ImportError:
    HAS_HTTPX = False


class N8nService:
    """Backend service managing communication between SaaS platform and self-hosted n8n."""

    @staticmethod
    async def health_check() -> Dict[str, Any]:
        """Perform health check on configured self-hosted n8n instance."""
        n8n_base_url = getattr(settings, "n8n_base_url", "http://localhost:5678")
        n8n_api_key = getattr(settings, "n8n_api_key", None)

        headers = {}
        if n8n_api_key:
            headers["X-N8N-API-KEY"] = n8n_api_key

        target_url = f"{n8n_base_url.rstrip('/')}/healthz"

        if HAS_HTTPX:
            try:
                async with httpx.AsyncClient(timeout=5.0) as client:
                    res = await client.get(target_url, headers=headers)
                    if res.status_code in (200, 204, 401):
                        return {"status": "HEALTHY" if res.status_code == 200 else "CONNECTED", "connected": True, "url": n8n_base_url}
                    return {"status": "DEGRADED", "connected": False, "url": n8n_base_url, "http_status": res.status_code}
            except Exception as exc:
                logger.warning(f"[n8n] Health check failed via httpx: {exc}")
                return {"status": "UNAVAILABLE", "connected": False, "url": n8n_base_url, "error": str(exc)}
        else:
            try:
                req = urllib.request.Request(target_url, headers=headers)
                with urllib.request.urlopen(req, timeout=5) as response:
                    return {"status": "HEALTHY", "connected": True, "url": n8n_base_url, "http_status": response.getcode()}
            except urllib.error.HTTPError as exc:
                if exc.code in (200, 204, 401):
                    return {"status": "CONNECTED", "connected": True, "url": n8n_base_url, "http_status": exc.code}
                return {"status": "DEGRADED", "connected": False, "url": n8n_base_url, "http_status": exc.code}
            except Exception as exc:
                return {"status": "UNAVAILABLE", "connected": False, "url": n8n_base_url, "error": str(exc)}

    @staticmethod
    async def trigger_workflow(
        webhook_path_or_url: str,
        payload: Dict[str, Any],
        timeout_seconds: float = 10.0,
    ) -> Tuple[bool, int, Dict[str, Any]]:
        """Trigger an n8n webhook workflow with payload and return response status."""
        n8n_base_url = getattr(settings, "n8n_base_url", "http://localhost:5678").rstrip("/")

        if webhook_path_or_url.startswith("http://") or webhook_path_or_url.startswith("https://"):
            target_url = webhook_path_or_url
        else:
            clean_path = webhook_path_or_url.lstrip("/")
            target_url = f"{n8n_base_url}/webhook/{clean_path}"

        n8n_webhook_secret = getattr(settings, "n8n_webhook_secret", "n8n_default_secret_key")
        raw_body = json.dumps(payload).encode("utf-8")
        signature = hmac.new(n8n_webhook_secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()

        headers = {
            "Content-Type": "application/json",
            "X-Nexsas-Source": "SaaS-Automation-Engine",
            "X-Nexsas-Signature": signature,
        }

        if HAS_HTTPX:
            try:
                async with httpx.AsyncClient(timeout=timeout_seconds) as client:
                    res = await client.post(target_url, json=payload, headers=headers)
                    ok = 200 <= res.status_code < 300
                    try:
                        res_data = res.json()
                    except Exception:
                        res_data = {"text": res.text[:500]}
                    return ok, res.status_code, res_data
            except Exception as exc:
                logger.error(f"[n8n] Workflow trigger failed: {exc}")
                return False, 500, {"error": str(exc)}
        else:
            try:
                req = urllib.request.Request(target_url, data=raw_body, headers=headers, method="POST")
                with urllib.request.urlopen(req, timeout=timeout_seconds) as response:
                    res_body = response.read().decode("utf-8")
                    try:
                        res_data = json.loads(res_body)
                    except Exception:
                        res_data = {"text": res_body[:500]}
                    return True, response.getcode(), res_data
            except urllib.error.HTTPError as exc:
                return False, exc.code, {"error": f"HTTP {exc.code}"}
            except Exception as exc:
                return False, 500, {"error": str(exc)}

    @staticmethod
    def validate_webhook_signature(headers: Dict[str, str], raw_body: bytes) -> bool:
        """Validate incoming webhook payload from n8n using HMAC-SHA256 signature."""
        n8n_webhook_secret = getattr(settings, "n8n_webhook_secret", "n8n_default_secret_key")
        signature = headers.get("x-nexsas-signature") or headers.get("X-Nexsas-Signature") or headers.get("x-n8n-signature")
        if not signature:
            return False
        expected_sig = hmac.new(n8n_webhook_secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(signature.lower(), expected_sig.lower())
