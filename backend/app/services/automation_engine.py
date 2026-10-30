"""Automation Engine Service — Event evaluation, structured conditions, step execution & loop protection."""

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.models import (
    Automation,
    AutomationRun,
    AutomationStep,
    AutomationStepRun,
    Event,
    Lead,
    LeadStatus,
    LeadTag,
    Deal,
    Task,
    CampaignLead,
)
from app.services.n8n_service import N8nService
from app.services.webhook_service import WebhookService

logger = logging.getLogger(__name__)

MAX_EXECUTION_DEPTH = 5


class AutomationEngineService:
    """Core workflow automation evaluation and step execution engine."""

    @staticmethod
    def evaluate_condition(condition: Dict[str, Any], payload: Dict[str, Any]) -> bool:
        """Evaluate a single structured condition rule against event payload data."""
        field = condition.get("field")
        operator = condition.get("operator", "==")
        expected_val = condition.get("value")

        if not field:
            return True

        val = payload.get(field)
        if val is None and "." in field:
            # Support nested dict lookup e.g. lead.score
            parts = field.split(".")
            curr = payload
            for p in parts:
                if isinstance(curr, dict):
                    curr = curr.get(p)
                else:
                    curr = None
                    break
            val = curr

        if val is None:
            return False

        try:
            if operator == "==":
                return str(val).lower() == str(expected_val).lower()
            elif operator == "!=":
                return str(val).lower() != str(expected_val).lower()
            elif operator == ">=":
                return float(val) >= float(expected_val)
            elif operator == "<=":
                return float(val) <= float(expected_val)
            elif operator == ">":
                return float(val) > float(expected_val)
            elif operator == "<":
                return float(val) < float(expected_val)
            elif operator == "contains":
                return str(expected_val).lower() in str(val).lower()
            elif operator == "in":
                if isinstance(expected_val, list):
                    return val in expected_val
                return str(val) in str(expected_val)
        except Exception as exc:
            logger.warning(f"[AutomationEngine] Condition evaluation error ({field} {operator} {expected_val}): {exc}")
            return False

        return False

    @staticmethod
    async def process_event(db: AsyncSession, event_id: UUID, current_depth: int = 1) -> List[UUID]:
        """Find active automations for event, evaluate conditions, and queue/execute action steps."""
        if current_depth > MAX_EXECUTION_DEPTH:
            logger.warning(f"[AutomationEngine] Loop prevention triggered! Maximum execution depth ({MAX_EXECUTION_DEPTH}) reached for event {event_id}.")
            return []

        stmt = select(Event).where(Event.id == event_id)
        res = await db.execute(stmt)
        event = res.scalar_one_or_none()
        if not event:
            return []

        # Find active automations in workspace matching event type
        auto_stmt = (
            select(Automation)
            .where(
                Automation.workspace_id == event.workspace_id,
                Automation.status == "ACTIVE",
                Automation.trigger_type == event.type,
            )
        )
        auto_res = await db.execute(auto_stmt)
        automations = auto_res.scalars().all()

        run_ids = []
        for auto in automations:
            # Evaluate trigger config / filter conditions if present
            trigger_cfg = auto.trigger_config or {}
            conditions = trigger_cfg.get("conditions", [])
            conditions_pass = True
            for cond in conditions:
                if not AutomationEngineService.evaluate_condition(cond, event.payload):
                    conditions_pass = False
                    break

            if not conditions_pass:
                logger.info(f"[AutomationEngine] Automation '{auto.name}' trigger conditions did not match for event {event.id}.")
                continue

            # Create AutomationRun record
            run = AutomationRun(
                workspace_id=event.workspace_id,
                automation_id=auto.id,
                event_id=event.id,
                status="RUNNING",
                started_at=datetime.utcnow(),
            )
            db.add(run)
            await db.commit()
            await db.refresh(run)
            run_ids.append(run.id)

            # Fetch steps ordered by position
            step_stmt = (
                select(AutomationStep)
                .where(AutomationStep.automation_id == auto.id)
                .order_by(AutomationStep.position.asc())
            )
            step_res = await db.execute(step_stmt)
            steps = step_res.scalars().all()

            run_failed = False
            error_msg = None

            for step in steps:
                step_run = AutomationStepRun(
                    automation_run_id=run.id,
                    automation_step_id=step.id,
                    status="RUNNING",
                    input_summary=step.config,
                    started_at=datetime.utcnow(),
                )
                db.add(step_run)
                await db.commit()
                await db.refresh(step_run)

                try:
                    out = await AutomationEngineService._execute_step_action(
                        db=db,
                        workspace_id=event.workspace_id,
                        step=step,
                        event=event,
                    )
                    step_run.status = "COMPLETED"
                    step_run.output_summary = out
                    step_run.completed_at = datetime.utcnow()
                except Exception as exc:
                    run_failed = True
                    error_msg = str(exc)
                    step_run.status = "FAILED"
                    step_run.error_message = error_msg
                    step_run.completed_at = datetime.utcnow()
                    await db.commit()
                    break

                await db.commit()

            run.status = "FAILED" if run_failed else "COMPLETED"
            run.completed_at = datetime.utcnow()
            run.error_message = error_msg
            auto.last_run_at = datetime.utcnow()
            await db.commit()

        event.processed_at = datetime.utcnow()
        await db.commit()

        return run_ids

    @staticmethod
    async def _execute_step_action(
        db: AsyncSession,
        workspace_id: UUID,
        step: AutomationStep,
        event: Event,
    ) -> Dict[str, Any]:
        """Execute specific action type for an automation step."""
        action_type = step.type
        cfg = step.config or {}
        payload = event.payload or {}
        entity_id = event.entity_id or payload.get("lead_id") or payload.get("deal_id")

        if action_type == "ADD_TAG":
            tag_name = cfg.get("tag_name") or cfg.get("tag")
            if entity_id and tag_name:
                lead_stmt = select(Lead).where(Lead.id == UUID(str(entity_id)))
                lead_res = await db.execute(lead_stmt)
                lead = lead_res.scalar_one_or_none()
                if lead:
                    tag_stmt = select(LeadTag).where(LeadTag.workspace_id == workspace_id, LeadTag.name == tag_name)
                    tag_res = await db.execute(tag_stmt)
                    tag = tag_res.scalar_one_or_none()
                    if not tag:
                        tag = LeadTag(workspace_id=workspace_id, name=tag_name, color="#6366F1")
                        db.add(tag)
                        await db.commit()
                        await db.refresh(tag)
                    if tag not in lead.tags:
                        lead.tags.append(tag)
                        await db.commit()
                    return {"action": "ADD_TAG", "tag": tag_name, "lead_id": str(lead.id)}

        elif action_type == "CHANGE_LEAD_STATUS":
            new_status = cfg.get("status")
            if entity_id and new_status:
                lead_stmt = select(Lead).where(Lead.id == UUID(str(entity_id)))
                lead_res = await db.execute(lead_stmt)
                lead = lead_res.scalar_one_or_none()
                if lead:
                    lead.status = new_status
                    await db.commit()
                    return {"action": "CHANGE_LEAD_STATUS", "new_status": new_status, "lead_id": str(lead.id)}

        elif action_type == "CREATE_TASK":
            title = cfg.get("title", f"Automation Task for {event.type}")
            description = cfg.get("description", f"Generated automatically by event {event.type}")
            task = Task(
                workspace_id=workspace_id,
                title=title,
                description=description,
                status="TODO",
                priority=cfg.get("priority", "HIGH"),
                lead_id=UUID(str(entity_id)) if entity_id else None,
            )
            db.add(task)
            await db.commit()
            await db.refresh(task)
            return {"action": "CREATE_TASK", "task_id": str(task.id), "title": title}

        elif action_type == "CREATE_DEAL":
            title = cfg.get("title", f"Opportunity — {payload.get('company_name', 'New Prospect')}")
            amount = float(cfg.get("amount", 5000.0))
            deal = Deal(
                workspace_id=workspace_id,
                lead_id=UUID(str(entity_id)) if entity_id else None,
                title=title,
                amount=amount,
                stage=cfg.get("stage", "LEAD"),
                status="OPEN",
            )
            db.add(deal)
            await db.commit()
            await db.refresh(deal)
            return {"action": "CREATE_DEAL", "deal_id": str(deal.id), "title": title, "amount": amount}

        elif action_type == "TRIGGER_N8N":
            webhook_path = cfg.get("webhook_path") or cfg.get("n8n_webhook_url") or "outreach-automation"
            ok, status_code, res_data = await N8nService.trigger_workflow(
                webhook_path_or_url=webhook_path,
                payload={"event_id": str(event.id), "event_type": event.type, "workspace_id": str(workspace_id), "payload": payload},
            )
            return {"action": "TRIGGER_N8N", "success": ok, "status_code": status_code, "response": res_data}

        elif action_type == "SEND_WEBHOOK":
            target_url = cfg.get("url")
            if target_url:
                ok, status_code, msg = await WebhookService.deliver_webhook(
                    target_url=target_url,
                    secret_or_encrypted=cfg.get("secret", "default_secret"),
                    event_id=str(event.id),
                    event_type=event.type,
                    workspace_id=str(workspace_id),
                    payload=payload,
                    allow_dev_localhost=True,
                )
                return {"action": "SEND_WEBHOOK", "url": target_url, "success": ok, "status_code": status_code}

        return {"action": action_type, "status": "executed"}
