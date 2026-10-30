"""Hybrid Lead Scoring Service — Deterministic Rule Matcher + Bounded AI Adjustment."""

from typing import Any, Dict, List, Optional, Tuple


class LeadScoringService:
    """Calculates deterministic base score (0-100) and applies bounded AI adjustments."""

    # Default Rule Weights (Sum = 100)
    JOB_TITLE_WEIGHT = 25
    INDUSTRY_WEIGHT = 20
    COMPANY_SIZE_WEIGHT = 15
    LOCATION_WEIGHT = 10
    SENIORITY_WEIGHT = 10
    KEYWORD_WEIGHT = 10
    DATA_COMPLETENESS_WEIGHT = 10

    @classmethod
    def calculate_base_score(
        cls,
        lead_data: Dict[str, Any],
        company_data: Optional[Dict[str, Any]] = None,
        icp_criteria: Optional[Dict[str, Any]] = None,
    ) -> Tuple[int, List[str], List[str], List[str]]:
        """
        Calculate deterministic base score (0-100).
        Returns: (base_score, matched_rules, missing_info, failed_rules)
        """
        company_data = company_data or {}
        icp_criteria = icp_criteria or {}

        base_score = 0
        matched_rules = []
        missing_info = []
        failed_rules = []

        # 1. Job Title Match (25 pts)
        job_title = (lead_data.get("job_title") or "").strip().lower()
        target_titles = [t.lower() for t in icp_criteria.get("target_job_titles", [])]
        if not job_title:
            missing_info.append("job_title")
        elif target_titles and any(t in job_title or job_title in t for t in target_titles):
            base_score += cls.JOB_TITLE_WEIGHT
            matched_rules.append(f"Job title match ({lead_data.get('job_title')})")
        elif target_titles:
            failed_rules.append(f"Job title non-match ({lead_data.get('job_title')})")
        else:
            # Default partial score if no explicit ICP criteria provided
            base_score += 15
            matched_rules.append("Has job title")

        # 2. Industry Match (20 pts)
        industry = (company_data.get("industry") or lead_data.get("industry") or "").strip().lower()
        target_industries = [i.lower() for i in icp_criteria.get("target_industries", [])]
        if not industry:
            missing_info.append("company_industry")
        elif target_industries and any(i in industry or industry in i for i in target_industries):
            base_score += cls.INDUSTRY_WEIGHT
            matched_rules.append(f"Industry match ({company_data.get('industry') or industry})")
        elif target_industries:
            failed_rules.append(f"Industry non-match ({industry})")
        else:
            base_score += 10
            matched_rules.append("Has industry info")

        # 3. Company Size Match (15 pts)
        company_size = (company_data.get("company_size") or "").strip().lower()
        target_sizes = [s.lower() for s in icp_criteria.get("target_company_sizes", [])]
        if not company_size:
            missing_info.append("company_size")
        elif target_sizes and any(s in company_size or company_size in s for s in target_sizes):
            base_score += cls.COMPANY_SIZE_WEIGHT
            matched_rules.append(f"Company size match ({company_size})")
        elif target_sizes:
            failed_rules.append(f"Company size non-match ({company_size})")
        else:
            base_score += 10
            matched_rules.append("Has company size info")

        # 4. Location Match (10 pts)
        location = (lead_data.get("country") or lead_data.get("location") or company_data.get("country") or "").strip().lower()
        target_locations = [l.lower() for l in icp_criteria.get("target_locations", [])]
        if not location:
            missing_info.append("location")
        elif target_locations and any(l in location or location in l for l in target_locations):
            base_score += cls.LOCATION_WEIGHT
            matched_rules.append(f"Location match ({location})")
        elif target_locations:
            failed_rules.append(f"Location non-match ({location})")
        else:
            base_score += 5
            matched_rules.append("Has location info")

        # 5. Seniority Match (10 pts)
        seniority = (lead_data.get("seniority") or "").strip().lower()
        target_seniorities = [s.lower() for s in icp_criteria.get("target_seniority", [])]
        if not seniority:
            # Infer from title if missing
            if any(term in job_title for term in ["ceo", "founder", "vp", "director", "head", "chief", "cro", "cmo"]):
                seniority = "executive"
        if target_seniorities and any(s in seniority or seniority in s for s in target_seniorities):
            base_score += cls.SENIORITY_WEIGHT
            matched_rules.append(f"Seniority match ({seniority})")
        elif seniority:
            base_score += 5
            matched_rules.append("Has seniority info")
        else:
            missing_info.append("seniority")

        # 6. Keyword Match (10 pts)
        keywords = [k.lower() for k in icp_criteria.get("keywords", [])]
        lead_text = f"{job_title} {industry} {company_data.get('description', '')}".lower()
        if keywords and any(k in lead_text for k in keywords):
            base_score += cls.KEYWORD_WEIGHT
            matched_rules.append("Keyword match")

        # 7. Data Completeness (10 pts)
        completeness_checks = [lead_data.get("email"), lead_data.get("first_name"), lead_data.get("job_title"), company_data.get("name")]
        present_count = sum(1 for item in completeness_checks if item)
        completeness_score = int((present_count / len(completeness_checks)) * cls.DATA_COMPLETENESS_WEIGHT)
        base_score += completeness_score
        matched_rules.append(f"Data completeness ({completeness_score}/{cls.DATA_COMPLETENESS_WEIGHT} pts)")

        # Ensure base score is bounded strictly [0, 100]
        final_base_score = max(0, min(100, base_score))
        return final_base_score, matched_rules, missing_info, failed_rules

    @classmethod
    def calculate_final_score(cls, base_score: int, ai_adjustment: int) -> int:
        """
        Calculate final hybrid score by adding bounded AI adjustment (-10 to +10).
        Guarantees final score remains in [0, 100].
        """
        bounded_adjustment = max(-10, min(10, ai_adjustment))
        return max(0, min(100, base_score + bounded_adjustment))

    @classmethod
    def get_fit_level_label(cls, score: int) -> str:
        """Return theme-consistent fit level label."""
        if score >= 85:
            return "EXCELLENT FIT"
        elif score >= 70:
            return "GOOD FIT"
        elif score >= 40:
            return "MEDIUM FIT"
        else:
            return "LOW FIT"
