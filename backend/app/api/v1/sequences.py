"""Sequences API Endpoints — Visual sequence step creation, reordering & template validation."""

from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.middleware.tenant import get_current_user_from_header, verify_workspace_access
from app.models.models import Sequence, SequenceStep, StepType, User

router = APIRouter(prefix="/sequences", tags=["Sequences"])


class StepCreatePayload(BaseModel):
    step_type: str = Field(..., description="EMAIL, WAIT, END")
    order_index: Optional[int] = 0
    delay_value: Optional[int] = 1
    delay_unit: Optional[str] = "DAYS"
    subject_template: Optional[str] = None
    body_template: Optional[str] = None


class StepReorderPayload(BaseModel):
    step_ids: List[UUID]


@router.get("", response_model=List[dict])
async def list_sequences(
    campaign_id: Optional[UUID] = Query(None),
    workspace_id: Optional[UUID] = Query(None),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """List sequences for a campaign or workspace."""
    stmt = select(Sequence)
    if campaign_id:
        stmt = stmt.where(Sequence.campaign_id == campaign_id)
    if workspace_id:
        stmt = stmt.where(Sequence.workspace_id == workspace_id)

    res = await db.execute(stmt)
    seqs = res.scalars().all()

    out = []
    for s in seqs:
        steps_stmt = select(SequenceStep).where(SequenceStep.sequence_id == s.id).order_by(SequenceStep.order_index.asc())
        steps_res = await db.execute(steps_stmt)
        steps = [{
            "id": str(st.id),
            "order_index": st.order_index,
            "step_type": st.step_type.value,
            "delay_value": st.delay_value,
            "delay_unit": st.delay_unit,
            "subject_template": st.subject_template,
            "body_template": st.body_template,
        } for st in steps_res.scalars().all()]

        out.append({
            "id": str(s.id),
            "campaign_id": str(s.campaign_id) if s.campaign_id else None,
            "name": s.name,
            "description": s.description,
            "steps": steps,
        })
    return out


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

    step_type_enum = StepType.EMAIL
    if body.step_type.upper() == "WAIT":
        step_type_enum = StepType.WAIT
    elif body.step_type.upper() == "END":
        step_type_enum = StepType.END

    step = SequenceStep(
        sequence_id=sequence_id,
        order_index=body.order_index or 0,
        position=(body.order_index or 0) + 1,
        step_type=step_type_enum,
        delay_value=body.delay_value or 1,
        delay_unit=body.delay_unit or "DAYS",
        delay_days=body.delay_value if (body.delay_unit or "").upper() == "DAYS" else 1,
        subject_template=body.subject_template,
        body_template=body.body_template,
    )
    db.add(step)
    await db.commit()
    await db.refresh(step)

    return {
        "id": str(step.id),
        "sequence_id": str(step.sequence_id),
        "order_index": step.order_index,
        "step_type": step.step_type.value,
    }


@router.patch("/{sequence_id}/reorder")
async def reorder_sequence_steps(
    sequence_id: UUID,
    body: StepReorderPayload,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Reorder sequence steps."""
    for idx, step_id in enumerate(body.step_ids):
        step_res = await db.execute(select(SequenceStep).where(SequenceStep.id == step_id, SequenceStep.sequence_id == sequence_id))
        step = step_res.scalar_one_or_none()
        if step:
            step.order_index = idx
            step.position = idx + 1

    await db.commit()
    return {"message": "Steps reordered successfully"}
