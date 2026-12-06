"""Automation Engine Service — event evaluation, structured conditions, step execution.

Guarantees:
  * Tenant isolation: every entity lookup is scoped to the event's workspace.
  * Idempotency: an (automation, event) pair is only ever executed once, so queue
    retries / inline fallbacks cannot double-create tasks or deals.
  * Honest reporting: a step that could not act (missing lead, bad config) is
    recorded as SKIPPED instead of a false COMPLETED; runs with skips are PARTIAL.
  * Isolation: one automation failing never prevents the others from running.
"""

import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.models import (
    Automation,
    AutomationRun,
    AutomationStep,
    AutomationStepRun,
    Deal,
    Event,
    Lead,
    LeadStatus,
    LeadTag,
    PipelineStage,
    Task,
)
from app.services.n8n_service import N8nService
from app.services.webhook_service import WebhookService

logger = logging.getLogger(__name__)

MAX_EXECUTION_DEPTH = 5

DEFAULT_STAGES = ["Lead", "Qualified", "Proposal", "Negotiation", "Closed Won", "Closed Lost"]
VALID_TASK_PRIORITIES = {"LOW", "MEDIUM", "HIGH", "URGENT"}
LEAD_ENTITY_TYPES = {None, "", "LEAD", "EXTERNAL_LEAD"}


def _skip(action: str, reason: str) -> Dict[str, Any]:
    return {"action": action, "skipped": True, "reason": reason}


def _to_uuid(value: Any) -> Optional[UUID]:
    if not value:
        return None
    try:
        return value if isinstance(value, UUID) else UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        return None


class AutomationEngineService:
    """Core workflow automation evaluation and step execution engine."""

    # ------------------------------------------------------------------ conditions
    @staticmethod
    def _lookup(payload: Dict[str, Any], field: str) -> Any:
        if field in payload:
            return payload[field]
        curr: Any = payload
        for part in field.split("."):
            if isinstance(curr, dict):
                curr = curr.get(part)
            else:
                return None
        return curr

    @staticmethod
    def evaluate_condition(condition: Dict[str, Any], payload: Dict[str, Any]) -> bool:
        """Evaluate a single structured condition rule against event payload data."""
        field = condition.get("field")
        operator = condition.get("operator", "==")
        expected_val = condition.get("value")

        if not field:
            return True

        val = AutomationEngineService._lookup(payload or {}, field)
        if val is None:
            return False

        try:
            if operator == "==":
                return str(val).lower() == str(expected_val).lower()
            if operator == "!=":
                return str(val).lower() != str(expected_val).lower()
            if operator == ">=":
                return float(val) >= float(expected_val)
            if operator == "<=":
                return float(val) <= float(expected_val)
            if operator == ">":
                return float(val) > float(expected_val)
            if operator == "<":
                return float(val) < float(expected_val)
            if operator == "contains":
                return str(expected_val).lower() in str(val).lower()
            if operator == "in":
                if isinstance(expected_val, list):
                    return str(val).lower() in [str(x).lower() for x in expected_val]
                return str(val).lower() in str(expected_val).lower()
        except Exception as exc:
            logger.warning(f"[AutomationEngine] Condition error ({field} {operator} {expected_val}): {exc}")
            return False

        return False

    # ------------------------------------------------------------------ orchestration
    @staticmethod
    async def process_event(db: AsyncSession, event_id: UUID, current_depth: int = 1) -> List[UUID]:
        """Find active automations for an event, evaluate conditions and execute their steps."""
        if current_depth > MAX_EXECUTION_DEPTH:
            logger.warning(f"[AutomationEngine] Max execution depth ({MAX_EXECUTION_DEPTH}) reached for event {event_id}.")
            return []

        event = (await db.execute(select(Event).where(Event.id == event_id))).scalar_one_or_none()
        if not event:
            return []

        workspace_id = event.workspace_id
        event_payload = event.payload or {}

        automations = (
            await db.execute(
                select(Automation).where(
                    Automation.workspace_id == workspace_id,
                    Automation.status == "ACTIVE",
                    Automation.trigger_type == event.type,
                )
            )
        ).scalars().all()
        targets = [(a.id, a.name, dict(a.trigger_config or {})) for a in automations]

        run_ids: List[UUID] = []
        for auto_id, auto_name, trigger_cfg in targets:
            # Idempotency: never run the same automation twice for one event.
            already = (
                await db.execute(
                    select(func.count(AutomationRun.id)).where(
                        AutomationRun.automation_id == auto_id, AutomationRun.event_id == event_id
                    )
                )
            ).scalar()
            if already:
                logger.info(f"[AutomationEngine] '{auto_name}' already ran for event {event_id}; skipping.")
                continue

            if not all(
                AutomationEngineService.evaluate_condition(c, event_payload) for c in trigger_cfg.get("conditions", [])
            ):
                logger.info(f"[AutomationEngine] '{auto_name}' conditions did not match event {event_id}.")
                continue

            try:
                run_id = await AutomationEngineService._run_automation(db, auto_id, event)
                run_ids.append(run_id)
            except Exception as exc:  # never let one automation break the rest
                logger.exception(f"[AutomationEngine] Automation '{auto_name}' crashed on event {event_id}: {exc}")
                await db.rollback()

        event = (await db.execute(select(Event).where(Event.id == event_id))).scalar_one_or_none()
        if event:
            event.processed_at = datetime.utcnow()
            await db.commit()
        return run_ids

    @staticmethod
    async def _run_automation(db: AsyncSession, automation_id: UUID, event: Event) -> UUID:
        workspace_id = event.workspace_id
        run = AutomationRun(
            workspace_id=workspace_id,
            automation_id=automation_id,
            event_id=event.id,
            status="RUNNING",
            started_at=datetime.utcnow(),
        )
        db.add(run)
        await db.commit()
        run_id = run.id

        steps = (
            await db.execute(
                select(AutomationStep)
                .where(AutomationStep.automation_id == automation_id)
                .order_by(AutomationStep.position.asc())
            )
        ).scalars().all()
        step_defs = [(s.id, s.type, dict(s.config or {})) for s in steps]

        failed = False
        skipped_any = False
        error_msg: Optional[str] = None

        for step_id, step_type, step_cfg in step_defs:
            step_run = AutomationStepRun(
                automation_run_id=run_id,
                automation_step_id=step_id,
                status="RUNNING",
                input_summary=step_cfg,
                started_at=datetime.utcnow(),
            )
            db.add(step_run)
            await db.commit()
            step_run_id = step_run.id

            try:
                out = await AutomationEngineService._execute_step_action(db, workspace_id, step_type, step_cfg, event)
                outcome, err = ("SKIPPED" if out.get("skipped") else "COMPLETED"), None
            except Exception as exc:
                await db.rollback()
                out, outcome, err = None, "FAILED", str(exc)[:1000]

            sr = await db.get(AutomationStepRun, step_run_id)
            sr.status = outcome
            sr.output_summary = out
            sr.error_message = err
            sr.completed_at = datetime.utcnow()
            await db.commit()

            if outcome == "SKIPPED":
                skipped_any = True
            elif outcome == "FAILED":
                failed, error_msg = True, err
                break  # later steps usually depend on this one

        run = await db.get(AutomationRun, run_id)
        run.status = "FAILED" if failed else ("PARTIAL" if skipped_any else "COMPLETED")
        run.completed_at = datetime.utcnow()
        run.error_message = error_msg
        automation = await db.get(Automation, automation_id)
        if automation:
            automation.last_run_at = datetime.utcnow()
        await db.commit()
        return run_id

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _lead_id_for(event: Event) -> Optional[UUID]:
        payload = event.payload or {}
        explicit = _to_uuid(payload.get("lead_id"))
        if explicit:
            return explicit
        if event.entity_type in LEAD_ENTITY_TYPES:
            return _to_uuid(event.entity_id)
        return None

    @staticmethod
    async def _get_lead(db: AsyncSession, workspace_id: UUID, lead_id: Optional[UUID]) -> Optional[Lead]:
        if not lead_id:
            return None
        return (
            await db.execute(
                select(Lead)
                .options(selectinload(Lead.tags))
                .where(Lead.id == lead_id, Lead.workspace_id == workspace_id)
            )
        ).scalar_one_or_none()

    @staticmethod
    async def _resolve_stage(db: AsyncSession, workspace_id: UUID, name: Optional[str]) -> PipelineStage:
        stages = (
            await db.execute(
                select(PipelineStage)
                .where(PipelineStage.workspace_id == workspace_id)
                .order_by(PipelineStage.order_index.asc())
            )
        ).scalars().all()
        if not stages:
            stages = [PipelineStage(workspace_id=workspace_id, name=n, order_index=i) for i, n in enumerate(DEFAULT_STAGES)]
            db.add_all(stages)
            await db.flush()
        if name:
            wanted = str(name).strip().lower()
            for stage in stages:
                if stage.name.lower() == wanted:
                    return stage
        return stages[0]

    # ------------------------------------------------------------------ actions
    @staticmethod
    async def _execute_step_action(
        db: AsyncSession,
        workspace_id: UUID,
        step_type: str,
        cfg: Dict[str, Any],
        event: Event,
    ) -> Dict[str, Any]:
        """Execute one action. Returns a result dict; `skipped: True` marks a no-op."""
        payload = event.payload or {}
        lead_id = AutomationEngineService._lead_id_for(event)

        if step_type == "ADD_TAG":
            tag_name = (cfg.get("tag_name") or cfg.get("tag") or "").strip()
            if not tag_name:
                return _skip(step_type, "No tag name configured")
            lead = await AutomationEngineService._get_lead(db, workspace_id, lead_id)
            if not lead:
                return _skip(step_type, "Event has no lead in this workspace")
            tag = (
                await db.execute(select(LeadTag).where(LeadTag.workspace_id == workspace_id, LeadTag.name == tag_name))
            ).scalar_one_or_none()
            if not tag:
                tag = LeadTag(workspace_id=workspace_id, name=tag_name, color="#6366F1")
                db.add(tag)
                await db.flush()
            already = any(t.id == tag.id for t in lead.tags)
            if not already:
                lead.tags.append(tag)
            await db.commit()
            return {"action": step_type, "tag": tag_name, "lead_id": str(lead.id), "already_tagged": already}

        if step_type == "CHANGE_LEAD_STATUS":
            raw = str(cfg.get("status") or "").strip().upper()
            try:
                new_status = LeadStatus(raw)
            except ValueError:
                return _skip(step_type, f"Invalid lead status '{raw}'")
            lead = await AutomationEngineService._get_lead(db, workspace_id, lead_id)
            if not lead:
                return _skip(step_type, "Event has no lead in this workspace")
            previous = getattr(lead.status, "value", lead.status)
            lead.status = new_status
            await db.commit()
            return {"action": step_type, "lead_id": str(lead.id), "from": previous, "to": new_status.value}

        if step_type == "CREATE_TASK":
            lead = await AutomationEngineService._get_lead(db, workspace_id, lead_id)
            priority = str(cfg.get("priority", "HIGH")).upper()
            due_days = cfg.get("due_in_days")
            task = Task(
                workspace_id=workspace_id,
                lead_id=lead.id if lead else None,
                title=str(cfg.get("title") or f"Follow up: {event.type}")[:255],
                description=cfg.get("description") or f"Created automatically by event {event.type}",
                status="TODO",
                priority=priority if priority in VALID_TASK_PRIORITIES else "HIGH",
                due_date=datetime.utcnow() + timedelta(days=float(due_days)) if due_days not in (None, "") else None,
            )
            db.add(task)
            await db.commit()
            return {"action": step_type, "task_id": str(task.id), "title": task.title, "lead_id": str(lead.id) if lead else None}

        if step_type == "CREATE_DEAL":
            lead = await AutomationEngineService._get_lead(db, workspace_id, lead_id)
            if not lead:
                return _skip(step_type, "A deal needs a lead; event has none in this workspace")
            stage = await AutomationEngineService._resolve_stage(db, workspace_id, cfg.get("stage"))
            try:
                value = float(cfg.get("amount", cfg.get("value", 0)) or 0)
            except (TypeError, ValueError):
                value = 0.0
            title = str(cfg.get("title") or f"Opportunity — {lead.full_name or lead.email or 'New Prospect'}")[:255]
            deal = Deal(workspace_id=workspace_id, lead_id=lead.id, stage_id=stage.id, title=title, value=value)
            db.add(deal)
            await db.commit()
            return {"action": step_type, "deal_id": str(deal.id), "title": title, "value": value, "stage": stage.name}

        if step_type == "TRIGGER_N8N":
            path = cfg.get("webhook_path") or cfg.get("n8n_webhook_url") or "outreach-automation"
            ok, status_code, res_data = await N8nService.trigger_workflow(
                webhook_path_or_url=path,
                payload={"event_id": str(event.id), "event_type": event.type, "workspace_id": str(workspace_id), "payload": payload},
            )
            if not ok:
                raise RuntimeError(f"n8n workflow trigger failed (HTTP {status_code})")
            return {"action": step_type, "success": True, "status_code": status_code, "response": res_data}

        if step_type == "SEND_WEBHOOK":
            target_url = cfg.get("url")
            if not target_url:
                return _skip(step_type, "No webhook URL configured")
            ok, status_code, msg = await WebhookService.deliver_webhook(
                target_url=target_url,
                secret_or_encrypted=cfg.get("secret", "default_secret"),
                event_id=str(event.id),
                event_type=event.type,
                workspace_id=str(workspace_id),
                payload=payload,
                allow_dev_localhost=True,
            )
            if not ok:
                raise RuntimeError(f"Webhook delivery failed (HTTP {status_code}): {msg}")
            return {"action": step_type, "url": target_url, "success": True, "status_code": status_code}

        return _skip(step_type, f"Unsupported action type '{step_type}'")
