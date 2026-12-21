"""A/B Testing API Endpoints."""

from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.middleware.tenant import get_current_user_from_header, verify_workspace_access
from app.models.models import Campaign, CampaignLead, Experiment, ExperimentAssignment, ExperimentVariant, LeadStatus, User
from app.services.ab_testing_service import ABTestingService

router = APIRouter(prefix="/experiments", tags=["A/B Testing"])


class CreateExperimentPayload(BaseModel):
    workspace_id: UUID
    campaign_id: UUID
    name: str
    variant_a_subject: str
    variant_a_body: str
    variant_b_subject: str
    variant_b_body: str


class GenerateVariantPayload(BaseModel):
    subject: str
    body: str


@router.post("/generate-variant")
async def generate_ai_variant_endpoint(
    body: GenerateVariantPayload,
    user: User = Depends(get_current_user_from_header),
):
    """Generate AI variant B subject and body template via Groq (with deterministic fallback)."""
    sub, bdy, provider_used = await ABTestingService.generate_ai_variant_async(body.subject, body.body)
    return {"subject_template": sub, "body_template": bdy, "provider": provider_used}


@router.post("", response_model=dict)
async def create_experiment(
    body: CreateExperimentPayload,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Create sequence step A/B experiment with 50/50 variant split."""
    await verify_workspace_access(workspace_id=body.workspace_id, user=user, db=db)

    cmp_res = await db.execute(
        select(Campaign).where(Campaign.id == body.campaign_id, Campaign.workspace_id == body.workspace_id)
    )
    if not cmp_res.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Campaign not found in workspace")

    exp = Experiment(
        workspace_id=body.workspace_id,
        campaign_id=body.campaign_id,
        name=body.name,
        status="RUNNING",
    )
    db.add(exp)
    await db.flush()

    v_a = ExperimentVariant(
        experiment_id=exp.id,
        name="Variant A",
        subject_template=body.variant_a_subject,
        body_template=body.variant_a_body,
        weight=50,
    )
    v_b = ExperimentVariant(
        experiment_id=exp.id,
        name="Variant B",
        subject_template=body.variant_b_subject,
        body_template=body.variant_b_body,
        weight=50,
    )
    db.add(v_a)
    db.add(v_b)
    await db.commit()

    return {"experiment_id": str(exp.id), "name": exp.name, "status": exp.status}


@router.get("", response_model=List[dict])
async def list_experiments(
    workspace_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """List experiments with live assignment counts and Z-test statistical confidence."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    stmt = select(Experiment).where(Experiment.workspace_id == workspace_id).order_by(Experiment.created_at.desc())
    res = await db.execute(stmt)
    exps = res.scalars().all()

    out = []
    for e in exps:
        v_res = await db.execute(select(ExperimentVariant).where(ExperimentVariant.experiment_id == e.id).order_by(ExperimentVariant.name.asc()))
        variants = v_res.scalars().all()

        variant_stats = []
        for v in variants:
            assign_count = (await db.execute(
                select(func.count(ExperimentAssignment.id)).where(
                    ExperimentAssignment.experiment_id == e.id,
                    ExperimentAssignment.variant_id == v.id,
                )
            )).scalar() or 0
            reply_count = (await db.execute(
                select(func.count(ExperimentAssignment.id))
                .join(CampaignLead, CampaignLead.id == ExperimentAssignment.campaign_lead_id)
                .where(
                    ExperimentAssignment.experiment_id == e.id,
                    ExperimentAssignment.variant_id == v.id,
                    CampaignLead.status.in_(["REPLIED", "INTERESTED", "COMPLETED"]),
                )
            )).scalar() or 0
            variant_stats.append({
                "id": str(v.id),
                "name": v.name,
                "subject_template": v.subject_template,
                "weight": v.weight,
                "sent": assign_count,
                "replies": reply_count,
            })

        if len(variant_stats) >= 2:
            s_a, c_a = variant_stats[0]["sent"], variant_stats[0]["replies"]
            s_b, c_b = variant_stats[1]["sent"], variant_stats[1]["replies"]
        else:
            s_a = c_a = s_b = c_b = 0

        confidence_label, reasoning = ABTestingService.calculate_statistical_confidence(s_a, c_a, s_b, c_b)

        out.append({
            "id": str(e.id),
            "campaign_id": str(e.campaign_id),
            "name": e.name,
            "status": e.status,
            "confidence_label": confidence_label,
            "reasoning": reasoning,
            "variants_count": len(variants),
            "variants": variant_stats,
        })

    return out
