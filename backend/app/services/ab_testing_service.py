"""Campaign A/B Testing & Statistical Experimentation Engine."""

import hashlib
import json
import logging
import math
from typing import List, Tuple
from uuid import UUID
from app.ai.provider import AIProviderFactory
from app.models.models import ExperimentVariant

logger = logging.getLogger(__name__)


class ABTestingService:
    """A/B Testing Engine enforcing deterministic assignment and two-proportion Z-test significance."""

    @staticmethod
    def assign_lead_to_variant(
        campaign_lead_id: UUID,
        experiment_id: UUID,
        variants: List[ExperimentVariant],
    ) -> ExperimentVariant:
        """Deterministic variant assignment based on stable hash seed (prevents reassignment on retries)."""
        if not variants:
            raise ValueError("No variants defined for experiment")

        seed_str = f"{str(campaign_lead_id)}:{str(experiment_id)}"
        hash_val = int(hashlib.md5(seed_str.encode("utf-8")).hexdigest(), 16)
        index = hash_val % len(variants)
        return variants[index]

    @staticmethod
    def calculate_statistical_confidence(
        sample_size_a: int,
        conversions_a: int,
        sample_size_b: int,
        conversions_b: int,
    ) -> Tuple[str, str]:
        """Two-proportion Z-test significance calculator preventing false claims on small sample sizes."""
        total_sample = sample_size_a + sample_size_b
        if total_sample < 30 or sample_size_a < 10 or sample_size_b < 10:
            return "No Clear Winner", "Sample size too small (<30 total or <10 per variant) to declare statistical significance."

        p_a = conversions_a / sample_size_a
        p_b = conversions_b / sample_size_b
        p_pool = (conversions_a + conversions_b) / total_sample
        se = math.sqrt(max(p_pool * (1.0 - p_pool) * (1.0 / sample_size_a + 1.0 / sample_size_b), 0.0))
        if se == 0:
            return "No Clear Winner", "Conversion rates are identical across variants."

        z = abs(p_b - p_a) / se
        p_value = math.erfc(z / math.sqrt(2.0))
        conf = (1.0 - p_value) * 100.0
        leader = "Variant B" if p_b > p_a else "Variant A"
        diff_pp = abs(p_b - p_a) * 100.0

        if p_value < 0.05:
            return "Winner", f"{leader} leads by +{diff_pp:.1f}pp ({conf:.1f}% confidence, z={z:.2f}, p={p_value:.3f})."
        if p_value < 0.20:
            return "Likely Better", f"{leader} is trending ahead by +{diff_pp:.1f}pp ({conf:.1f}% confidence, z={z:.2f})."
        return "No Clear Winner", f"Difference of {diff_pp:.1f}pp is not statistically significant yet ({conf:.1f}% confidence, z={z:.2f})."

    @staticmethod
    def generate_ai_variant(
        original_subject: str,
        original_body: str,
    ) -> Tuple[str, str]:
        """Deterministic fallback variant generator preserving objective and brand tone."""
        new_subject = f"Alternative: {original_subject}"
        new_body = f"{original_body}\n\nP.S. Happy to share a 2-minute example tailored to {{{{company}}}} if helpful."
        return new_subject, new_body

    @classmethod
    async def generate_ai_variant_async(
        cls,
        original_subject: str,
        original_body: str,
    ) -> Tuple[str, str, str]:
        """Generate an alternative email variant via Groq, falling back cleanly if unavailable."""
        provider = AIProviderFactory.get_provider()
        if provider.is_configured():
            prompt = (
                "Create a distinct, high-converting Variant B for this B2B cold email A/B test. "
                "Keep any {{placeholder}} tokens intact and change the hook/angle.\n"
                f"Subject A: {original_subject}\nBody A:\n{original_body}\n\n"
                'Return strict JSON: {"subject_template": "...", "body_template": "..."}'
            )
            try:
                raw = await provider.generate_text(prompt=prompt, system_prompt="Return only valid JSON.")
                cleaned = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
                data = json.loads(cleaned)
                if data.get("subject_template") and data.get("body_template"):
                    return data["subject_template"], data["body_template"], "groq"
            except Exception as exc:
                logger.warning(f"Groq A/B variant fallback: {exc}")
        sub, bdy = cls.generate_ai_variant(original_subject, original_body)
        return sub, bdy, "fallback"
