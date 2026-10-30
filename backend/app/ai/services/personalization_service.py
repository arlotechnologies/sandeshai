"""Personalization & Email Draft Service — Personalization hooks and editable copy generation."""

import logging
from typing import Optional
from uuid import UUID
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.ai.prompts.email_draft import EMAIL_DRAFT_PROMPT_V1
from app.ai.prompts.personalization import PERSONALIZATION_PROMPT_V1
from app.ai.schemas.email import EmailDraftResult
from app.ai.schemas.personalization import PersonalizationResult
from app.ai.services.ai_service import AIServiceManager
from app.models.models import Company, Lead, LeadIntelligence, WorkspaceOffering

logger = logging.getLogger(__name__)


class PersonalizationService:
    """Generates grounded personalization angles and cold outreach drafts using workspace offering context."""

    def __init__(self, ai_manager: Optional[AIServiceManager] = None):
        self.ai_manager = ai_manager or AIServiceManager()

    async def generate_personalization(
        self,
        db: AsyncSession,
        workspace_id: UUID,
        lead_id: UUID,
        user_id: Optional[UUID] = None,
    ) -> PersonalizationResult:
        """Generate personalization talking points grounded strictly in known workspace data."""
        # 1. Fetch Lead, Company, Offering, and Intelligence
        lead_stmt = select(Lead).where(Lead.id == lead_id, Lead.workspace_id == workspace_id)
        lead_res = await db.execute(lead_stmt)
        lead = lead_res.scalar_one_or_none()
        if not lead:
            raise ValueError("Lead not found")

        company = None
        if lead.company_id:
            c_res = await db.execute(select(Company).where(Company.id == lead.company_id))
            company = c_res.scalar_one_or_none()

        offering_res = await db.execute(
            select(WorkspaceOffering).where(WorkspaceOffering.workspace_id == workspace_id)
        )
        offering = offering_res.scalar_one_or_none()

        intel_res = await db.execute(
            select(LeadIntelligence).where(LeadIntelligence.lead_id == lead_id)
        )
        intel = intel_res.scalar_one_or_none()

        prompt = PERSONALIZATION_PROMPT_V1.format(
            offering_name=offering.name if offering else "Sales Outreach Platform",
            value_prop=offering.value_proposition if offering else "Generate pipeline through personalized outreach",
            key_benefits=str(offering.key_benefits if offering else ["Save time", "Higher reply rates"]),
            lead_name=lead.full_name or f"{lead.first_name or ''} {lead.last_name or ''}".strip(),
            job_title=lead.job_title or "Decision Maker",
            seniority=lead.seniority or "Executive",
            location=lead.location or lead.country or "Global",
            company_name=company.name if company else (lead.company_name or "Target Account"),
            industry=company.industry if company else "Technology",
            company_size=company.company_size if company else "Mid-Market",
            intelligence_summary=intel.fit_summary if intel else "Qualified target prospect",
        )

        result: PersonalizationResult = await self.ai_manager.execute_task(
            db=db,
            workspace_id=workspace_id,
            task_type="PERSONALIZATION",
            prompt=prompt,
            response_schema=PersonalizationResult,
            system_prompt="Generate grounded personalization points. Do NOT invent fake relationships or referrals.",
            entity_type="lead",
            entity_id=lead_id,
            user_id=user_id,
            prompt_version="PERSONALIZATION_V1",
            input_data={"lead_id": str(lead_id)},
        )
        return result

    async def generate_email_draft(
        self,
        db: AsyncSession,
        workspace_id: UUID,
        lead_id: UUID,
        tone: str = "Professional",
        objective: str = "Book a brief discovery conversation",
        desired_cta: str = "Open to a quick chat next week?",
        length: str = "Concise (under 120 words)",
        user_id: Optional[UUID] = None,
    ) -> EmailDraftResult:
        """Generate editable cold email draft with safety checks prohibiting fake referrals or interactions."""
        lead_res = await db.execute(select(Lead).where(Lead.id == lead_id, Lead.workspace_id == workspace_id))
        lead = lead_res.scalar_one_or_none()
        if not lead:
            raise ValueError("Lead not found")

        company = None
        if lead.company_id:
            c_res = await db.execute(select(Company).where(Company.id == lead.company_id))
            company = c_res.scalar_one_or_none()

        offering_res = await db.execute(
            select(WorkspaceOffering).where(WorkspaceOffering.workspace_id == workspace_id)
        )
        offering = offering_res.scalar_one_or_none()

        prompt = EMAIL_DRAFT_PROMPT_V1.format(
            lead_name=lead.full_name or lead.first_name or "Prospect",
            job_title=lead.job_title or "Leader",
            company_name=company.name if company else (lead.company_name or "your team"),
            industry=company.industry if company else "your sector",
            offering_name=offering.name if offering else "Growth Platform",
            value_prop=offering.value_proposition if offering else "Scalable B2B lead generation",
            key_benefits=str(offering.key_benefits if offering else ["Increased response rate"]),
            tone=tone,
            objective=objective,
            desired_cta=desired_cta,
            length=length,
        )

        result: EmailDraftResult = await self.ai_manager.execute_task(
            db=db,
            workspace_id=workspace_id,
            task_type="EMAIL_DRAFT",
            prompt=prompt,
            response_schema=EmailDraftResult,
            system_prompt="You are a cold email copywriter. Do NOT invent fake previous interactions or referrals.",
            entity_type="lead",
            entity_id=lead_id,
            user_id=user_id,
            prompt_version="EMAIL_DRAFT_V1",
            input_data={"lead_id": str(lead_id), "tone": tone},
        )
        return result
