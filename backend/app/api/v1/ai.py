"""AI Engine Health & Workspace Insights API Endpoints."""

from uuid import UUID
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.ai.providers.groq import GroqProvider
from app.database import get_db
from app.middleware.tenant import get_current_user_from_header, verify_workspace_access
from app.models.models import AIGeneration, ICPProfile, Lead, LeadIntelligence, User
from app.schemas.schemas import AIHealthResponse

router = APIRouter(prefix="/ai", tags=["AI Engine"])


@router.get("/health", response_model=AIHealthResponse)
async def get_ai_health():
    """Get AI provider health status and available models (non-sensitive info)."""
    provider = GroqProvider()
    health = await provider.health_check()
    return AIHealthResponse(**health)


@router.get("/insights")
async def get_ai_insights(
    workspace_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Retrieve workspace AI fit score distribution, top prospects, and missing data insights."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)
    # 1. Fit Distribution
    stmt = (
        select(LeadIntelligence.final_score)
        .where(LeadIntelligence.workspace_id == workspace_id)
    )
    res = await db.execute(stmt)
    scores = res.scalars().all()

    fit_distribution = {
        "excellent_fit": sum(1 for s in scores if s >= 85),
        "good_fit": sum(1 for s in scores if 70 <= s < 85),
        "medium_fit": sum(1 for s in scores if 40 <= s < 70),
        "low_fit": sum(1 for s in scores if s < 40),
        "total_analyzed": len(scores),
    }

    # 2. Top High-Intent Leads
    top_stmt = (
        select(Lead, LeadIntelligence)
        .join(LeadIntelligence, Lead.id == LeadIntelligence.lead_id)
        .where(Lead.workspace_id == workspace_id)
        .order_by(LeadIntelligence.final_score.desc())
        .limit(5)
    )
    top_res = await db.execute(top_stmt)
    top_prospects = []
    for lead_obj, intel_obj in top_res.all():
        top_prospects.append({
            "id": str(lead_obj.id),
            "name": lead_obj.full_name or lead_obj.first_name,
            "job_title": lead_obj.job_title,
            "company_name": lead_obj.company_name,
            "final_score": intel_obj.final_score,
            "recommended_angle": intel_obj.recommended_angle,
        })

    # 3. Active ICP Count
    icp_count_stmt = select(func.count(ICPProfile.id)).where(
        ICPProfile.workspace_id == workspace_id, ICPProfile.status == "ACTIVE"
    )
    icp_count = (await db.execute(icp_count_stmt)).scalar() or 0

    # 4. Recent AI Generations Count
    gen_count_stmt = select(func.count(AIGeneration.id)).where(AIGeneration.workspace_id == workspace_id)
    gen_count = (await db.execute(gen_count_stmt)).scalar() or 0

    return {
        "fit_distribution": fit_distribution,
        "top_prospects": top_prospects,
        "active_icp_count": icp_count,
        "total_generations": gen_count,
    }
