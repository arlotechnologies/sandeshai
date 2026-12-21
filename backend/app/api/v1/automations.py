"""Automations API Endpoints — Workflow management, visual builder backend & dry-run testing."""

from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.middleware.tenant import get_current_user_from_header, verify_workspace_access
from app.models.models import Automation, AutomationRun, AutomationStep, AutomationStepRun, User
from app.schemas.schemas import (
    AutomationCreatePayload,
    AutomationResponse,
    AutomationRunResponse,
    AutomationStepSchema,
    AutomationUpdatePayload,
)

router = APIRouter(prefix="/automations", tags=["Automations"])


def _format_automation_dict(auto: Automation, steps: List[AutomationStep]) -> dict:
    return {
        "id": str(auto.id),
        "workspace_id": str(auto.workspace_id),
        "name": auto.name,
        "description": auto.description,
        "status": auto.status,
        "trigger_type": auto.trigger_type,
        "trigger_config": auto.trigger_config or {},
        "steps": [
            {
                "id": str(s.id),
                "position": s.position,
                "type": s.type,
                "config": s.config or {},
            }
            for s in sorted(steps, key=lambda x: x.position)
        ],
        "last_run_at": auto.last_run_at.isoformat() if auto.last_run_at else None,
        "created_at": auto.created_at.isoformat(),
        "updated_at": auto.updated_at.isoformat(),
    }


@router.get("", response_model=List[dict])
async def list_automations(
    workspace_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """List all automations for a workspace."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)
    stmt = select(Automation).where(Automation.workspace_id == workspace_id).order_by(Automation.created_at.desc())
    res = await db.execute(stmt)
    automations = res.scalars().all()

    out = []
    for auto in automations:
        step_stmt = select(AutomationStep).where(AutomationStep.automation_id == auto.id).order_by(AutomationStep.position.asc())
        step_res = await db.execute(step_stmt)
        steps = step_res.scalars().all()
        out.append(_format_automation_dict(auto, steps))

    return out


@router.post("", response_model=dict)
async def create_automation(
    body: AutomationCreatePayload,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Create a new automation workflow with ordered step definitions."""
    await verify_workspace_access(workspace_id=body.workspace_id, user=user, db=db)

    auto = Automation(
        workspace_id=body.workspace_id,
        name=body.name,
        description=body.description,
        status=body.status or "DRAFT",
        trigger_type=body.trigger_type,
        trigger_config=body.trigger_config or {},
        created_by=user.id,
    )
    db.add(auto)
    await db.commit()
    await db.refresh(auto)

    created_steps = []
    for idx, st in enumerate(body.steps):
        step_obj = AutomationStep(
            automation_id=auto.id,
            position=st.position or (idx + 1),
            type=st.type,
            config=st.config or {},
        )
        db.add(step_obj)
        created_steps.append(step_obj)

    await db.commit()
    for s in created_steps:
        await db.refresh(s)

    return _format_automation_dict(auto, created_steps)


@router.post("/test-draft")
async def dry_run_test_draft_automation(
    body: dict,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Simulate executing an unsaved automation draft without side effects."""
    from app.services.automation_engine import AutomationEngineService

    ws_id_str = body.get("workspace_id")
    if ws_id_str:
        await verify_workspace_access(workspace_id=UUID(str(ws_id_str)), user=user, db=db)

    sample_event = body.get("sample_event") or {}
    conditions = body.get("conditions") or []
    trigger_matched = all(
        AutomationEngineService.evaluate_condition(cond, sample_event)
        for cond in conditions
        if isinstance(cond, dict)
    ) if conditions else True

    steps = body.get("steps") or []
    simulated_steps = [
        {
            "position": st.get("position", idx + 1),
            "type": st.get("type", "ACTION"),
            "simulated_status": "WOULD_RUN" if trigger_matched else "SKIPPED",
            "config": st.get("config") or {},
        }
        for idx, st in enumerate(steps)
    ]

    return {
        "success": True,
        "trigger_matched": trigger_matched,
        "simulated_steps": simulated_steps,
        "message": "Draft dry-run simulation complete. No side effects or webhooks dispatched.",
    }


@router.get("/{automation_id}", response_model=dict)
async def get_automation_detail(
    automation_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Retrieve single automation detail and steps."""
    stmt = select(Automation).where(Automation.id == automation_id)
    res = await db.execute(stmt)
    auto = res.scalar_one_or_none()
    if not auto:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Automation not found")

    await verify_workspace_access(workspace_id=auto.workspace_id, user=user, db=db)

    step_stmt = select(AutomationStep).where(AutomationStep.automation_id == auto.id).order_by(AutomationStep.position.asc())
    step_res = await db.execute(step_stmt)
    steps = step_res.scalars().all()

    return _format_automation_dict(auto, steps)


@router.patch("/{automation_id}", response_model=dict)
async def update_automation(
    automation_id: UUID,
    body: AutomationUpdatePayload,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Update automation parameters and steps."""
    stmt = select(Automation).where(Automation.id == automation_id)
    res = await db.execute(stmt)
    auto = res.scalar_one_or_none()
    if not auto:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Automation not found")

    await verify_workspace_access(workspace_id=auto.workspace_id, user=user, db=db)

    if body.name is not None:
        auto.name = body.name
    if body.description is not None:
        auto.description = body.description
    if body.status is not None:
        auto.status = body.status
    if body.trigger_type is not None:
        auto.trigger_type = body.trigger_type
    if body.trigger_config is not None:
        auto.trigger_config = body.trigger_config

    if body.steps is not None:
        # Re-create steps
        del_stmt = select(AutomationStep).where(AutomationStep.automation_id == auto.id)
        del_res = await db.execute(del_stmt)
        for old_step in del_res.scalars().all():
            await db.delete(old_step)

        new_steps = []
        for idx, st in enumerate(body.steps):
            step_obj = AutomationStep(
                automation_id=auto.id,
                position=st.position or (idx + 1),
                type=st.type,
                config=st.config or {},
            )
            db.add(step_obj)
            new_steps.append(step_obj)

    await db.commit()
    await db.refresh(auto)

    step_stmt = select(AutomationStep).where(AutomationStep.automation_id == auto.id).order_by(AutomationStep.position.asc())
    step_res = await db.execute(step_stmt)
    steps = step_res.scalars().all()

    return _format_automation_dict(auto, steps)


@router.post("/{automation_id}/activate")
async def activate_automation(
    automation_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Activate automation workflow."""
    stmt = select(Automation).where(Automation.id == automation_id)
    res = await db.execute(stmt)
    auto = res.scalar_one_or_none()
    if not auto:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Automation not found")

    await verify_workspace_access(workspace_id=auto.workspace_id, user=user, db=db)

    auto.status = "ACTIVE"
    await db.commit()
    return {"id": str(auto.id), "status": auto.status}


@router.post("/{automation_id}/pause")
async def pause_automation(
    automation_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Pause automation workflow."""
    stmt = select(Automation).where(Automation.id == automation_id)
    res = await db.execute(stmt)
    auto = res.scalar_one_or_none()
    if not auto:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Automation not found")

    await verify_workspace_access(workspace_id=auto.workspace_id, user=user, db=db)

    auto.status = "PAUSED"
    await db.commit()
    return {"id": str(auto.id), "status": auto.status}


@router.post("/{automation_id}/test")
async def dry_run_test_automation(
    automation_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Perform dry-run test execution without side effects."""
    stmt = select(Automation).where(Automation.id == automation_id)
    res = await db.execute(stmt)
    auto = res.scalar_one_or_none()
    if not auto:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Automation not found")

    await verify_workspace_access(workspace_id=auto.workspace_id, user=user, db=db)

    step_stmt = select(AutomationStep).where(AutomationStep.automation_id == auto.id).order_by(AutomationStep.position.asc())
    step_res = await db.execute(step_stmt)
    steps = step_res.scalars().all()

    simulated_steps = []
    for st in steps:
        simulated_steps.append({
            "step_id": str(st.id),
            "type": st.type,
            "simulated_status": "WOULD_RUN",
            "config": st.config,
        })

    return {
        "success": True,
        "automation_id": str(auto.id),
        "trigger_matched": True,
        "simulated_steps": simulated_steps,
        "message": "Dry run dry test complete. No side-effects or external webhooks were dispatched.",
    }


@router.get("/{automation_id}/runs", response_model=List[dict])
async def get_automation_runs(
    automation_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """List execution history runs for an automation."""
    stmt = select(Automation).where(Automation.id == automation_id)
    res = await db.execute(stmt)
    auto = res.scalar_one_or_none()
    if not auto:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Automation not found")

    await verify_workspace_access(workspace_id=auto.workspace_id, user=user, db=db)

    run_stmt = select(AutomationRun).where(AutomationRun.automation_id == auto.id).order_by(AutomationRun.created_at.desc()).limit(50)
    run_res = await db.execute(run_stmt)
    runs = run_res.scalars().all()

    out = []
    for r in runs:
        srun_stmt = select(AutomationStepRun).where(AutomationStepRun.automation_run_id == r.id)
        srun_res = await db.execute(srun_stmt)
        sruns = srun_res.scalars().all()
        out.append({
            "id": str(r.id),
            "workspace_id": str(r.workspace_id),
            "automation_id": str(r.automation_id),
            "event_id": str(r.event_id) if r.event_id else None,
            "status": r.status,
            "started_at": r.started_at.isoformat() if r.started_at else None,
            "completed_at": r.completed_at.isoformat() if r.completed_at else None,
            "error_message": r.error_message,
            "step_count": len(sruns),
            "created_at": r.created_at.isoformat(),
        })

    return out


@router.delete("/{automation_id}")
async def delete_automation(
    automation_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Delete automation workflow."""
    stmt = select(Automation).where(Automation.id == automation_id)
    res = await db.execute(stmt)
    auto = res.scalar_one_or_none()
    if not auto:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Automation not found")

    await verify_workspace_access(workspace_id=auto.workspace_id, user=user, db=db)

    await db.delete(auto)
    await db.commit()
    return {"message": "Automation deleted successfully"}
