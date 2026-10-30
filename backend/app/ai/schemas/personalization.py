"""Pydantic schema for lead personalization output."""

from typing import List, Optional
from pydantic import BaseModel, Field


class PersonalizationResult(BaseModel):
    """Structured personalization points and hook suggestions."""

    personalization_points: List[str] = Field(
        default_factory=list,
        description="Grounded personalization talking points based strictly on known lead/company facts",
    )
    recommended_angle: str = Field(..., description="Primary messaging angle for cold outreach")
    possible_openers: List[str] = Field(
        default_factory=list,
        description="2-3 professional, grounded email opener sentences",
    )
    cta_suggestions: List[str] = Field(
        default_factory=list,
        description="Low-friction call-to-action suggestions (e.g. 'Open to a quick chat?')",
    )
