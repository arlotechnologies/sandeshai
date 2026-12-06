"""Payment Provider Abstraction Layer."""

import abc
import hashlib
import hmac
import logging
import secrets
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


class BillingProviderAdapter(abc.ABC):
    """Abstract Base Class for Payment Provider Adapters."""

    @abc.abstractmethod
    async def create_customer(self, organization_id: str, email: str, name: str) -> str:
        """Create customer in payment provider portal and return provider_customer_id."""
        pass

    @abc.abstractmethod
    async def create_checkout_session(
        self,
        organization_id: str,
        customer_id: str,
        plan_code: str,
        price_cents: int,
        interval: str,
        success_url: str,
        cancel_url: str,
    ) -> Dict[str, Any]:
        """Create payment checkout session and return checkout URL and session ID."""
        pass

    @abc.abstractmethod
    async def create_portal_session(self, customer_id: str, return_url: str) -> Dict[str, Any]:
        """Create customer billing portal session URL."""
        pass

    @abc.abstractmethod
    def verify_webhook_signature(self, payload: bytes, signature_header: str, secret: str) -> bool:
        """Verify webhook event payload signature."""
        pass


class LocalMockBillingAdapter(BillingProviderAdapter):
    """Sandbox / Mock Payment Provider Adapter for local development or testing."""

    async def create_customer(self, organization_id: str, email: str, name: str) -> str:
        return f"cus_mock_{secrets.token_hex(6)}"

    async def create_checkout_session(
        self,
        organization_id: str,
        customer_id: str,
        plan_code: str,
        price_cents: int,
        interval: str,
        success_url: str,
        cancel_url: str,
    ) -> Dict[str, Any]:
        session_id = f"cs_test_{secrets.token_hex(8)}"
        checkout_url = f"{success_url}?session_id={session_id}&plan={plan_code}"
        return {
            "session_id": session_id,
            "checkout_url": checkout_url,
            "provider": "local_mock",
        }

    async def create_portal_session(self, customer_id: str, return_url: str) -> Dict[str, Any]:
        return {
            "portal_url": f"{return_url}?portal_session=active",
            "provider": "local_mock",
        }

    def verify_webhook_signature(self, payload: bytes, signature_header: str, secret: str) -> bool:
        if not signature_header:
            return False
        expected = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
        return hmac.compare_digest(signature_header.strip(), expected)


class StripeBillingAdapter(BillingProviderAdapter):
    """Stripe adapter using the REST API directly (no SDK). Prices are sent inline from our authoritative plan
    price, so no Stripe dashboard setup is needed beyond the secret key and a webhook endpoint."""

    API = "https://api.stripe.com/v1"
    TOLERANCE_SECONDS = 300

    def __init__(self, api_key: Optional[str] = None, transport=None):
        self.api_key = api_key or ""
        self._transport = transport  # httpx transport override for tests

    async def _post(self, path: str, data: Dict[str, Any]) -> Dict[str, Any]:
        import httpx

        async with httpx.AsyncClient(timeout=20, transport=self._transport) as client:
            res = await client.post(f"{self.API}{path}", data=data, headers={"Authorization": f"Bearer {self.api_key}"})
        body = res.json()
        if res.status_code >= 400:
            raise RuntimeError(f"Stripe error: {body.get('error', {}).get('message', res.status_code)}")
        return body

    async def create_customer(self, organization_id: str, email: str, name: str) -> str:
        body = await self._post("/customers", {"email": email, "name": name, "metadata[organization_id]": organization_id})
        return body["id"]

    async def create_checkout_session(self, organization_id: str, customer_id: str, plan_code: str, price_cents: int,
                                      interval: str, success_url: str, cancel_url: str) -> Dict[str, Any]:
        body = await self._post("/checkout/sessions", {
            "mode": "subscription", "customer": customer_id,
            "success_url": success_url + ("&" if "?" in success_url else "?") + "session_id={CHECKOUT_SESSION_ID}",
            "cancel_url": cancel_url,
            "client_reference_id": organization_id,
            "line_items[0][quantity]": 1,
            "line_items[0][price_data][currency]": "usd",
            "line_items[0][price_data][unit_amount]": price_cents,
            "line_items[0][price_data][recurring][interval]": "year" if interval == "yearly" else "month",
            "line_items[0][price_data][product_data][name]": f"Sandesh AI {plan_code.title()}",
            "metadata[organization_id]": organization_id, "metadata[plan_code]": plan_code, "metadata[interval]": interval,
            "subscription_data[metadata][organization_id]": organization_id, "subscription_data[metadata][plan_code]": plan_code,
        })
        return {"session_id": body["id"], "checkout_url": body["url"], "provider": "stripe"}

    async def create_portal_session(self, customer_id: str, return_url: str) -> Dict[str, Any]:
        body = await self._post("/billing_portal/sessions", {"customer": customer_id, "return_url": return_url})
        return {"portal_url": body["url"], "provider": "stripe"}

    def verify_webhook_signature(self, payload: bytes, signature_header: str, secret: str, now: Optional[float] = None) -> bool:
        """Stripe-Signature: t=<unix>,v1=<hmac_sha256(secret, "<t>.<payload>")>. Rejects stale timestamps (replay)."""
        import time

        if not signature_header or not secret:
            return False
        parts = dict(p.split("=", 1) for p in signature_header.split(",") if "=" in p)
        ts = parts.get("t", "")
        if not ts.isdigit() or abs((now if now is not None else time.time()) - int(ts)) > self.TOLERANCE_SECONDS:
            return False
        expected = hmac.new(secret.encode(), ts.encode() + b"." + payload, hashlib.sha256).hexdigest()
        return any(hmac.compare_digest(v.strip(), expected) for k, v in (p.split("=", 1) for p in signature_header.split(",") if "=" in p) if k.strip() == "v1")


def get_billing_adapter() -> BillingProviderAdapter:
    """Configured provider: BILLING_PROVIDER=stripe (needs STRIPE_SECRET_KEY) or the local mock."""
    from app.config import get_settings

    cfg = get_settings()
    if cfg.billing_provider.lower() == "stripe":
        if not cfg.stripe_secret_key:
            raise RuntimeError("BILLING_PROVIDER=stripe requires STRIPE_SECRET_KEY")
        return StripeBillingAdapter(cfg.stripe_secret_key)
    return LocalMockBillingAdapter()
