"""Pydantic schema for AI generated cold email draft."""

from typing import List, Optional
from pydantic import BaseModel, Field


class EmailDraftResult(BaseModel):
    """Structured AI generated cold email draft with safety flags."""

    subject: str = Field(..., description="Compelling, concise email subject line")
    body: str = Field(..., description="Full email message body template")
    cta: str = Field(..., description="Call to action sentence")
    personalization_used: List[str] = Field(
        default_factory=list,
        description="List of specific grounded data points incorporated in this draft",
    )
    confidence: float = Field(default=0.9, ge=0.0, le=1.0)
    warnings: List[str] = Field(
        default_factory=list,
        description="Any safety or missing data warnings for human reviewer",
    )
