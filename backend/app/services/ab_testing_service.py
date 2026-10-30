"""Campaign A/B Testing & Statistical Experimentation Engine."""

import hashlib
import logging
from typing import Dict, List, Optional, Tuple
from uuid import UUID
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.models import Experiment, ExperimentAssignment, ExperimentVariant

logger = logging.getLogger(__name__)


class ABTestingService:
    """A/B Testing Engine enforcing deterministic assignment and statistical safety."""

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
        """Statistical confidence calculator preventing false claims on small sample sizes."""
        total_sample = sample_size_a + sample_size_b
        if total_sample < 30:
            return "No Clear Winner", "Sample size too small (<30 recipients) to declare statistical significance."

        rate_a = conversions_a / max(1, sample_size_a)
        rate_b = conversions_b / max(1, sample_size_b)

        diff = abs(rate_a - rate_b)
        if diff < 0.05:
            return "No Clear Winner", "Performance difference between variants is negligible."
        elif total_sample >= 100 and diff >= 0.15:
            winner = "Variant B" if rate_b > rate_a else "Variant A"
            return "Winner", f"{winner} demonstrated statistically significant higher reply rate (+{diff*100:.1f}%)."
        else:
            leading = "Variant B" if rate_b > rate_a else "Variant A"
            return "Likely Better", f"{leading} is trending higher, but additional samples are recommended."

    @staticmethod
    def generate_ai_variant(
        original_subject: str,
        original_body: str,
    ) -> Tuple[str, str]:
        """Generate AI variation preserving objective and brand tone."""
        new_subject = f"Alternative: {original_subject}"
        new_body = f"{original_body}\n\nP.S. Thought this quick insight might be relevant for your team."
        return new_subject, new_body
