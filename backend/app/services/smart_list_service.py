"""Smart List Dynamic Rules Engine."""

import logging
from typing import Any, Dict, List
from uuid import UUID
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.models import Lead

logger = logging.getLogger(__name__)


class SmartListService:
    """Dynamic Lead Smart List Parser & Query Evaluator."""

    @staticmethod
    async def evaluate_smart_list_leads(
        db: AsyncSession,
        workspace_id: UUID,
        rules: Dict[str, Any],
    ) -> List[Lead]:
        """Parse structured rule JSON and evaluate leads cleanly."""
        stmt = select(Lead).where(Lead.workspace_id == workspace_id)

        # 1. Filter by minimum fit score
        min_score = rules.get("min_fit_score")
        if min_score is not None:
            stmt = stmt.where(Lead.ai_score >= int(min_score))

        # 2. Filter by title keyword
        title_keyword = rules.get("title_keyword")
        if title_keyword:
            stmt = stmt.where(Lead.job_title.ilike(f"%{title_keyword}%"))

        res = await db.execute(stmt)
        return res.scalars().all()

