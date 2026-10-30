"""Centralized Backend Entitlement & Feature Limit Engine."""

import logging
from typing import Dict, Optional, Tuple
from uuid import UUID
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.models import Organization, Plan, PlanFeature, Subscription

logger = logging.getLogger(__name__)

# Default Fallback Feature Limits for FREE plan
DEFAULT_FREE_LIMITS: Dict[str, Optional[int]] = {
    "mailboxes": 2,
    "active_campaigns": 2,
    "daily_email_sends": 100,
    "monthly_email_sends": 1000,
    "ai_generations": 50,
    "team_members": 3,
    "automations": 2,
    "api_access": 0,
    "webhooks": 1,
}


class EntitlementService:
    """Entitlement Service validating plan capabilities and resource limits."""

    @staticmethod
    async def get_active_subscription(db: AsyncSession, organization_id: UUID) -> Tuple[Optional[Subscription], Optional[Plan]]:
        """Retrieve active subscription and associated plan for an organization."""
        sub_stmt = select(Subscription).where(
            Subscription.organization_id == organization_id,
            Subscription.status.in_(["ACTIVE", "TRIALING"]),
        ).order_by(Subscription.created_at.desc())
        sub_res = await db.execute(sub_stmt)
        sub = sub_res.scalar_one_or_none()

        if sub:
            plan_stmt = select(Plan).where(Plan.id == sub.plan_id)
            plan_res = await db.execute(plan_stmt)
            plan = plan_res.scalar_one_or_none()
            return sub, plan

        # Fallback to FREE plan if no paid subscription
        free_stmt = select(Plan).where(Plan.code == "FREE")
        free_res = await db.execute(free_stmt)
        free_plan = free_res.scalar_one_or_none()
        return None, free_plan

    @staticmethod
    async def check_limit(
        db: AsyncSession,
        organization_id: UUID,
        feature_key: str,
        current_count: int,
    ) -> Tuple[bool, str, Optional[int]]:
        """Verify whether current count is within plan limit for feature_key."""
        _, plan = await EntitlementService.get_active_subscription(db, organization_id)

        limit_value = None
        if plan:
            feat_stmt = select(PlanFeature).where(
                PlanFeature.plan_id == plan.id,
                PlanFeature.feature_key == feature_key,
            )
            feat_res = await db.execute(feat_stmt)
            feat = feat_res.scalar_one_or_none()
            if feat:
                if not feat.enabled:
                    return False, "FEATURE_NOT_AVAILABLE", 0
                limit_value = feat.limit_value
        else:
            limit_value = DEFAULT_FREE_LIMITS.get(feature_key)

        if limit_value is not None and current_count >= limit_value:
            return False, "PLAN_LIMIT_REACHED", limit_value

        return True, "ALLOWED", limit_value

    @staticmethod
    async def enforce_limit(
        db: AsyncSession,
        organization_id: UUID,
        feature_key: str,
        current_count: int,
    ) -> None:
        """FastAPI helper raising 403 Forbidden with structured error detail if limit reached."""
        allowed, reason, limit_val = await EntitlementService.check_limit(
            db=db, organization_id=organization_id, feature_key=feature_key, current_count=current_count
        )
        if not allowed:
            if reason == "FEATURE_NOT_AVAILABLE":
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Feature '{feature_key}' is not available on your current plan. Please upgrade to access this feature.",
                )
            else:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Plan limit reached for '{feature_key}' ({current_count}/{limit_val}). Please upgrade your plan to increase limits.",
                )
