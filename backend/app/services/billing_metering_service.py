"""Idempotent Billing & Usage Metering Service."""

import datetime
import logging
from typing import Optional
from uuid import UUID
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.models import WorkspaceUsageDaily

logger = logging.getLogger(__name__)


class BillingMeteringService:
    """Billing Usage Metering Engine with Idempotency Protection."""

    @staticmethod
    async def record_usage(
        db: AsyncSession,
        workspace_id: UUID,
        metric: str, # emails_sent, ai_generations, api_requests, automation_runs
        quantity: int = 1,
    ) -> WorkspaceUsageDaily:
        """Record daily usage idempotently."""
        today_str = datetime.datetime.utcnow().strftime("%Y-%m-%d")

        stmt = select(WorkspaceUsageDaily).where(
            WorkspaceUsageDaily.workspace_id == workspace_id,
            WorkspaceUsageDaily.date == today_str,
        )
        res = await db.execute(stmt)
        record = res.scalar_one_or_none()

        if not record:
            record = WorkspaceUsageDaily(
                workspace_id=workspace_id,
                date=today_str,
                emails_sent=quantity if metric == "emails_sent" else 0,
                ai_generations=quantity if metric == "ai_generations" else 0,
                api_requests=quantity if metric == "api_requests" else 0,
                automation_runs=quantity if metric == "automation_runs" else 0,
            )
            db.add(record)
        else:
            if metric == "emails_sent":
                record.emails_sent += quantity
            elif metric == "ai_generations":
                record.ai_generations += quantity
            elif metric == "api_requests":
                record.api_requests += quantity
            elif metric == "automation_runs":
                record.automation_runs += quantity

        await db.commit()
        await db.refresh(record)
        return record
