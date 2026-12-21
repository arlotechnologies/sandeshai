"""Leads API routes — Phase 2 implementation."""

import math
from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.database import get_db
from app.middleware.tenant import get_current_user_from_header, verify_workspace_access
from app.models.models import AuditLog, Company, Lead, LeadActivity, LeadEmailStatus, LeadIntelligence, LeadStatus, LeadTag, User, lead_tag_association
from app.schemas.schemas import BulkLeadActionRequest, LeadCreate, LeadResponse, LeadUpdate, TagResponse, CompanyResponse, LeadIntelligenceResponse, BatchLeadAnalyzeRequest, GenerateEmailDraftRequest
from app.services.event_bus import EventBusService
from app.ai.services.intelligence_service import IntelligenceService
from app.ai.services.personalization_service import PersonalizationService
from app.utils.domain import normalize_domain

router = APIRouter(prefix="/leads", tags=["Leads"])


def build_lead_response(lead: Lead) -> dict:
    """Serialize Lead model into response payload with eager relationships."""
    res = LeadResponse.model_validate(lead).model_dump()
    if lead.company:
        res["company_name"] = lead.company.name
        res["company"] = CompanyResponse.model_validate(lead.company).model_dump()
    if lead.tags:
        res["tags"] = [TagResponse.model_validate(t).model_dump() for t in lead.tags]
    return res


@router.get("", response_model=dict)
async def list_leads(
    workspace_id: UUID,
    search: Optional[str] = None,
    status_filter: Optional[str] = Query(None, alias="status"),
    company_id: Optional[UUID] = None,
    job_title: Optional[str] = None,
    seniority: Optional[str] = None,
    location: Optional[str] = None,
    country: Optional[str] = None,
    source: Optional[str] = None,
    tag_id: Optional[UUID] = None,
    email_status: Optional[str] = None,
    sort_by: str = Query("created_at", pattern="^(name|company|created_at|updated_at|status|last_contacted_at)$"),
    sort_order: str = Query("desc", pattern="^(asc|desc)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """List leads with multi-field search, multi-filter, sort, pagination, and tenant isolation."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    # Base query
    query = (
        select(Lead)
        .options(selectinload(Lead.company), selectinload(Lead.tags))
        .where(Lead.workspace_id == workspace_id)
    )

    count_query = select(func.count(Lead.id)).where(Lead.workspace_id == workspace_id)

    # Filtering
    if search:
        s = f"%{search.strip().lower()}%"
        search_filter = or_(
            func.lower(Lead.first_name).like(s),
            func.lower(Lead.last_name).like(s),
            func.lower(Lead.full_name).like(s),
            func.lower(Lead.email).like(s),
            func.lower(Lead.job_title).like(s),
            func.lower(Lead.location).like(s),
            func.lower(Lead.country).like(s),
            Lead.company.has(func.lower(Company.name).like(s)),
        )
        query = query.where(search_filter)
        count_query = count_query.where(search_filter)

    if status_filter:
        query = query.where(Lead.status == status_filter.upper())
        count_query = count_query.where(Lead.status == status_filter.upper())
    else:
        # Hide ARCHIVED leads by default unless explicitly filtered for ARCHIVED
        query = query.where(Lead.status != LeadStatus.ARCHIVED)
        count_query = count_query.where(Lead.status != LeadStatus.ARCHIVED)

    if company_id:
        query = query.where(Lead.company_id == company_id)
        count_query = count_query.where(Lead.company_id == company_id)

    if job_title:
        query = query.where(func.lower(Lead.job_title).like(f"%{job_title.strip().lower()}%"))
        count_query = count_query.where(func.lower(Lead.job_title).like(f"%{job_title.strip().lower()}%"))

    if seniority:
        query = query.where(func.lower(Lead.seniority) == seniority.strip().lower())
        count_query = count_query.where(func.lower(Lead.seniority) == seniority.strip().lower())

    if location:
        query = query.where(func.lower(Lead.location).like(f"%{location.strip().lower()}%"))
        count_query = count_query.where(func.lower(Lead.location).like(f"%{location.strip().lower()}%"))

    if country:
        query = query.where(func.lower(Lead.country) == country.strip().lower())
        count_query = count_query.where(func.lower(Lead.country) == country.strip().lower())

    if source:
        query = query.where(Lead.source == source.strip())
        count_query = count_query.where(Lead.source == source.strip())

    if email_status:
        query = query.where(Lead.email_status == email_status.upper())
        count_query = count_query.where(Lead.email_status == email_status.upper())

    if tag_id:
        query = query.where(Lead.tags.any(LeadTag.id == tag_id))
        count_query = count_query.where(Lead.tags.any(LeadTag.id == tag_id))

    total_res = await db.execute(count_query)
    total = total_res.scalar() or 0

    # Explicit sort key mapping
    sort_map = {
        "name": Lead.full_name,
        "company": Lead.company_id,
        "created_at": Lead.created_at,
        "updated_at": Lead.updated_at,
        "status": Lead.status,
        "last_contacted_at": Lead.last_contacted_at,
    }
    sort_col = sort_map.get(sort_by, Lead.created_at)

    if sort_order == "desc":
        query = query.order_by(sort_col.desc())
    else:
        query = query.order_by(sort_col.asc())

    offset = (page - 1) * page_size
    query = query.offset(offset).limit(page_size)

    res = await db.execute(query)
    leads = res.scalars().all()

    items = [build_lead_response(l) for l in leads]
    total_pages = math.ceil(total / page_size) if page_size > 0 else 1

    return {
        "items": items,
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": total_pages,
    }


@router.post("", response_model=LeadResponse)
async def create_lead(
    body: LeadCreate,
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Create a lead with optional company assignment or quick creation."""
    await verify_workspace_access(workspace_id=body.workspace_id, user=user, db=db)

    # Compute full name if missing
    full_name = body.full_name or " ".join(filter(None, [body.first_name, body.last_name])).strip() or (body.email.split("@")[0] if body.email else "Unnamed Prospect")

    target_company_id = body.company_id

    # Handle quick company creation if name provided and no ID
    if not target_company_id and body.quick_company_name:
        comp_name = body.quick_company_name.strip()
        # Find existing company by name or create
        existing_comp_stmt = select(Company).where(
            Company.workspace_id == body.workspace_id,
            func.lower(Company.name) == comp_name.lower(),
        )
        existing_res = await db.execute(existing_comp_stmt)
        existing_comp = existing_res.scalar_one_or_none()

        if existing_comp:
            target_company_id = existing_comp.id
        else:
            new_comp = Company(
                workspace_id=body.workspace_id,
                name=comp_name,
                source="QUICK_CREATE",
            )
            db.add(new_comp)
            await db.flush()
            target_company_id = new_comp.id

    # Duplicate check inside workspace by email if provided
    if body.email:
        dup_stmt = select(Lead).where(
            Lead.workspace_id == body.workspace_id,
            func.lower(Lead.email) == body.email.lower().strip(),
            Lead.status != LeadStatus.ARCHIVED,
        )
        dup_res = await db.execute(dup_stmt)
        if dup_res.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"A lead with email '{body.email}' already exists in this workspace.",
            )

    lead = Lead(
        workspace_id=body.workspace_id,
        company_id=target_company_id,
        first_name=body.first_name,
        last_name=body.last_name,
        full_name=full_name,
        email=body.email.lower().strip() if body.email else None,
        email_status=body.email_status or LeadEmailStatus.UNKNOWN,
        phone=body.phone,
        job_title=body.job_title,
        department=body.department,
        seniority=body.seniority,
        linkedin_url=body.linkedin_url,
        country=body.country,
        state=body.state,
        city=body.city,
        location=body.location or (", ".join(filter(None, [body.city, body.state, body.country])) if any([body.city, body.state, body.country]) else None),
        source=body.source or "MANUAL",
        status=body.status or LeadStatus.NEW,
        metadata_json=body.metadata_json or {},
    )

    if body.tag_ids:
        tag_stmt = select(LeadTag).where(
            LeadTag.workspace_id == body.workspace_id,
            LeadTag.id.in_(body.tag_ids),
        )
        tag_res = await db.execute(tag_stmt)
        lead.tags = tag_res.scalars().all()

    db.add(lead)
    await db.flush()

    # Record LEAD_CREATED activity
    act = LeadActivity(
        workspace_id=body.workspace_id,
        lead_id=lead.id,
        actor_user_id=user.id,
        type="LEAD_CREATED",
        description=f"Lead created manually by {user.name or user.email}",
    )
    db.add(act)

    # Audit log
    audit = AuditLog(
        workspace_id=body.workspace_id,
        user_id=user.id,
        action="LEAD_CREATED",
        details={"lead_id": str(lead.id), "full_name": lead.full_name, "email": lead.email},
    )
    db.add(audit)

    await db.commit()
    await db.refresh(lead)

    # Fire LEAD_CREATED automations (never blocks or fails the request)
    await EventBusService.publish_safely(
        db=db,
        workspace_id=lead.workspace_id,
        event_type="LEAD_CREATED",
        entity_type="LEAD",
        entity_id=lead.id,
        payload={
            "lead_id": str(lead.id),
            "email": lead.email,
            "full_name": lead.full_name,
            "job_title": lead.job_title,
            "source": lead.source,
        },
        idempotency_key=f"LEAD_CREATED:{lead.id}",
    )

    # Eager reload for response
    lead_reloaded_stmt = (
        select(Lead)
        .options(selectinload(Lead.company), selectinload(Lead.tags))
        .where(Lead.id == lead.id)
    )
    reloaded_res = await db.execute(lead_reloaded_stmt)
    lead_reloaded = reloaded_res.scalar_one()

    return build_lead_response(lead_reloaded)


@router.get("/{id}", response_model=LeadResponse)
async def get_lead(
    id: UUID,
    workspace_id: UUID = Query(...),
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Get detailed lead profile."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    stmt = (
        select(Lead)
        .options(selectinload(Lead.company), selectinload(Lead.tags))
        .where(Lead.id == id, Lead.workspace_id == workspace_id)
    )
    res = await db.execute(stmt)
    lead = res.scalar_one_or_none()

    if not lead:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lead not found in specified workspace.",
        )

    return build_lead_response(lead)


@router.patch("/{id}", response_model=LeadResponse)
async def update_lead(
    id: UUID,
    body: LeadUpdate,
    workspace_id: UUID = Query(...),
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Update lead information and record activity logs."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    stmt = (
        select(Lead)
        .options(selectinload(Lead.company), selectinload(Lead.tags))
        .where(Lead.id == id, Lead.workspace_id == workspace_id)
    )
    res = await db.execute(stmt)
    lead = res.scalar_one_or_none()

    if not lead:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lead not found in specified workspace.",
        )

    data = body.model_dump(exclude_unset=True)

    # Track status change
    if "status" in data and data["status"] != lead.status:
        old_status = lead.status
        new_status = data["status"]
        act = LeadActivity(
            workspace_id=workspace_id,
            lead_id=lead.id,
            actor_user_id=user.id,
            type="STATUS_CHANGED",
            description=f"Status changed from {old_status} to {new_status}",
            metadata_json={"old_status": old_status, "new_status": new_status},
        )
        db.add(act)

    # Handle tag updates
    if "tag_ids" in data:
        tag_ids = data.pop("tag_ids")
        if tag_ids is not None:
            tag_stmt = select(LeadTag).where(
                LeadTag.workspace_id == workspace_id,
                LeadTag.id.in_(tag_ids),
            )
            tag_res = await db.execute(tag_stmt)
            lead.tags = tag_res.scalars().all()

    # Recompute full_name if first_name/last_name changed
    if "first_name" in data or "last_name" in data:
        fn = data.get("first_name", lead.first_name)
        ln = data.get("last_name", lead.last_name)
        data["full_name"] = " ".join(filter(None, [fn, ln])).strip() or lead.email

    for field, value in data.items():
        if hasattr(lead, field):
            setattr(lead, field, value)

    # Record LEAD_UPDATED activity
    act_update = LeadActivity(
        workspace_id=workspace_id,
        lead_id=lead.id,
        actor_user_id=user.id,
        type="LEAD_UPDATED",
        description=f"Lead details updated by {user.name or user.email}",
    )
    db.add(act_update)

    # Audit log
    audit = AuditLog(
        workspace_id=workspace_id,
        user_id=user.id,
        action="LEAD_UPDATED",
        details={"lead_id": str(lead.id), "updated_fields": list(data.keys())},
    )
    db.add(audit)

    await db.commit()
    await db.refresh(lead)

    return build_lead_response(lead)


@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_lead(
    id: UUID,
    workspace_id: UUID = Query(...),
    hard_delete: bool = Query(False),
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Archive lead (default) or hard delete if specified."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    stmt = select(Lead).where(Lead.id == id, Lead.workspace_id == workspace_id)
    res = await db.execute(stmt)
    lead = res.scalar_one_or_none()

    if not lead:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lead not found in specified workspace.",
        )

    if hard_delete:
        audit = AuditLog(
            workspace_id=workspace_id,
            user_id=user.id,
            action="LEAD_DELETED",
            details={"lead_id": str(lead.id), "email": lead.email},
        )
        db.add(audit)
        await db.delete(lead)
    else:
        lead.status = LeadStatus.ARCHIVED
        act = LeadActivity(
            workspace_id=workspace_id,
            lead_id=lead.id,
            actor_user_id=user.id,
            type="LEAD_ARCHIVED",
            description="Lead archived",
        )
        db.add(act)
        audit = AuditLog(
            workspace_id=workspace_id,
            user_id=user.id,
            action="LEAD_ARCHIVED",
            details={"lead_id": str(lead.id)},
        )
        db.add(audit)

    await db.commit()


@router.post("/bulk", response_model=dict)
async def bulk_lead_actions(
    body: BulkLeadActionRequest,
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Bulk actions: change_status, add_tag, remove_tag, assign_company, archive."""
    await verify_workspace_access(workspace_id=body.workspace_id, user=user, db=db)

    stmt = (
        select(Lead)
        .options(selectinload(Lead.tags))
        .where(
            Lead.workspace_id == body.workspace_id,
            Lead.id.in_(body.lead_ids),
        )
    )
    res = await db.execute(stmt)
    leads = res.scalars().all()

    if not leads:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No matching leads found for bulk action in specified workspace.",
        )

    updated_count = 0

    if body.action == "change_status" and body.status:
        new_status = LeadStatus(body.status.upper())
        for lead in leads:
            old_s = lead.status
            lead.status = new_status
            db.add(LeadActivity(
                workspace_id=body.workspace_id,
                lead_id=lead.id,
                actor_user_id=user.id,
                type="STATUS_CHANGED",
                description=f"Bulk status update to {new_status.value}",
            ))
            updated_count += 1

    elif body.action == "archive":
        for lead in leads:
            lead.status = LeadStatus.ARCHIVED
            db.add(LeadActivity(
                workspace_id=body.workspace_id,
                lead_id=lead.id,
                actor_user_id=user.id,
                type="LEAD_ARCHIVED",
                description="Bulk archived",
            ))
            updated_count += 1

    elif body.action == "assign_company" and body.company_id:
        for lead in leads:
            lead.company_id = body.company_id
            db.add(LeadActivity(
                workspace_id=body.workspace_id,
                lead_id=lead.id,
                actor_user_id=user.id,
                type="COMPANY_ASSIGNED",
                description="Assigned company via bulk update",
            ))
            updated_count += 1

    elif body.action == "add_tag" and body.tag_id:
        tag_stmt = select(LeadTag).where(LeadTag.id == body.tag_id, LeadTag.workspace_id == body.workspace_id)
        tag_res = await db.execute(tag_stmt)
        tag = tag_res.scalar_one_or_none()
        if tag:
            for lead in leads:
                if tag not in lead.tags:
                    lead.tags.append(tag)
                    db.add(LeadActivity(
                        workspace_id=body.workspace_id,
                        lead_id=lead.id,
                        actor_user_id=user.id,
                        type="TAG_ADDED",
                        description=f"Added tag '{tag.name}'",
                    ))
                    updated_count += 1

    elif body.action == "remove_tag" and body.tag_id:
        tag_stmt = select(LeadTag).where(LeadTag.id == body.tag_id, LeadTag.workspace_id == body.workspace_id)
        tag_res = await db.execute(tag_stmt)
        tag = tag_res.scalar_one_or_none()
        if tag:
            for lead in leads:
                if tag in lead.tags:
                    lead.tags.remove(tag)
                    db.add(LeadActivity(
                        workspace_id=body.workspace_id,
                        lead_id=lead.id,
                        actor_user_id=user.id,
                        type="TAG_REMOVED",
                        description=f"Removed tag '{tag.name}'",
                    ))
                    updated_count += 1

    # Audit log
    audit = AuditLog(
        workspace_id=body.workspace_id,
        user_id=user.id,
        action="BULK_ACTION",
        details={"action": body.action, "count": updated_count, "lead_ids": [str(lid) for lid in body.lead_ids]},
    )
    db.add(audit)
    await db.commit()

    return {"status": "success", "action": body.action, "updated_count": updated_count}


# ============================================
# PHASE 3 — AI LEAD INTELLIGENCE ENDPOINTS
# ============================================

@router.post("/{lead_id}/analyze", response_model=LeadIntelligenceResponse)
async def analyze_lead_endpoint(
    lead_id: UUID,
    workspace_id: UUID = Query(...),
    icp_id: Optional[UUID] = Query(None),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Run hybrid deterministic + AI lead scoring and qualification."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)
    intel_svc = IntelligenceService()
    try:
        intel = await intel_svc.analyze_lead(
            db=db,
            workspace_id=workspace_id,
            lead_id=lead_id,
            icp_id=icp_id,
            user_id=user.id,
        )
        return intel
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Lead analysis failed: {str(e)}")


@router.get("/{lead_id}/intelligence", response_model=LeadIntelligenceResponse)
async def get_lead_intelligence_endpoint(
    lead_id: UUID,
    workspace_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Retrieve existing lead intelligence and fit score."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)
    stmt = select(LeadIntelligence).where(LeadIntelligence.lead_id == lead_id, LeadIntelligence.workspace_id == workspace_id)
    res = await db.execute(stmt)
    intel = res.scalar_one_or_none()
    if not intel:
        # Run initial analysis dynamically if not previously analyzed
        intel_svc = IntelligenceService()
        intel = await intel_svc.analyze_lead(db=db, workspace_id=workspace_id, lead_id=lead_id, user_id=user.id)
    return intel


@router.post("/{lead_id}/personalize")
async def personalize_lead_endpoint(
    lead_id: UUID,
    workspace_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Generate grounded personalization talking points and openers."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)
    pers_svc = PersonalizationService()
    try:
        res = await pers_svc.generate_personalization(
            db=db,
            workspace_id=workspace_id,
            lead_id=lead_id,
            user_id=user.id,
        )
        return res
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Personalization failed: {str(e)}")


@router.post("/{lead_id}/generate-email")
async def generate_email_draft_endpoint(
    lead_id: UUID,
    body: GenerateEmailDraftRequest,
    workspace_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Generate editable cold email draft with safety flags against hallucinated relationships."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)
    pers_svc = PersonalizationService()
    try:
        draft = await pers_svc.generate_email_draft(
            db=db,
            workspace_id=workspace_id,
            lead_id=lead_id,
            tone=body.tone or "Professional",
            objective=body.objective or "Book discovery conversation",
            desired_cta=body.desired_cta or "Open to a quick chat?",
            length=body.length or "Concise (under 120 words)",
            user_id=user.id,
        )
        return draft
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Email draft generation failed: {str(e)}")


@router.post("/batch-analyze")
async def batch_analyze_leads(
    body: BatchLeadAnalyzeRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Batch analyze multiple leads for qualification."""
    await verify_workspace_access(workspace_id=body.workspace_id, user=user, db=db)
    intel_svc = IntelligenceService()
    processed = 0
    failed = 0
    results = []

    for lid in body.lead_ids:
        try:
            intel = await intel_svc.analyze_lead(
                db=db,
                workspace_id=body.workspace_id,
                lead_id=lid,
                icp_id=body.icp_id,
                user_id=user.id,
            )
            processed += 1
            results.append({"lead_id": str(lid), "status": "SUCCESS", "final_score": intel.final_score})
        except Exception as e:
            failed += 1
            results.append({"lead_id": str(lid), "status": "FAILED", "error": str(e)})

    return {
        "total": len(body.lead_ids),
        "processed": processed,
        "failed": failed,
        "results": results,
    }

