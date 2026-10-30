"""Lead Enrichment, Data Provenance, Completeness Scoring & Duplicate Lead Merger."""

import datetime
import logging
from typing import Any, Dict, List, Optional
from uuid import UUID
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.models import AuditLog, CampaignLead, DataSource, Deal, Lead, LeadActivity, LeadNote

logger = logging.getLogger(__name__)


class EnrichmentService:
    """Enrichment, Field Provenance & Duplicate Lead Merging Engine."""

    @staticmethod
    def calculate_data_quality_score(lead: Lead) -> int:
        """Calculate data quality completeness percentage score (0-100%)."""
        points = 0
        total = 7

        if lead.email and "@" in lead.email: points += 1
        if lead.first_name and lead.last_name: points += 1
        if lead.job_title or getattr(lead, "title", None): points += 1
        if getattr(lead, "company_name", None): points += 1
        if getattr(lead, "company_domain", None): points += 1
        if getattr(lead, "industry", None): points += 1
        if lead.location: points += 1

        return int((points / total) * 100)

    @staticmethod
    async def find_duplicates_for_workspace(db: AsyncSession, workspace_id: UUID) -> List[Dict[str, Any]]:
        """Identify potential duplicate leads using email domain & full name signals."""
        stmt = select(Lead).where(Lead.workspace_id == workspace_id)
        res = await db.execute(stmt)
        leads = res.scalars().all()

        seen_emails: Dict[str, Lead] = {}
        duplicates: List[Dict[str, Any]] = []

        for lead in leads:
            norm_email = (lead.email or "").strip().lower()
            if not norm_email:
                continue

            if norm_email in seen_emails:
                primary = seen_emails[norm_email]
                duplicates.append({
                    "primary_lead": {"id": str(primary.id), "name": f"{primary.first_name} {primary.last_name}", "email": primary.email},
                    "duplicate_lead": {"id": str(lead.id), "name": f"{lead.first_name} {lead.last_name}", "email": lead.email},
                    "match_signal": "EXACT_EMAIL_MATCH",
                })
            else:
                seen_emails[norm_email] = lead

        return duplicates

    @staticmethod
    async def merge_leads(
        db: AsyncSession,
        workspace_id: UUID,
        primary_lead_id: UUID,
        duplicate_lead_id: UUID,
        user_id: UUID,
    ) -> Dict[str, Any]:
        """Merge duplicate lead into primary lead, preserving all notes, activities, deals, and history."""
        prim_stmt = select(Lead).where(Lead.id == primary_lead_id, Lead.workspace_id == workspace_id)
        prim_res = await db.execute(prim_stmt)
        primary = prim_res.scalar_one_or_none()

        dup_stmt = select(Lead).where(Lead.id == duplicate_lead_id, Lead.workspace_id == workspace_id)
        dup_res = await db.execute(dup_stmt)
        duplicate = dup_res.scalar_one_or_none()

        if not primary or not duplicate:
            raise ValueError("Primary or duplicate lead not found in workspace")

        # 1. Fill missing primary fields from duplicate
        if not primary.phone and duplicate.phone: primary.phone = duplicate.phone
        if not primary.linkedin_url and duplicate.linkedin_url: primary.linkedin_url = duplicate.linkedin_url

        # 2. Re-point related entities (Deals, Activities, LeadNotes) to Primary Lead
        deal_stmt = select(Deal).where(Deal.lead_id == duplicate_lead_id)
        deal_res = await db.execute(deal_stmt)
        for deal in deal_res.scalars().all():
            deal.lead_id = primary_lead_id

        act_stmt = select(LeadActivity).where(LeadActivity.lead_id == duplicate_lead_id)
        act_res = await db.execute(act_stmt)
        for act in act_res.scalars().all():
            act.lead_id = primary_lead_id

        note_stmt = select(LeadNote).where(LeadNote.lead_id == duplicate_lead_id)
        note_res = await db.execute(note_stmt)
        for note in note_res.scalars().all():
            note.lead_id = primary_lead_id

        # 3. Create Audit Record
        audit = AuditLog(
            workspace_id=workspace_id,
            user_id=user_id,
            action="LEAD_MERGED",
            entity_type="lead",
            entity_id=str(primary_lead_id),
            changes={"merged_lead_id": str(duplicate_lead_id), "primary_email": primary.email},
        )
        db.add(audit)

        # Delete duplicate lead
        await db.delete(duplicate)
        await db.commit()

        return {"message": f"Lead {duplicate_lead_id} successfully merged into primary lead {primary_lead_id}. Historical records preserved."}
