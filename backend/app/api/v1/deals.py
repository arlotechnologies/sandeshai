"""CRM Deals & Pipeline API routes — Phase 6 implementation."""

from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.database import get_db
from app.middleware.tenant import get_current_user_from_header, verify_workspace_access
from app.models.models import AuditLog, Deal, Lead, PipelineStage, User
from app.schemas.schemas import (
    DealCreate,
    DealResponse,
    DealUpdate,
    MoveStageRequest,
    PipelineStageCreate,
    PipelineStageResponse,
)

router = APIRouter(tags=["CRM / Deals"])


# ============================================
# PIPELINE STAGES
# ============================================
@router.get("/pipeline/stages", response_model=List[PipelineStageResponse])
async def list_pipeline_stages(
    workspace_id: UUID,
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """List pipeline stages for workspace with deal counts and total values."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    stmt = (
        select(
            PipelineStage,
            func.count(Deal.id).label("deals_count"),
            func.coalesce(func.sum(Deal.value), 0).label("total_value"),
        )
        .outerjoin(Deal, Deal.stage_id == PipelineStage.id)
        .where(PipelineStage.workspace_id == workspace_id)
        .group_by(PipelineStage.id)
        .order_by(PipelineStage.order_index)
    )
    res = await db.execute(stmt)
    rows = res.all()

    result = []
    for stage, deals_count, total_value in rows:
        resp = PipelineStageResponse.model_validate(stage).model_dump()
        resp["deals_count"] = deals_count
        resp["total_value"] = float(total_value)
        result.append(resp)

    return result


@router.post("/pipeline/stages", response_model=PipelineStageResponse)
async def create_pipeline_stage(
    body: PipelineStageCreate,
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Create a custom pipeline stage."""
    await verify_workspace_access(workspace_id=body.workspace_id, user=user, db=db)

    stage = PipelineStage(
        workspace_id=body.workspace_id,
        name=body.name.strip(),
        order_index=body.order_index,
    )
    db.add(stage)
    await db.commit()
    await db.refresh(stage)

    resp = PipelineStageResponse.model_validate(stage).model_dump()
    resp["deals_count"] = 0
    resp["total_value"] = 0.0
    return resp


@router.post("/pipeline/seed", response_model=List[PipelineStageResponse])
async def seed_pipeline_stages(
    workspace_id: UUID = Query(...),
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Seed default pipeline stages for a new workspace."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    # Check if stages already exist
    existing_stmt = select(func.count(PipelineStage.id)).where(PipelineStage.workspace_id == workspace_id)
    existing_res = await db.execute(existing_stmt)
    if existing_res.scalar() > 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Pipeline stages already exist for this workspace.",
        )

    default_stages = [
        ("Lead", 0),
        ("Qualified", 1),
        ("Proposal", 2),
        ("Negotiation", 3),
        ("Closed Won", 4),
        ("Closed Lost", 5),
    ]

    created = []
    for name, idx in default_stages:
        stage = PipelineStage(
            workspace_id=workspace_id,
            name=name,
            order_index=idx,
        )
        db.add(stage)
        await db.flush()
        resp = PipelineStageResponse.model_validate(stage).model_dump()
        resp["deals_count"] = 0
        resp["total_value"] = 0.0
        created.append(resp)

    await db.commit()
    return created


# ============================================
# DEALS
# ============================================
@router.get("/deals", response_model=dict)
async def list_deals(
    workspace_id: UUID,
    stage_id: Optional[UUID] = None,
    search: Optional[str] = None,
    sort_by: str = Query("created_at", pattern="^(title|value|created_at|updated_at)$"),
    sort_order: str = Query("desc", pattern="^(asc|desc)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """List all deals in workspace with optional stage filter."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    query = (
        select(Deal)
        .options(selectinload(Deal.lead).selectinload(Lead.company), selectinload(Deal.stage))
        .where(Deal.workspace_id == workspace_id)
    )
    count_query = select(func.count(Deal.id)).where(Deal.workspace_id == workspace_id)

    if stage_id:
        query = query.where(Deal.stage_id == stage_id)
        count_query = count_query.where(Deal.stage_id == stage_id)

    if search:
        s = f"%{search.strip().lower()}%"
        query = query.where(func.lower(Deal.title).like(s))
        count_query = count_query.where(func.lower(Deal.title).like(s))

    total_res = await db.execute(count_query)
    total = total_res.scalar() or 0

    sort_col = getattr(Deal, sort_by, Deal.created_at)
    if sort_order == "desc":
        query = query.order_by(sort_col.desc())
    else:
        query = query.order_by(sort_col.asc())

    import math
    offset = (page - 1) * page_size
    query = query.offset(offset).limit(page_size)

    res = await db.execute(query)
    deals = res.scalars().all()

    items = []
    for d in deals:
        item = DealResponse.model_validate(d).model_dump()
        if d.lead:
            item["lead_name"] = d.lead.full_name or d.lead.email
            item["lead_email"] = d.lead.email
            if d.lead.company:
                item["lead_company"] = d.lead.company.name
        if d.stage:
            item["stage_name"] = d.stage.name
        items.append(item)

    total_pages = math.ceil(total / page_size) if page_size > 0 else 1

    return {
        "items": items,
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": total_pages,
    }


@router.post("/deals", response_model=DealResponse)
async def create_deal(
    body: DealCreate,
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Create a new deal."""
    await verify_workspace_access(workspace_id=body.workspace_id, user=user, db=db)

    # Verify lead exists in workspace
    lead_stmt = select(Lead).where(Lead.id == body.lead_id, Lead.workspace_id == body.workspace_id)
    lead_res = await db.execute(lead_stmt)
    lead = lead_res.scalar_one_or_none()
    if not lead:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lead not found.")

    # Verify stage exists
    stage_stmt = select(PipelineStage).where(PipelineStage.id == body.stage_id, PipelineStage.workspace_id == body.workspace_id)
    stage_res = await db.execute(stage_stmt)
    stage = stage_res.scalar_one_or_none()
    if not stage:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pipeline stage not found.")

    deal = Deal(
        workspace_id=body.workspace_id,
        lead_id=body.lead_id,
        stage_id=body.stage_id,
        title=body.title.strip(),
        value=body.value,
        notes=body.notes,
    )
    db.add(deal)

    audit = AuditLog(
        workspace_id=body.workspace_id,
        user_id=user.id,
        action="DEAL_CREATED",
        details={"title": deal.title, "value": deal.value},
    )
    db.add(audit)

    await db.commit()
    await db.refresh(deal)

    resp = DealResponse.model_validate(deal).model_dump()
    resp["lead_name"] = lead.full_name or lead.email
    resp["lead_email"] = lead.email
    resp["stage_name"] = stage.name
    return resp


@router.patch("/deals/{id}", response_model=DealResponse)
async def update_deal(
    id: UUID,
    body: DealUpdate,
    workspace_id: UUID = Query(...),
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Update a deal's details."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    stmt = (
        select(Deal)
        .options(selectinload(Deal.lead).selectinload(Lead.company), selectinload(Deal.stage))
        .where(Deal.id == id, Deal.workspace_id == workspace_id)
    )
    res = await db.execute(stmt)
    deal = res.scalar_one_or_none()

    if not deal:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deal not found.")

    data = body.model_dump(exclude_unset=True)
    for field, value in data.items():
        if hasattr(deal, field):
            setattr(deal, field, value)

    audit = AuditLog(
        workspace_id=workspace_id,
        user_id=user.id,
        action="DEAL_UPDATED",
        details={"deal_id": str(id), "updated_fields": list(data.keys())},
    )
    db.add(audit)

    await db.commit()
    await db.refresh(deal)

    resp = DealResponse.model_validate(deal).model_dump()
    if deal.lead:
        resp["lead_name"] = deal.lead.full_name or deal.lead.email
        resp["lead_email"] = deal.lead.email
        if deal.lead.company:
            resp["lead_company"] = deal.lead.company.name
    if deal.stage:
        resp["stage_name"] = deal.stage.name
    return resp


@router.delete("/deals/{id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_deal(
    id: UUID,
    workspace_id: UUID = Query(...),
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Delete a deal."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    stmt = select(Deal).where(Deal.id == id, Deal.workspace_id == workspace_id)
    res = await db.execute(stmt)
    deal = res.scalar_one_or_none()

    if not deal:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deal not found.")

    audit = AuditLog(
        workspace_id=workspace_id,
        user_id=user.id,
        action="DEAL_DELETED",
        details={"deal_id": str(id), "title": deal.title},
    )
    db.add(audit)

    await db.delete(deal)
    await db.commit()


@router.patch("/deals/{id}/stage", response_model=DealResponse)
async def move_deal_stage(
    id: UUID,
    body: MoveStageRequest,
    workspace_id: UUID = Query(...),
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Move a deal to a different pipeline stage."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    stmt = (
        select(Deal)
        .options(selectinload(Deal.lead).selectinload(Lead.company), selectinload(Deal.stage))
        .where(Deal.id == id, Deal.workspace_id == workspace_id)
    )
    res = await db.execute(stmt)
    deal = res.scalar_one_or_none()

    if not deal:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deal not found.")

    # Verify target stage
    stage_stmt = select(PipelineStage).where(PipelineStage.id == body.stage_id, PipelineStage.workspace_id == workspace_id)
    stage_res = await db.execute(stage_stmt)
    new_stage = stage_res.scalar_one_or_none()

    if not new_stage:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target pipeline stage not found.")

    old_stage_name = deal.stage.name if deal.stage else "Unknown"
    deal.stage_id = body.stage_id

    audit = AuditLog(
        workspace_id=workspace_id,
        user_id=user.id,
        action="DEAL_STAGE_CHANGED",
        details={
            "deal_id": str(id),
            "from_stage": old_stage_name,
            "to_stage": new_stage.name,
        },
    )
    db.add(audit)

    await db.commit()
    await db.refresh(deal)

    resp = DealResponse.model_validate(deal).model_dump()
    if deal.lead:
        resp["lead_name"] = deal.lead.full_name or deal.lead.email
        resp["lead_email"] = deal.lead.email
        if deal.lead.company:
            resp["lead_company"] = deal.lead.company.name
    resp["stage_name"] = new_stage.name
    return resp
