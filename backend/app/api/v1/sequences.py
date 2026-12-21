"""Sequences API Endpoints — Visual sequence step creation, reordering & template validation."""

from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.middleware.tenant import get_current_user_from_header, verify_workspace_access
from app.models.models import Campaign, Sequence, SequenceStep, StepType, User

router = APIRouter(prefix="/sequences", tags=["Sequences"])


class SequenceCreatePayload(BaseModel):
    workspace_id: UUID
    campaign_id: Optional[UUID] = None
    name: str = Field(..., min_length=1)
    description: Optional[str] = None


class StepCreatePayload(BaseModel):
    step_type: str = Field(..., description="EMAIL, WAIT, END")
    order_index: Optional[int] = 0
    delay_value: Optional[int] = 1
    delay_unit: Optional[str] = "DAYS"
    subject_template: Optional[str] = None
    body_template: Optional[str] = None


class StepUpdatePayload(BaseModel):
    step_type: Optional[str] = None
    order_index: Optional[int] = None
    delay_value: Optional[int] = None
    delay_unit: Optional[str] = None
    subject_template: Optional[str] = None
    body_template: Optional[str] = None


class StepReorderPayload(BaseModel):
    step_ids: List[UUID]


def _serialize_step(st: SequenceStep) -> dict:
    return {
        "id": str(st.id),
        "order_index": st.order_index,
        "step_type": st.step_type.value,
        "delay_value": st.delay_value,
        "delay_unit": st.delay_unit,
        "delay_days": st.delay_days,
        "subject_template": st.subject_template,
        "body_template": st.body_template,
    }


@router.get("", response_model=List[dict])
async def list_sequences(
    campaign_id: Optional[UUID] = Query(None),
    workspace_id: Optional[UUID] = Query(None),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """List sequences for a campaign or workspace."""
    if workspace_id:
        await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)
    elif campaign_id:
        cmp_res = await db.execute(select(Campaign).where(Campaign.id == campaign_id))
        cmp = cmp_res.scalar_one_or_none()
        if not cmp:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Campaign not found")
        await verify_workspace_access(workspace_id=cmp.workspace_id, user=user, db=db)
    else:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="workspace_id or campaign_id is required")

    stmt = select(Sequence)
    if campaign_id:
        stmt = stmt.where(Sequence.campaign_id == campaign_id)
    if workspace_id:
        stmt = stmt.where(Sequence.workspace_id == workspace_id)

    res = await db.execute(stmt.order_by(Sequence.created_at.desc()))
    seqs = res.scalars().all()

    out = []
    for s in seqs:
        steps_res = await db.execute(
            select(SequenceStep).where(SequenceStep.sequence_id == s.id).order_by(SequenceStep.order_index.asc())
        )
        out.append({
            "id": str(s.id),
            "workspace_id": str(s.workspace_id),
            "campaign_id": str(s.campaign_id) if s.campaign_id else None,
            "name": s.name,
            "description": s.description,
            "steps": [_serialize_step(st) for st in steps_res.scalars().all()],
        })
    return out


@router.post("", response_model=dict)
async def create_sequence(
    body: SequenceCreatePayload,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Create a reusable or campaign-linked outreach sequence."""
    await verify_workspace_access(workspace_id=body.workspace_id, user=user, db=db)
    if body.campaign_id:
        cmp_res = await db.execute(
            select(Campaign).where(Campaign.id == body.campaign_id, Campaign.workspace_id == body.workspace_id)
        )
        if not cmp_res.scalar_one_or_none():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Campaign not found in workspace")

    seq = Sequence(
        workspace_id=body.workspace_id,
        campaign_id=body.campaign_id,
        name=body.name,
        description=body.description,
    )
    db.add(seq)
    await db.commit()
    await db.refresh(seq)
    return {
        "id": str(seq.id),
        "workspace_id": str(seq.workspace_id),
        "campaign_id": str(seq.campaign_id) if seq.campaign_id else None,
        "name": seq.name,
        "description": seq.description,
        "steps": [],
    }


@router.delete("/{sequence_id}")
async def delete_sequence(
    sequence_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Delete a sequence and its steps."""
    seq = (await db.execute(select(Sequence).where(Sequence.id == sequence_id))).scalar_one_or_none()
    if not seq:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sequence not found")
    await verify_workspace_access(workspace_id=seq.workspace_id, user=user, db=db)
    await db.delete(seq)
    await db.commit()
    return {"message": "Sequence deleted"}


@router.post("/{sequence_id}/steps")
async def add_sequence_step(
    sequence_id: UUID,
    body: StepCreatePayload,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Add a new step (EMAIL, WAIT, END) to sequence."""
    seq_res = await db.execute(select(Sequence).where(Sequence.id == sequence_id))
    seq = seq_res.scalar_one_or_none()
    if not seq:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sequence not found")
    await verify_workspace_access(workspace_id=seq.workspace_id, user=user, db=db)

    step_type_enum = StepType.EMAIL
    if body.step_type.upper() == "WAIT":
        step_type_enum = StepType.WAIT
    elif body.step_type.upper() == "END":
        step_type_enum = StepType.END

    delay_unit = (body.delay_unit or "DAYS").upper()
    delay_val = body.delay_value if body.delay_value is not None else 1

    step = SequenceStep(
        sequence_id=sequence_id,
        order_index=body.order_index or 0,
        position=(body.order_index or 0) + 1,
        step_type=step_type_enum,
        delay_value=delay_val,
        delay_unit=delay_unit,
        delay_days=delay_val if delay_unit == "DAYS" else 0,
        subject_template=body.subject_template,
        body_template=body.body_template,
    )
    db.add(step)
    await db.commit()
    await db.refresh(step)

    return _serialize_step(step) | {"sequence_id": str(step.sequence_id)}


@router.patch("/{sequence_id}/steps/{step_id}")
async def update_sequence_step(
    sequence_id: UUID,
    step_id: UUID,
    body: StepUpdatePayload,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Update an existing sequence step."""
    seq = (await db.execute(select(Sequence).where(Sequence.id == sequence_id))).scalar_one_or_none()
    if not seq:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sequence not found")
    await verify_workspace_access(workspace_id=seq.workspace_id, user=user, db=db)

    step = (await db.execute(
        select(SequenceStep).where(SequenceStep.id == step_id, SequenceStep.sequence_id == sequence_id)
    )).scalar_one_or_none()
    if not step:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Step not found")

    if body.step_type:
        step.step_type = StepType(body.step_type.upper())
    if body.order_index is not None:
        step.order_index = body.order_index
        step.position = body.order_index + 1
    if body.delay_value is not None:
        step.delay_value = body.delay_value
    if body.delay_unit is not None:
        step.delay_unit = body.delay_unit.upper()
    if body.delay_value is not None or body.delay_unit is not None:
        step.delay_days = step.delay_value if (step.delay_unit or "DAYS").upper() == "DAYS" else 0
    if body.subject_template is not None:
        step.subject_template = body.subject_template
    if body.body_template is not None:
        step.body_template = body.body_template

    await db.commit()
    await db.refresh(step)
    return _serialize_step(step)


@router.delete("/{sequence_id}/steps/{step_id}")
async def delete_sequence_step(
    sequence_id: UUID,
    step_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Remove a step from a sequence."""
    seq = (await db.execute(select(Sequence).where(Sequence.id == sequence_id))).scalar_one_or_none()
    if not seq:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sequence not found")
    await verify_workspace_access(workspace_id=seq.workspace_id, user=user, db=db)

    step = (await db.execute(
        select(SequenceStep).where(SequenceStep.id == step_id, SequenceStep.sequence_id == sequence_id)
    )).scalar_one_or_none()
    if not step:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Step not found")

    await db.delete(step)
    await db.commit()
    return {"message": "Step deleted"}


@router.patch("/{sequence_id}/reorder")
async def reorder_sequence_steps(
    sequence_id: UUID,
    body: StepReorderPayload,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Reorder sequence steps."""
    seq = (await db.execute(select(Sequence).where(Sequence.id == sequence_id))).scalar_one_or_none()
    if not seq:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sequence not found")
    await verify_workspace_access(workspace_id=seq.workspace_id, user=user, db=db)

    for idx, step_id in enumerate(body.step_ids):
        step_res = await db.execute(select(SequenceStep).where(SequenceStep.id == step_id, SequenceStep.sequence_id == sequence_id))
        step = step_res.scalar_one_or_none()
        if step:
            step.order_index = idx
            step.position = idx + 1

    await db.commit()
    return {"message": "Steps reordered successfully"}
