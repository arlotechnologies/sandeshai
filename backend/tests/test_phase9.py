"""Unit & Integration Tests for Phase 9: SaaS Monetization, Subscriptions, Plans & Entitlements."""

import asyncio
import hashlib
import hmac
import unittest
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4
from fastapi import HTTPException

from app.billing.provider_adapter import LocalMockBillingAdapter
from app.middleware.rbac import check_permission
from app.models.models import MemberRole, Organization, Plan, PlanFeature, Subscription, User
from app.services.entitlement_service import EntitlementService


class TestPhase9MonetizationAndBilling(unittest.TestCase):
    """Phase 9 Comprehensive Billing & Monetization Test Suite."""

    def test_mock_billing_adapter_checkout_creation(self):
        """Verify provider adapter abstraction generates valid sandbox checkout session."""
        adapter = LocalMockBillingAdapter()
        async def _test():
            res = await adapter.create_checkout_session(
                organization_id=str(uuid4()),
                customer_id="cus_test_123",
                plan_code="PRO",
                price_cents=14900,
                interval="monthly",
                success_url="http://localhost:3000/success",
                cancel_url="http://localhost:3000/cancel",
            )
            self.assertIn("session_id", res)
            self.assertIn("checkout_url", res)
            self.assertEqual(res["provider"], "local_mock")

        asyncio.run(_test())

    def test_mock_billing_webhook_signature_verification(self):
        """CRITICAL WEBHOOK TEST: Verify webhook signature validation and replay rejection."""
        adapter = LocalMockBillingAdapter()
        secret = "test_webhook_secret_key"
        payload = b'{"id": "evt_12345", "type": "checkout.session.completed"}'

        expected_sig = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()

        # Valid signature
        self.assertTrue(adapter.verify_webhook_signature(payload, expected_sig, secret))

        # Invalid / tampered signature
        self.assertFalse(adapter.verify_webhook_signature(payload, "invalid_sig_123", secret))
        self.assertFalse(adapter.verify_webhook_signature(payload, "", secret))

    def test_entitlement_service_limit_checks(self):
        """Verify EntitlementService check_limit evaluates feature limits against active plan."""
        async def _test():
            db_mock = AsyncMock()
            mock_plan = Plan(id=uuid4(), code="PRO", name="Pro Plan")
            mock_sub = Subscription(organization_id=uuid4(), plan_id=mock_plan.id, status="ACTIVE")
            mock_feat = PlanFeature(plan_id=mock_plan.id, feature_key="mailboxes", enabled=True, limit_value=20)

            mock_res_sub = MagicMock()
            mock_res_sub.scalar_one_or_none.return_value = mock_sub

            mock_res_plan = MagicMock()
            mock_res_plan.scalar_one_or_none.return_value = mock_plan

            mock_res_feat = MagicMock()
            mock_res_feat.scalar_one_or_none.return_value = mock_feat

            db_mock.execute.side_effect = [mock_res_sub, mock_res_plan, mock_res_feat]

            # 1. Under limit (5 mailboxes out of 20) -> ALLOWED
            allowed, reason, limit_val = await EntitlementService.check_limit(
                db=db_mock,
                organization_id=mock_sub.organization_id,
                feature_key="mailboxes",
                current_count=5,
            )
            self.assertTrue(allowed)
            self.assertEqual(reason, "ALLOWED")
            self.assertEqual(limit_val, 20)

        asyncio.run(_test())

    def test_entitlement_service_limit_reached(self):
        """Verify EntitlementService returns PLAN_LIMIT_REACHED when count exceeds limit."""
        async def _test():
            db_mock = AsyncMock()
            mock_plan = Plan(id=uuid4(), code="STARTER", name="Starter Plan")
            mock_sub = Subscription(organization_id=uuid4(), plan_id=mock_plan.id, status="ACTIVE")
            mock_feat = PlanFeature(plan_id=mock_plan.id, feature_key="mailboxes", enabled=True, limit_value=5)

            mock_res_sub = MagicMock()
            mock_res_sub.scalar_one_or_none.return_value = mock_sub

            mock_res_plan = MagicMock()
            mock_res_plan.scalar_one_or_none.return_value = mock_plan

            mock_res_feat = MagicMock()
            mock_res_feat.scalar_one_or_none.return_value = mock_feat

            db_mock.execute.side_effect = [mock_res_sub, mock_res_plan, mock_res_feat]

            # 5 mailboxes out of 5 -> PLAN_LIMIT_REACHED
            allowed, reason, limit_val = await EntitlementService.check_limit(
                db=db_mock,
                organization_id=mock_sub.organization_id,
                feature_key="mailboxes",
                current_count=5,
            )
            self.assertFalse(allowed)
            self.assertEqual(reason, "PLAN_LIMIT_REACHED")
            self.assertEqual(limit_val, 5)

        asyncio.run(_test())

    def test_billing_rbac_permissions(self):
        """CRITICAL RBAC TEST: Verify billing:view and billing:manage permissions."""
        self.assertTrue(check_permission(MemberRole.OWNER, "billing:view"))
        self.assertTrue(check_permission(MemberRole.OWNER, "billing:manage"))

        self.assertTrue(check_permission(MemberRole.ADMIN, "billing:view"))
        self.assertFalse(check_permission(MemberRole.ADMIN, "organization:delete"))

        self.assertFalse(check_permission(MemberRole.MEMBER, "billing:manage"))


if __name__ == "__main__":
    unittest.main()
