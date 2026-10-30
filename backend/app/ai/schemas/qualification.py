"""Pydantic schemas for lead qualification and company intelligence outputs."""

from typing import List, Optional
from pydantic import BaseModel, Field


class LeadQualificationResult(BaseModel):
    """Structured result for lead qualification AI analysis."""

    qualified: bool = Field(..., description="Whether the lead is qualified based on ICP criteria")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence score between 0.0 and 1.0")
    ai_score_adjustment: int = Field(
        default=0,
        ge=-10,
        le=10,
        description="Bounded adjustment score between -10 and +10 to modify base deterministic score",
    )
    fit_summary: str = Field(..., description="Summary reasoning for fit assessment")
    positive_signals: List[str] = Field(default_factory=list, description="Key matching positive factors")
    negative_signals: List[str] = Field(default_factory=list, description="Potential concerns or mismatch factors")
    recommended_angle: str = Field(..., description="Recommended value angle or outreach messaging direction")
    missing_information: List[str] = Field(default_factory=list, description="Explicitly missing data fields")


class CompanyAnalysisResult(BaseModel):
    """Structured result for company intelligence AI analysis."""

    summary: str = Field(..., description="Objective summary of company operations")
    known_signals: List[str] = Field(default_factory=list, description="Verified facts from provided company data")
    inferences: List[str] = Field(default_factory=list, description="Explicitly labeled AI inferences / hypotheses")
    potential_needs: List[str] = Field(default_factory=list, description="Potential software or service needs")
    suggested_angles: List[str] = Field(default_factory=list, description="Suggested positioning angles")
