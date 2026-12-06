"""Intelligence Service — Lead & Company intelligence analysis orchestrator."""

import logging
from typing import Optional
from uuid import UUID
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.ai.prompts.company_analysis import COMPANY_ANALYSIS_PROMPT_V1
from app.ai.prompts.icp import ICP_GENERATION_PROMPT_V1
from app.ai.prompts.lead_qualification import LEAD_QUALIFICATION_PROMPT_V1
from app.ai.schemas.icp import ICPGenerationResult
from app.ai.schemas.qualification import CompanyAnalysisResult, LeadQualificationResult
from app.ai.services.ai_service import AIServiceManager
from app.ai.services.scoring_service import LeadScoringService
from app.models.models import Company, CompanyIntelligence, ICPProfile, Lead, LeadIntelligence

logger = logging.getLogger(__name__)


class IntelligenceService:
    """Orchestrates AI analysis for ICP generation, Lead qualification, and Company intelligence."""

    def __init__(self, ai_manager: Optional[AIServiceManager] = None):
        self.ai_manager = ai_manager or AIServiceManager()

    async def generate_icp_criteria(
        self,
        db: AsyncSession,
        workspace_id: UUID,
        user_description: str,
        user_id: Optional[UUID] = None,
    ) -> ICPGenerationResult:
        """Generate structured ICP targeting criteria from natural language description."""
        prompt = ICP_GENERATION_PROMPT_V1.format(description=user_description)
        result = await self.ai_manager.execute_task(
            db=db,
            workspace_id=workspace_id,
            task_type="ICP_GENERATION",
            prompt=prompt,
            response_schema=ICPGenerationResult,
            system_prompt="You are an expert B2B ICP builder. Return valid JSON strictly matching the schema.",
            user_id=user_id,
            prompt_version="ICP_GENERATION_V1",
            input_data={"description": user_description},
        )
        return result

    async def analyze_lead(
        self,
        db: AsyncSession,
        workspace_id: UUID,
        lead_id: UUID,
        icp_id: Optional[UUID] = None,
        user_id: Optional[UUID] = None,
    ) -> LeadIntelligence:
        """Run hybrid scoring and qualitative qualification for a lead."""
        # 1. Fetch Lead & Company
        stmt = select(Lead).where(Lead.id == lead_id, Lead.workspace_id == workspace_id)
        res = await db.execute(stmt)
        lead = res.scalar_one_or_none()
        if not lead:
            raise ValueError("Lead not found or tenant mismatch")

        company = None
        if lead.company_id:
            c_stmt = select(Company).where(Company.id == lead.company_id, Company.workspace_id == workspace_id)
            c_res = await db.execute(c_stmt)
            company = c_res.scalar_one_or_none()

        # 2. Fetch or select ICP
        icp_criteria = {}
        target_icp = None
        if icp_id:
            icp_stmt = select(ICPProfile).where(ICPProfile.id == icp_id, ICPProfile.workspace_id == workspace_id)
            icp_res = await db.execute(icp_stmt)
            target_icp = icp_res.scalar_one_or_none()
        else:
            # Default to first active ICP
            def_icp = select(ICPProfile).where(ICPProfile.workspace_id == workspace_id, ICPProfile.status == "ACTIVE")
            def_res = await db.execute(def_icp)
            target_icp = def_res.scalars().first()

        if target_icp:
            icp_criteria = {
                "target_job_titles": target_icp.target_job_titles or [],
                "target_industries": target_icp.target_industries or [],
                "target_company_sizes": target_icp.target_company_sizes or [],
                "target_locations": target_icp.target_locations or [],
                "target_seniority": target_icp.target_seniority or [],
                "keywords": target_icp.keywords or [],
            }

        lead_data = {
            "job_title": lead.job_title,
            "department": lead.department,
            "seniority": lead.seniority,
            "email": lead.email,
            "country": lead.country,
            "location": lead.location,
            "first_name": lead.first_name,
        }
        company_data = {
            "name": company.name if company else lead.company_name,
            "industry": company.industry if company else None,
            "company_size": company.company_size if company else None,
            "country": company.country if company else None,
            "description": company.description if company else None,
        }

        # 3. Calculate Deterministic Base Score
        base_score, matched_rules, missing_info, failed_rules = LeadScoringService.calculate_base_score(
            lead_data=lead_data, company_data=company_data, icp_criteria=icp_criteria
        )

        # 4. Invoke AI for Qualitative Analysis & Bounded Score Adjustment
        prompt = LEAD_QUALIFICATION_PROMPT_V1.format(
            icp_data=str(icp_criteria),
            lead_name=lead.full_name or f"{lead.first_name or ''} {lead.last_name or ''}".strip(),
            job_title=lead.job_title or "Unknown",
            department=lead.department or "Unknown",
            seniority=lead.seniority or "Unknown",
            email=lead.email or "Unknown",
            location=lead.location or lead.country or "Unknown",
            company_name=company.name if company else (lead.company_name or "Unknown"),
            industry=company.industry if company else "Unknown",
            company_size=company.company_size if company else "Unknown",
            website=company.website if company else "Unknown",
            company_description=company.description if company else "Unknown",
            base_score=base_score,
            matched_rules=str(matched_rules),
            missing_info=str(missing_info),
        )

        ai_qual: LeadQualificationResult = await self.ai_manager.execute_task(
            db=db,
            workspace_id=workspace_id,
            task_type="LEAD_QUALIFICATION",
            prompt=prompt,
            response_schema=LeadQualificationResult,
            system_prompt="You are a lead qualification system. Return strictly validated JSON.",
            entity_type="lead",
            entity_id=lead_id,
            user_id=user_id,
            prompt_version="LEAD_QUALIFICATION_V1",
            input_data={"lead_id": str(lead_id), "icp_id": str(target_icp.id) if target_icp else None},
        )

        # 5. Compute Final Bounded Score
        final_score = LeadScoringService.calculate_final_score(base_score, ai_qual.ai_score_adjustment)

        # Update lead object score
        lead.ai_score = final_score
        lead.status = "QUALIFIED" if ai_qual.qualified else lead.status

        # 6. Save/Update LeadIntelligence record
        existing_intel = await db.execute(
            select(LeadIntelligence).where(LeadIntelligence.lead_id == lead_id, LeadIntelligence.workspace_id == workspace_id)
        )
        intel = existing_intel.scalar_one_or_none()
        was_qualified = bool(intel.qualified) if intel else False

        if not intel:
            intel = LeadIntelligence(
                workspace_id=workspace_id,
                lead_id=lead_id,
                icp_id=target_icp.id if target_icp else None,
            )
            db.add(intel)

        intel.base_score = base_score
        intel.ai_adjustment = ai_qual.ai_score_adjustment
        intel.final_score = final_score
        intel.qualified = ai_qual.qualified
        intel.confidence = ai_qual.confidence
        intel.fit_summary = ai_qual.fit_summary
        intel.positive_signals = ai_qual.positive_signals
        intel.negative_signals = ai_qual.negative_signals
        intel.recommended_angle = ai_qual.recommended_angle
        intel.missing_information = list(set(missing_info + ai_qual.missing_information))
        intel.model = self.ai_manager.settings.ollama_model
        intel.prompt_version = "LEAD_QUALIFICATION_V1"

        await db.commit()
        await db.refresh(intel)

        # Fire LEAD_QUALIFIED automations only on the transition to qualified
        if intel.qualified and not was_qualified:
            from app.services.event_bus import EventBusService
            await EventBusService.publish_safely(
                db=db,
                workspace_id=workspace_id,
                event_type="LEAD_QUALIFIED",
                entity_type="LEAD",
                entity_id=lead_id,
                payload={"lead_id": str(lead_id), "score": final_score, "ai_score": final_score},
                idempotency_key=f"LEAD_QUALIFIED:{lead_id}",
            )
        return intel

    async def analyze_company(
        self,
        db: AsyncSession,
        workspace_id: UUID,
        company_id: UUID,
        user_id: Optional[UUID] = None,
    ) -> CompanyIntelligence:
        """Generate company intelligence separating known signals from AI inferences."""
        stmt = select(Company).where(Company.id == company_id, Company.workspace_id == workspace_id)
        res = await db.execute(stmt)
        company = res.scalar_one_or_none()
        if not company:
            raise ValueError("Company not found")

        prompt = COMPANY_ANALYSIS_PROMPT_V1.format(
            name=company.name,
            website=company.website or company.domain or "Unknown",
            industry=company.industry or "Unknown",
            company_size=company.company_size or "Unknown",
            location=company.location or company.country or "Unknown",
            description=company.description or "No description provided",
            leads_count=len(company.leads) if company.leads else 0,
        )

        analysis: CompanyAnalysisResult = await self.ai_manager.execute_task(
            db=db,
            workspace_id=workspace_id,
            task_type="COMPANY_ANALYSIS",
            prompt=prompt,
            response_schema=CompanyAnalysisResult,
            system_prompt="You are a company intelligence analyst. You MUST separate known signals from inferences.",
            entity_type="company",
            entity_id=company_id,
            user_id=user_id,
            prompt_version="COMPANY_ANALYSIS_V1",
            input_data={"company_id": str(company_id)},
        )

        existing = await db.execute(
            select(CompanyIntelligence).where(CompanyIntelligence.company_id == company_id, CompanyIntelligence.workspace_id == workspace_id)
        )
        c_intel = existing.scalar_one_or_none()

        if not c_intel:
            c_intel = CompanyIntelligence(workspace_id=workspace_id, company_id=company_id)
            db.add(c_intel)

        c_intel.summary = analysis.summary
        c_intel.known_signals = analysis.known_signals
        c_intel.inferences = analysis.inferences
        c_intel.potential_needs = analysis.potential_needs
        c_intel.suggested_angles = analysis.suggested_angles
        c_intel.model = self.ai_manager.settings.ollama_model
        c_intel.prompt_version = "COMPANY_ANALYSIS_V1"

        await db.commit()
        await db.refresh(c_intel)
        return c_intel
