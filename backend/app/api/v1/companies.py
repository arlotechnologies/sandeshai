"""Companies API routes — Phase 2 implementation."""

import math
from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.middleware.tenant import get_current_user_from_header, verify_workspace_access
from app.models.models import AuditLog, Company, CompanyIntelligence, Lead, User
from app.schemas.schemas import CompanyCreate, CompanyResponse, CompanyUpdate, PaginatedResponse, CompanyIntelligenceResponse
from app.ai.services.intelligence_service import IntelligenceService
from app.utils.domain import normalize_domain

router = APIRouter(prefix="/companies", tags=["Companies"])


@router.get("", response_model=dict)
async def list_companies(
    workspace_id: UUID,
    search: Optional[str] = None,
    industry: Optional[str] = None,
    country: Optional[str] = None,
    company_size: Optional[str] = None,
    status_filter: Optional[str] = Query(None, alias="status"),
    source: Optional[str] = None,
    sort_by: str = Query("created_at", pattern="^(name|domain|industry|company_size|created_at|updated_at)$"),
    sort_order: str = Query("desc", pattern="^(asc|desc)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """List companies with search, filtering, sorting, pagination, and multi-tenant authorization."""
    # 1. Authorize workspace access
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    # 2. Build query
    query = select(Company, func.count(Lead.id).label("leads_count")).outerjoin(Lead, Lead.company_id == Company.id).where(Company.workspace_id == workspace_id).group_by(Company.id)

    if search:
        s = f"%{search.strip().lower()}%"
        query = query.where(
            or_(
                func.lower(Company.name).like(s),
                func.lower(Company.domain).like(s),
                func.lower(Company.website).like(s),
                func.lower(Company.industry).like(s),
                func.lower(Company.location).like(s),
                func.lower(Company.country).like(s),
            )
        )

    if industry:
        query = query.where(func.lower(Company.industry) == industry.strip().lower())
    if country:
        query = query.where(func.lower(Company.country) == country.strip().lower())
    if company_size:
        query = query.where(Company.company_size == company_size.strip())
    if status_filter:
        query = query.where(Company.status == status_filter.strip())
    if source:
        query = query.where(Company.source == source.strip())

    # Count total items for pagination
    count_subq = select(func.count(Company.id)).where(Company.workspace_id == workspace_id)
    if search:
        s = f"%{search.strip().lower()}%"
        count_subq = count_subq.where(
            or_(
                func.lower(Company.name).like(s),
                func.lower(Company.domain).like(s),
                func.lower(Company.website).like(s),
                func.lower(Company.industry).like(s),
                func.lower(Company.location).like(s),
                func.lower(Company.country).like(s),
            )
        )
    if industry:
        count_subq = count_subq.where(func.lower(Company.industry) == industry.strip().lower())
    if country:
        count_subq = count_subq.where(func.lower(Company.country) == country.strip().lower())
    if company_size:
        count_subq = count_subq.where(Company.company_size == company_size.strip())
    if status_filter:
        count_subq = count_subq.where(Company.status == status_filter.strip())
    if source:
        count_subq = count_subq.where(Company.source == source.strip())

    total_res = await db.execute(count_subq)
    total = total_res.scalar() or 0

    # Sorting
    sort_col = getattr(Company, sort_by, Company.created_at)
    if sort_order == "desc":
        query = query.order_by(sort_col.desc())
    else:
        query = query.order_by(sort_col.asc())

    # Pagination
    offset = (page - 1) * page_size
    query = query.offset(offset).limit(page_size)

    res = await db.execute(query)
    rows = res.all()

    items = []
    for company, leads_count in rows:
        c_dict = CompanyResponse.model_validate(company).model_dump()
        c_dict["leads_count"] = leads_count
        items.append(c_dict)

    total_pages = math.ceil(total / page_size) if page_size > 0 else 1

    return {
        "items": items,
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": total_pages,
    }


@router.post("", response_model=CompanyResponse)
async def create_company(
    body: CompanyCreate,
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Create a new company in workspace with domain normalization and duplicate checks."""
    await verify_workspace_access(workspace_id=body.workspace_id, user=user, db=db)

    norm_dom = normalize_domain(body.domain or body.website)

    if norm_dom:
        # Check duplicate domain in workspace
        dup_stmt = select(Company).where(
            Company.workspace_id == body.workspace_id,
            Company.domain == norm_dom,
        )
        dup_res = await db.execute(dup_stmt)
        if dup_res.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"A company with domain '{norm_dom}' already exists in this workspace.",
            )

    company = Company(
        workspace_id=body.workspace_id,
        name=body.name.strip(),
        domain=norm_dom,
        website=body.website or (f"https://{norm_dom}" if norm_dom else None),
        industry=body.industry,
        company_size=body.company_size,
        employee_count=body.employee_count,
        country=body.country,
        state=body.state,
        city=body.city,
        location=body.location or (", ".join(filter(None, [body.city, body.state, body.country])) if any([body.city, body.state, body.country]) else None),
        description=body.description,
        linkedin_url=body.linkedin_url,
        phone=body.phone,
        logo_url=body.logo_url,
        status=body.status or "ACTIVE",
        source=body.source or "MANUAL",
        metadata_json=body.metadata_json or {},
    )
    db.add(company)
    await db.flush()

    # Audit log
    audit = AuditLog(
        workspace_id=body.workspace_id,
        user_id=user.id,
        action="COMPANY_CREATED",
        details={"company_id": str(company.id), "name": company.name, "domain": company.domain},
    )
    db.add(audit)
    await db.commit()
    await db.refresh(company)

    res = CompanyResponse.model_validate(company)
    res.leads_count = 0
    return res


@router.get("/{id}", response_model=CompanyResponse)
async def get_company(
    id: UUID,
    workspace_id: UUID = Query(...),
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Get company profile details with lead counts."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    stmt = select(Company).where(Company.id == id, Company.workspace_id == workspace_id)
    res = await db.execute(stmt)
    company = res.scalar_one_or_none()

    if not company:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Company not found in specified workspace.",
        )

    leads_count_stmt = select(func.count(Lead.id)).where(Lead.company_id == id)
    leads_count_res = await db.execute(leads_count_stmt)
    leads_count = leads_count_res.scalar() or 0

    resp = CompanyResponse.model_validate(company)
    resp.leads_count = leads_count
    return resp


@router.patch("/{id}", response_model=CompanyResponse)
async def update_company(
    id: UUID,
    body: CompanyUpdate,
    workspace_id: UUID = Query(...),
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Update company details in workspace."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    stmt = select(Company).where(Company.id == id, Company.workspace_id == workspace_id)
    res = await db.execute(stmt)
    company = res.scalar_one_or_none()

    if not company:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Company not found in specified workspace.",
        )

    data = body.model_dump(exclude_unset=True)
    if "domain" in data or "website" in data:
        dom = data.get("domain") or data.get("website")
        if dom:
            data["domain"] = normalize_domain(dom)

    for field, value in data.items():
        if hasattr(company, field):
            setattr(company, field, value)

    # Audit log
    audit = AuditLog(
        workspace_id=workspace_id,
        user_id=user.id,
        action="COMPANY_UPDATED",
        details={"company_id": str(company.id), "updated_fields": list(data.keys())},
    )
    db.add(audit)
    await db.commit()
    await db.refresh(company)

    resp = CompanyResponse.model_validate(company)
    return resp


@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_company(
    id: UUID,
    workspace_id: UUID = Query(...),
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Delete company."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    stmt = select(Company).where(Company.id == id, Company.workspace_id == workspace_id)
    res = await db.execute(stmt)
    company = res.scalar_one_or_none()

    if not company:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Company not found in specified workspace.",
        )

    await db.delete(company)
    await db.commit()


# ============================================
# PHASE 3 — COMPANY INTELLIGENCE ENDPOINTS
# ============================================

@router.post("/{id}/analyze", response_model=CompanyIntelligenceResponse)
async def analyze_company_endpoint(
    id: UUID,
    workspace_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Generate company intelligence separating known signals from AI inferences."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)
    intel_svc = IntelligenceService()
    try:
        c_intel = await intel_svc.analyze_company(
            db=db,
            workspace_id=workspace_id,
            company_id=id,
            user_id=user.id,
        )
        return c_intel
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Company analysis failed: {str(e)}")


@router.get("/{id}/intelligence", response_model=CompanyIntelligenceResponse)
async def get_company_intelligence_endpoint(
    id: UUID,
    workspace_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Retrieve stored company intelligence."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)
    stmt = select(CompanyIntelligence).where(CompanyIntelligence.company_id == id, CompanyIntelligence.workspace_id == workspace_id)
    res = await db.execute(stmt)
    c_intel = res.scalar_one_or_none()
    if not c_intel:
        intel_svc = IntelligenceService()
        c_intel = await intel_svc.analyze_company(db=db, workspace_id=workspace_id, company_id=id, user_id=user.id)
    return c_intel

