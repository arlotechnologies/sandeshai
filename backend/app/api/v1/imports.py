"""CSV Import API routes — Phase 2 implementation."""

import csv
import io
from datetime import datetime
from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.database import get_db
from app.middleware.tenant import get_current_user_from_header, verify_workspace_access
from app.models.models import AuditLog, Company, Lead, LeadActivity, LeadEmailStatus, LeadImport, LeadStatus, User
from app.schemas.schemas import (
    CSVImportExecutionRequest,
    CSVImportExecutionResponse,
    CSVImportPreviewRequest,
    CSVImportPreviewResponse,
    LeadImportHistoryResponse,
)
from app.services.event_bus import EventBusService
from app.utils.domain import normalize_domain

router = APIRouter(prefix="/leads/import", tags=["CSV Import"])


@router.post("/preview", response_model=CSVImportPreviewResponse)
async def preview_csv_import(
    body: CSVImportPreviewRequest,
    user: User = Depends(get_current_user_from_header),
):
    """Step 1 & 2: Preview CSV content, validate delimiters and headers, return first 5 sample rows."""
    if not body.csv_content or not body.csv_content.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV file content is empty.",
        )

    try:
        f = io.StringIO(body.csv_content.strip())
        reader = csv.reader(f)
        headers = next(reader, None)

        if not headers:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="CSV file has no header row.",
            )

        clean_headers = [h.strip() for h in headers]
        dict_reader = csv.DictReader(io.StringIO(body.csv_content.strip()))

        sample_rows = []
        for i, row in enumerate(dict_reader):
            if i >= 5:
                break
            sample_rows.append(row)

        total_rows = len(list(csv.reader(io.StringIO(body.csv_content.strip())))) - 1
        if total_rows < 0:
            total_rows = 0

        return CSVImportPreviewResponse(
            filename=body.filename or "import.csv",
            total_rows=total_rows,
            headers=clean_headers,
            sample_rows=sample_rows,
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to parse CSV file: {str(e)}",
        )


@router.post("", response_model=CSVImportExecutionResponse)
async def execute_csv_import(
    body: CSVImportExecutionRequest,
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Step 4 & 5: Process CSV import with column mappings and duplicate detection strategy."""
    await verify_workspace_access(workspace_id=body.workspace_id, user=user, db=db)

    # 1. Create LeadImport tracking record
    import_rec = LeadImport(
        workspace_id=body.workspace_id,
        user_id=user.id,
        filename=body.filename or "import.csv",
        status="PROCESSING",
    )
    db.add(import_rec)
    await db.flush()

    # Build mapping dict: app_field -> csv_header
    field_map = {m.app_field: m.csv_header for m in body.mappings if m.app_field != "ignore"}

    created_count = 0
    created_lead_events: list = []
    updated_count = 0
    skipped_count = 0
    error_count = 0
    errors = []

    try:
        reader = csv.DictReader(io.StringIO(body.csv_content.strip()))
        rows = list(reader)
        import_rec.total_rows = len(rows)

        # Pre-cache existing leads in workspace for duplicate detection
        existing_leads_stmt = select(Lead).where(
            Lead.workspace_id == body.workspace_id,
            Lead.status != LeadStatus.ARCHIVED,
        )
        ex_leads_res = await db.execute(existing_leads_stmt)
        existing_leads = ex_leads_res.scalars().all()

        email_to_lead = {l.email.lower(): l for l in existing_leads if l.email}
        name_comp_to_lead = {
            f"{(l.full_name or '').lower()}::{(l.company.name if l.company else '').lower()}": l
            for l in existing_leads
            if l.full_name and l.company
        }

        # Cache companies in workspace
        existing_comp_stmt = select(Company).where(Company.workspace_id == body.workspace_id)
        ex_comp_res = await db.execute(existing_comp_stmt)
        companies_list = ex_comp_res.scalars().all()
        company_name_map = {c.name.lower(): c for c in companies_list}

        for idx, row in enumerate(rows, start=1):
            try:
                # Extract mapped values
                first_name = row.get(field_map.get("first_name", ""), "").strip() or None
                last_name = row.get(field_map.get("last_name", ""), "").strip() or None
                full_name_val = row.get(field_map.get("full_name", ""), "").strip() or None
                email_val = row.get(field_map.get("email", ""), "").strip().lower() or None
                phone = row.get(field_map.get("phone", ""), "").strip() or None
                job_title = row.get(field_map.get("job_title", ""), "").strip() or None
                comp_name = row.get(field_map.get("company", ""), "").strip() or None
                industry = row.get(field_map.get("industry", ""), "").strip() or None
                country = row.get(field_map.get("country", ""), "").strip() or None
                city = row.get(field_map.get("city", ""), "").strip() or None

                computed_full_name = full_name_val or " ".join(filter(None, [first_name, last_name])).strip() or (email_val.split("@")[0] if email_val else f"Row {idx}")

                # Find or create Company if comp_name given
                company_obj = None
                if comp_name:
                    comp_key = comp_name.lower()
                    if comp_key in company_name_map:
                        company_obj = company_name_map[comp_key]
                    else:
                        company_obj = Company(
                            workspace_id=body.workspace_id,
                            name=comp_name,
                            industry=industry,
                            country=country,
                            city=city,
                            source="CSV_IMPORT",
                        )
                        db.add(company_obj)
                        await db.flush()
                        company_name_map[comp_key] = company_obj

                # Duplicate detection check
                existing_lead = None
                if email_val and email_val in email_to_lead:
                    existing_lead = email_to_lead[email_val]
                elif computed_full_name and company_obj:
                    nc_key = f"{computed_full_name.lower()}::{company_obj.name.lower()}"
                    if nc_key in name_comp_to_lead:
                        existing_lead = name_comp_to_lead[nc_key]

                if existing_lead:
                    if body.duplicate_strategy == "skip":
                        skipped_count += 1
                        continue
                    elif body.duplicate_strategy == "update":
                        if first_name and not existing_lead.first_name: existing_lead.first_name = first_name
                        if last_name and not existing_lead.last_name: existing_lead.last_name = last_name
                        if computed_full_name: existing_lead.full_name = computed_full_name
                        if phone and not existing_lead.phone: existing_lead.phone = phone
                        if job_title and not existing_lead.job_title: existing_lead.job_title = job_title
                        if company_obj and not existing_lead.company_id: existing_lead.company_id = company_obj.id
                        if country and not existing_lead.country: existing_lead.country = country
                        if city and not existing_lead.city: existing_lead.city = city

                        db.add(LeadActivity(
                            workspace_id=body.workspace_id,
                            lead_id=existing_lead.id,
                            actor_user_id=user.id,
                            type="LEAD_UPDATED",
                            description=f"Updated via CSV import '{body.filename}'",
                        ))
                        updated_count += 1
                        continue
                    # strategy == 'create': proceed to create separate record

                # Create new Lead
                new_lead = Lead(
                    workspace_id=body.workspace_id,
                    company_id=company_obj.id if company_obj else None,
                    first_name=first_name,
                    last_name=last_name,
                    full_name=computed_full_name,
                    email=email_val,
                    email_status=LeadEmailStatus.UNKNOWN,
                    phone=phone,
                    job_title=job_title,
                    country=country,
                    city=city,
                    source="CSV",
                    status=LeadStatus.NEW,
                )
                db.add(new_lead)
                await db.flush()
                created_lead_events.append(new_lead)

                if email_val:
                    email_to_lead[email_val] = new_lead
                if computed_full_name and company_obj:
                    name_comp_to_lead[f"{computed_full_name.lower()}::{company_obj.name.lower()}"] = new_lead

                db.add(LeadActivity(
                    workspace_id=body.workspace_id,
                    lead_id=new_lead.id,
                    actor_user_id=user.id,
                    type="LEAD_IMPORTED",
                    description=f"Imported from CSV file '{body.filename}'",
                ))
                created_count += 1

            except Exception as row_exc:
                error_count += 1
                errors.append(f"Row {idx}: {str(row_exc)}")

        import_rec.status = "COMPLETED"
        import_rec.created_count = created_count
        import_rec.updated_count = updated_count
        import_rec.skipped_count = skipped_count
        import_rec.error_count = error_count
        import_rec.completed_at = datetime.utcnow()

        # Audit log
        audit = AuditLog(
            workspace_id=body.workspace_id,
            user_id=user.id,
            action="CSV_IMPORTED",
            details={
                "filename": body.filename,
                "total_rows": import_rec.total_rows,
                "created_count": created_count,
                "updated_count": updated_count,
                "skipped_count": skipped_count,
                "error_count": error_count,
            },
        )
        db.add(audit)

        await db.commit()

        # Fire LEAD_CREATED automations for imported leads (capped; never fails the import)
        for imported in created_lead_events[:500]:
            await EventBusService.publish_safely(
                db=db,
                workspace_id=body.workspace_id,
                event_type="LEAD_CREATED",
                entity_type="LEAD",
                entity_id=imported.id,
                payload={"lead_id": str(imported.id), "email": imported.email, "full_name": imported.full_name,
                         "job_title": imported.job_title, "source": "CSV"},
                idempotency_key=f"LEAD_CREATED:{imported.id}",
            )

        return CSVImportExecutionResponse(
            import_id=import_rec.id,
            status="COMPLETED",
            total_rows=import_rec.total_rows,
            created_count=created_count,
            updated_count=updated_count,
            skipped_count=skipped_count,
            error_count=error_count,
            errors=errors[:10],
        )

    except Exception as exc:
        import_rec.status = "FAILED"
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"CSV import processing failed: {str(exc)}",
        )


@router.get("/history", response_model=List[LeadImportHistoryResponse])
async def list_import_history(
    workspace_id: UUID = Query(...),
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Get history of CSV lead imports for workspace."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    stmt = (
        select(LeadImport)
        .options(selectinload(LeadImport.user))
        .where(LeadImport.workspace_id == workspace_id)
        .order_by(LeadImport.created_at.desc())
    )
    res = await db.execute(stmt)
    imports = res.scalars().all()

    items = []
    for imp in imports:
        i_dict = LeadImportHistoryResponse.model_validate(imp).model_dump()
        if imp.user:
            i_dict["user_name"] = imp.user.name or imp.user.email
        items.append(i_dict)

    return items
