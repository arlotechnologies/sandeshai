"""Smart Lists API Endpoints."""

from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.middleware.tenant import get_current_user_from_header, verify_workspace_access
from app.models.models import SmartList, User
from app.services.smart_list_service import SmartListService

router = APIRouter(prefix="/smart-lists", tags=["Smart Lists"])


class CreateSmartListPayload(BaseModel):
    workspace_id: UUID
    name: str
    description: Optional[str] = None
    rules: dict


@router.post("", response_model=dict)
async def create_smart_list(
    body: CreateSmartListPayload,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Create dynamic lead smart list with structured JSON filter rules."""
    await verify_workspace_access(workspace_id=body.workspace_id, user=user, db=db)

    sl = SmartList(
        workspace_id=body.workspace_id,
        name=body.name,
        description=body.description,
        rules=body.rules,
        created_by=user.id,
    )
    db.add(sl)
    await db.commit()
    await db.refresh(sl)

    return {"id": str(sl.id), "name": sl.name, "rules": sl.rules}


@router.get("", response_model=List[dict])
async def list_smart_lists(
    workspace_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """List workspace smart lists."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    stmt = select(SmartList).where(SmartList.workspace_id == workspace_id)
    res = await db.execute(stmt)
    lists = res.scalars().all()

    return [{"id": str(l.id), "name": l.name, "description": l.description, "rules": l.rules} for l in lists]


@router.get("/{list_id}/leads", response_model=List[dict])
async def get_smart_list_leads(
    list_id: UUID,
    workspace_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Dynamically evaluate smart list rules against current workspace leads."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    stmt = select(SmartList).where(SmartList.id == list_id, SmartList.workspace_id == workspace_id)
    res = await db.execute(stmt)
    sl = res.scalar_one_or_none()
    if not sl:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Smart list not found")

    leads = await SmartListService.evaluate_smart_list_leads(db, workspace_id, sl.rules)
    return [
        {
            "id": str(l.id),
            "name": f"{l.first_name or ''} {l.last_name or ''}".strip() or (l.email or ""),
            "email": l.email,
            "company": getattr(l, "company_name", None),
            "fit_score": l.ai_score or 0,
        }
        for l in leads
    ]
