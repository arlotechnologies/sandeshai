"""Public Plans & Pricing API Endpoints."""

from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.models.models import Plan, PlanFeature

router = APIRouter(prefix="/plans", tags=["Plans & Pricing"])


async def seed_default_plans_if_empty(db: AsyncSession):
    """Seed initial standard plan catalog if plans table is empty."""
    res = await db.execute(select(Plan))
    existing = res.scalars().all()
    if existing:
        return

    plans_data = [
        {
            "code": "FREE",
            "name": "Free Starter",
            "description": "Essential outreach tools for solo founders and small experiments.",
            "monthly_price": 0,
            "yearly_price": 0,
            "trial_days": 0,
            "sort_order": 1,
            "features": {
                "mailboxes": 2,
                "active_campaigns": 2,
                "monthly_email_sends": 1000,
                "ai_generations": 50,
                "team_members": 3,
                "automations": 2,
            },
        },
        {
            "code": "STARTER",
            "name": "Growth Starter",
            "description": "Ideal for growing outreach teams scaling customer conversations.",
            "monthly_price": 4900, # $49/mo
            "yearly_price": 47000, # $470/yr
            "trial_days": 14,
            "sort_order": 2,
            "features": {
                "mailboxes": 5,
                "active_campaigns": 10,
                "monthly_email_sends": 10000,
                "ai_generations": 500,
                "team_members": 5,
                "automations": 10,
            },
        },
        {
            "code": "PRO",
            "name": "Professional Scale",
            "description": "Advanced AI intelligence, unlimited mailboxes, and automated CRM workflows.",
            "monthly_price": 14900, # $149/mo
            "yearly_price": 143000, # $1430/yr
            "trial_days": 14,
            "sort_order": 3,
            "features": {
                "mailboxes": 20,
                "active_campaigns": 50,
                "monthly_email_sends": 50000,
                "ai_generations": 3000,
                "team_members": 15,
                "automations": 50,
            },
        },
        {
            "code": "BUSINESS",
            "name": "Enterprise Business",
            "description": "High-volume AI outreach with priority AI inference and dedicated API access.",
            "monthly_price": 29900, # $299/mo
            "yearly_price": 287000, # $2870/yr
            "trial_days": 14,
            "sort_order": 4,
            "features": {
                "mailboxes": 100,
                "active_campaigns": 200,
                "monthly_email_sends": 250000,
                "ai_generations": 15000,
                "team_members": 50,
                "automations": 200,
            },
        },
    ]

    for p in plans_data:
        feats = p.pop("features")
        plan_obj = Plan(**p)
        db.add(plan_obj)
        await db.flush()

        for f_key, f_val in feats.items():
            db.add(PlanFeature(
                plan_id=plan_obj.id,
                feature_key=f_key,
                enabled=True,
                limit_value=f_val,
            ))

    await db.commit()


@router.get("", response_model=List[dict])
async def list_public_plans(db: AsyncSession = Depends(get_db)):
    """List active public plans and limits for pricing table rendering."""
    await seed_default_plans_if_empty(db)

    stmt = select(Plan).where(Plan.status == "ACTIVE", Plan.is_public.is_(True)).order_by(Plan.sort_order.asc())
    res = await db.execute(stmt)
    plans = res.scalars().all()

    out = []
    for p in plans:
        feat_stmt = select(PlanFeature).where(PlanFeature.plan_id == p.id)
        feat_res = await db.execute(feat_stmt)
        feats = feat_res.scalars().all()

        features_dict = {f.feature_key: f.limit_value for f in feats if f.enabled}

        out.append({
            "id": str(p.id),
            "code": p.code,
            "name": p.name,
            "description": p.description,
            "currency": p.currency,
            "monthly_price": p.monthly_price,
            "yearly_price": p.yearly_price,
            "trial_days": p.trial_days,
            "features": features_dict,
        })

    return out
