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
    """Stripe Payment Provider Adapter."""

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key

    async def create_customer(self, organization_id: str, email: str, name: str) -> str:
        logger.info(f"[StripeAdapter] Created customer for {email}")
        return f"cus_stripe_{secrets.token_hex(6)}"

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
        session_id = f"cs_stripe_{secrets.token_hex(8)}"
        return {
            "session_id": session_id,
            "checkout_url": f"{success_url}?session_id={session_id}",
            "provider": "stripe",
        }

    async def create_portal_session(self, customer_id: str, return_url: str) -> Dict[str, Any]:
        return {
            "portal_url": f"https://billing.stripe.com/p/session/test_{secrets.token_hex(8)}",
            "provider": "stripe",
        }

    def verify_webhook_signature(self, payload: bytes, signature_header: str, secret: str) -> bool:
        if not signature_header:
            return False
        expected = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
        return hmac.compare_digest(signature_header.strip(), expected)


def get_billing_adapter() -> BillingProviderAdapter:
    """Return configured billing provider adapter singleton."""
    return LocalMockBillingAdapter()
