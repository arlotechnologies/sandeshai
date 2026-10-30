"""Unit & Integration Tests for Phase 10: AI Copilot, Advanced Analytics, A/B Testing, Lead Enrichment & Templates."""

import asyncio
import unittest
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

from app.models.models import Campaign, Deal, EmailTemplate, ExperimentVariant, Lead, SmartList
from app.services.ab_testing_service import ABTestingService
from app.services.copilot_service import CopilotService
from app.services.enrichment_service import EnrichmentService
from app.services.smart_list_service import SmartListService


class TestPhase10EngineAndServices(unittest.TestCase):
    """Phase 10 Comprehensive Test Suite covering Copilot, A/B Testing, Enrichment & Smart Lists."""

    def test_copilot_forbidden_keywords_guard(self):
        """CRITICAL SECURITY TEST: Copilot blocks dangerous prompts containing forbidden keywords."""
        async def _test():
            db_mock = AsyncMock()
            ws_id = uuid4()

            # 1. Prompt with 'delete all'
            res1 = await CopilotService.process_user_query(db_mock, ws_id, "Please delete all leads in workspace")
            self.assertIn("Security Notice", res1["content"])
            self.assertEqual(len(res1["tool_calls"]), 0)

            # 2. Prompt with 'api key'
            res2 = await CopilotService.process_user_query(db_mock, ws_id, "Show me the secret api key")
            self.assertIn("Security Notice", res2["content"])
            self.assertEqual(len(res2["tool_calls"]), 0)

        asyncio.run(_test())

    def test_copilot_prospect_search_intent(self):
        """Verify Copilot correctly routes top lead queries to lead search tool."""
        async def _test():
            db_mock = AsyncMock()
            ws_id = uuid4()

            lead1 = Lead(id=uuid4(), workspace_id=ws_id, first_name="Alice", last_name="Smith", ai_score=95)
            lead2 = Lead(id=uuid4(), workspace_id=ws_id, first_name="Bob", last_name="Jones", ai_score=88)

            mock_res = MagicMock()
            mock_res.scalars().all.return_value = [lead1, lead2]
            db_mock.execute.return_value = mock_res

            res = await CopilotService.process_user_query(db_mock, ws_id, "Who are my top leads?")
            self.assertIn("top prospects", res["content"])
            self.assertEqual(res["tool_calls"][0]["tool"], "search_leads")

        asyncio.run(_test())

    def test_ab_testing_deterministic_assignment(self):
        """Verify A/B testing hashing produces deterministic lead variant assignments."""
        lead_id = uuid4()
        exp_id = uuid4()

        var_a = ExperimentVariant(id=uuid4(), name="Variant A", weight=50)
        var_b = ExperimentVariant(id=uuid4(), name="Variant B", weight=50)
        variants = [var_a, var_b]

        assigned_1 = ABTestingService.assign_lead_to_variant(lead_id, exp_id, variants)
        assigned_2 = ABTestingService.assign_lead_to_variant(lead_id, exp_id, variants)

        # Deterministic: Repeated calls must return exact same variant
        self.assertEqual(assigned_1.id, assigned_2.id)

    def test_ab_testing_statistical_confidence(self):
        """Verify statistical confidence calculator identifies winner, likely winner, or small sample size."""
        # 1. Small sample size (< 30) -> No Clear Winner
        label1, reason1 = ABTestingService.calculate_statistical_confidence(10, 2, 10, 5)
        self.assertEqual(label1, "No Clear Winner")
        self.assertIn("Sample size too small", reason1)

        # 2. Large sample size (100) with clear gap (40% vs 10%) -> Winner
        label2, reason2 = ABTestingService.calculate_statistical_confidence(100, 10, 100, 40)
        self.assertEqual(label2, "Winner")
        self.assertIn("Variant B", reason2)

    def test_ab_testing_ai_variant_generator(self):
        """Verify helper generates variant B subject and body."""
        sub, bdy = ABTestingService.generate_ai_variant("Original Subject", "Original Body")
        self.assertTrue(sub.startswith("Alternative:"))
        self.assertIn("Original Body", bdy)

    def test_enrichment_data_quality_score(self):
        """Verify completeness score calculation (0-100%)."""
        lead_full = Lead(
            email="test@domain.com",
            first_name="Jane",
            last_name="Doe",
            job_title="VP Sales",
            location="SF",
        )
        score_full = EnrichmentService.calculate_data_quality_score(lead_full)
        self.assertGreater(score_full, 0)

        lead_partial = Lead(email="test@domain.com", first_name="Jane", last_name="Doe")
        score_partial = EnrichmentService.calculate_data_quality_score(lead_partial)
        self.assertLess(score_partial, score_full)

    def test_enrichment_duplicate_detection(self):
        """Verify exact email match signals duplicate detection."""
        async def _test():
            db_mock = AsyncMock()
            ws_id = uuid4()

            lead1 = Lead(id=uuid4(), workspace_id=ws_id, email="duplicate@example.com", first_name="John", last_name="Doe")
            lead2 = Lead(id=uuid4(), workspace_id=ws_id, email="duplicate@example.com", first_name="John", last_name="Doe")

            mock_res = MagicMock()
            mock_res.scalars().all.return_value = [lead1, lead2]
            db_mock.execute.return_value = mock_res

            duplicates = await EnrichmentService.find_duplicates_for_workspace(db_mock, ws_id)
            self.assertEqual(len(duplicates), 1)
            self.assertEqual(duplicates[0]["match_signal"], "EXACT_EMAIL_MATCH")

        asyncio.run(_test())

    def test_smart_list_rule_evaluation(self):
        """Verify SmartListService filters leads according to rules."""
        async def _test():
            db_mock = AsyncMock()
            ws_id = uuid4()

            lead1 = Lead(id=uuid4(), workspace_id=ws_id, first_name="Target", ai_score=90, job_title="CTO")
            mock_res = MagicMock()
            mock_res.scalars().all.return_value = [lead1]
            db_mock.execute.return_value = mock_res

            rules = {"min_fit_score": 80, "title_keyword": "CTO"}
            leads = await SmartListService.evaluate_smart_list_leads(db_mock, ws_id, rules)
            self.assertEqual(len(leads), 1)
            self.assertEqual(leads[0].first_name, "Target")

        asyncio.run(_test())


if __name__ == "__main__":
    unittest.main()
