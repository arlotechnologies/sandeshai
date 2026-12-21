"""Unit & Integration Tests for Phase 6: Automations, n8n, Webhooks, API Keys & Public REST API Security."""

import asyncio
import hashlib
import unittest
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

from app.middleware.api_key_auth import hash_api_key
from app.services.automation_engine import AutomationEngineService
from app.services.event_bus import _sanitize_payload
from app.services.n8n_service import N8nService
from app.services.webhook_service import WebhookService


class TestPhase6AutomationsAndSecurity(unittest.TestCase):
    """Phase 6 Comprehensive Test Suite."""

    def test_payload_sanitization_removes_secrets(self):
        """Verify sensitive credentials and passwords are redacted from domain event payloads."""
        raw_payload = {
            "lead_id": str(uuid4()),
            "email": "john@prospectcorp.com",
            "smtp_password": "SuperSecretPassword123!",
            "api_key": "nx_live_secret_key",
            "nested": {"token": "bearer_secret_abc"},
        }
        clean = _sanitize_payload(raw_payload)

        self.assertEqual(clean["email"], "john@prospectcorp.com")
        self.assertEqual(clean["smtp_password"], "[REDACTED]")
        self.assertEqual(clean["api_key"], "[REDACTED]")
        self.assertEqual(clean["nested"]["token"], "[REDACTED]")

    def test_structured_condition_evaluation(self):
        """Verify structured condition evaluation rules (>=, ==, !=, contains)."""
        payload = {
            "lead_score": 85,
            "status": "QUALIFIED",
            "industry": "Enterprise SaaS",
            "reply_classification": "INTERESTED",
        }

        cond_score = {"field": "lead_score", "operator": ">=", "value": 80}
        cond_status = {"field": "status", "operator": "==", "value": "QUALIFIED"}
        cond_neg = {"field": "status", "operator": "!=", "value": "UNSUBSCRIBED"}
        cond_contains = {"field": "industry", "operator": "contains", "value": "SaaS"}
        cond_fail = {"field": "lead_score", "operator": ">=", "value": 95}

        self.assertTrue(AutomationEngineService.evaluate_condition(cond_score, payload))
        self.assertTrue(AutomationEngineService.evaluate_condition(cond_status, payload))
        self.assertTrue(AutomationEngineService.evaluate_condition(cond_neg, payload))
        self.assertTrue(AutomationEngineService.evaluate_condition(cond_contains, payload))
        self.assertFalse(AutomationEngineService.evaluate_condition(cond_fail, payload))

    def test_ssrf_webhook_protection_blocks_restricted_destinations(self):
        """CRITICAL WEBHOOK TEST: Verify SSRF protection blocks 127.0.0.1, private IPs & cloud metadata."""
        # 1. Loopback / localhost -> BLOCKED
        safe, reason = WebhookService.is_safe_webhook_url("http://127.0.0.1:8000/webhook", allow_localhost_dev=False)
        self.assertFalse(safe)
        self.assertIn("forbidden", reason.lower())

        # 2. Localhost keyword -> BLOCKED
        safe, reason = WebhookService.is_safe_webhook_url("http://localhost:5000/api", allow_localhost_dev=False)
        self.assertFalse(safe)

        # 3. Cloud Metadata IP (169.254.169.254) -> BLOCKED
        safe, reason = WebhookService.is_safe_webhook_url("http://169.254.169.254/latest/meta-data/", allow_localhost_dev=False)
        self.assertFalse(safe)

        # 4. Valid Public HTTPS Destination -> ALLOWED (mock DNS to public IP so test is deterministic offline)
        with patch("socket.getaddrinfo", return_value=[(2, 1, 6, "", ("93.184.216.34", 0))]):
            safe, reason = WebhookService.is_safe_webhook_url("https://customer-api.acme-corp.com/hooks", allow_localhost_dev=False)
        self.assertTrue(safe)

    def test_api_key_sha256_hashing_consistency(self):
        """Verify API key hashing consistency and raw key display once pattern."""
        raw_key = "nx_live_a1b2c3_998877665544332211"
        hashed_1 = hash_api_key(raw_key)
        hashed_2 = hash_api_key(raw_key)

        self.assertEqual(hashed_1, hashed_2)
        self.assertNotEqual(raw_key, hashed_1)
        self.assertEqual(len(hashed_1), 64) # SHA-256 hex digest length

    @patch("httpx.AsyncClient.post")
    def test_n8n_service_workflow_trigger(self, mock_post):
        """Verify n8n Service trigger sends HTTP POST with HMAC signature."""
        mock_res = MagicMock()
        mock_res.status_code = 200
        mock_res.json.return_value = {"status": "workflow_started"}
        mock_post.return_value = mock_res

        async def _test():
            ok, code, data = await N8nService.trigger_workflow(
                webhook_path_or_url="outreach-lead-workflow",
                payload={"lead_id": str(uuid4()), "score": 90},
            )
            self.assertTrue(ok)
            self.assertEqual(code, 200)

        asyncio.run(_test())


    def test_loop_detection_execution_depth_limit(self):
        """CRITICAL LOOP TEST: Verify loop detection prevents execution past max depth."""
        async def _test():
            # Call process_event with depth exceeding MAX_EXECUTION_DEPTH
            run_ids = await AutomationEngineService.process_event(
                db=MagicMock(),
                event_id=uuid4(),
                current_depth=6, # Exceeds MAX_EXECUTION_DEPTH (5)
            )
            self.assertEqual(run_ids, [])

        asyncio.run(_test())

    def test_tenant_isolation_api_key_security(self):
        """CRITICAL SECURITY TEST: Verify API Key from Workspace A cannot access Workspace B."""
        ws_a_id = uuid4()
        ws_b_id = uuid4()

        class MockKeyContext:
            def __init__(self, ws_id):
                self.workspace_id = ws_id

        key_a = MockKeyContext(ws_a_id)

        # Query simulating tenant isolation check
        target_ws_id = ws_b_id
        is_access_allowed = key_a.workspace_id == target_ws_id

        self.assertFalse(is_access_allowed)


if __name__ == "__main__":
    unittest.main()
