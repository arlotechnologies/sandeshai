"""Unit tests for Hybrid Lead Scoring & AI Safety Controls using standard unittest."""

import unittest
from app.ai.services.scoring_service import LeadScoringService


class TestLeadScoringService(unittest.TestCase):
    """Test deterministic scoring, bounded adjustments, and fit level labels."""

    def test_deterministic_base_score_matching(self):
        """Verify deterministic scoring rule matches and bounds."""
        lead_data = {
            "job_title": "VP of Growth & Sales",
            "industry": "B2B SaaS",
            "country": "United States",
            "seniority": "executive",
            "email": "alex@acme.com",
            "first_name": "Alex",
        }
        company_data = {
            "name": "Acme SaaS Inc",
            "industry": "Software / B2B SaaS",
            "company_size": "51-200 employees",
            "country": "United States",
            "description": "B2B conversion optimization software",
        }
        icp_criteria = {
            "target_job_titles": ["VP of Growth", "Head of Sales"],
            "target_industries": ["SaaS", "Software"],
            "target_company_sizes": ["51-200"],
            "target_locations": ["United States"],
            "target_seniority": ["executive", "vp"],
            "keywords": ["conversion", "b2b"],
        }

        base_score, matched_rules, missing_info, failed_rules = LeadScoringService.calculate_base_score(
            lead_data=lead_data, company_data=company_data, icp_criteria=icp_criteria
        )

        self.assertGreaterEqual(base_score, 80)
        self.assertTrue(0 <= base_score <= 100)
        self.assertGreaterEqual(len(matched_rules), 4)
        self.assertEqual(len(missing_info), 0)

    def test_bounded_ai_adjustment(self):
        """Verify AI score adjustment is strictly bounded to [-10, +10] and final score in [0, 100]."""
        base_score = 95

        # Test extreme positive adjustment (+25 -> bounded to +10)
        final_high = LeadScoringService.calculate_final_score(base_score, ai_adjustment=25)
        self.assertEqual(final_high, 100)  # Hard capped at 100

        # Test extreme negative adjustment (-50 -> bounded to -10)
        final_low = LeadScoringService.calculate_final_score(base_score, ai_adjustment=-50)
        self.assertEqual(final_low, 85)  # 95 - 10 = 85

        # Low base score check
        low_base = 5
        final_zero = LeadScoringService.calculate_final_score(low_base, ai_adjustment=-20)
        self.assertEqual(final_zero, 0)  # Hard floor at 0

    def test_missing_information_detection(self):
        """Verify missing fields are explicitly flagged without hallucinating values."""
        lead_data = {"first_name": "John"}  # Missing title, email, location, etc.
        company_data = {}

        base_score, matched_rules, missing_info, failed_rules = LeadScoringService.calculate_base_score(
            lead_data=lead_data, company_data=company_data, icp_criteria={}
        )

        self.assertIn("job_title", missing_info)
        self.assertIn("company_industry", missing_info)
        self.assertIn("company_size", missing_info)
        self.assertIn("location", missing_info)

    def test_fit_level_labels(self):
        """Verify fit level label thresholds."""
        self.assertEqual(LeadScoringService.get_fit_level_label(90), "EXCELLENT FIT")
        self.assertEqual(LeadScoringService.get_fit_level_label(75), "GOOD FIT")
        self.assertEqual(LeadScoringService.get_fit_level_label(50), "MEDIUM FIT")
        self.assertEqual(LeadScoringService.get_fit_level_label(20), "LOW FIT")


if __name__ == "__main__":
    unittest.main()
