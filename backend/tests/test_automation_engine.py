"""Automation engine tests — run with: python -m unittest tests.test_automation_engine -v (from backend/)."""

import unittest
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database import Base
from app.models.models import (
    Automation, AutomationRun, AutomationStep, AutomationStepRun, Deal, Event, Lead, LeadStatus,
    Organization, Task, Workspace,
)
from app.services.automation_engine import AutomationEngineService as Engine


class ConditionTests(unittest.TestCase):
    def test_operators_and_nested_fields(self):
        payload = {"score": 82, "lead": {"title": "VP Sales"}, "source": "CSV"}
        ev = Engine.evaluate_condition
        self.assertTrue(ev({"field": "score", "operator": ">=", "value": 80}, payload))
        self.assertFalse(ev({"field": "score", "operator": "<", "value": 80}, payload))
        self.assertTrue(ev({"field": "lead.title", "operator": "contains", "value": "sales"}, payload))
        self.assertTrue(ev({"field": "source", "operator": "in", "value": ["csv", "api"]}, payload))
        self.assertFalse(ev({"field": "missing", "operator": "==", "value": "x"}, payload))
        self.assertTrue(ev({}, payload))  # empty condition passes


class EngineTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.maker = async_sessionmaker(self.engine, class_=AsyncSession, expire_on_commit=False)
        self.db = self.maker()

        org = Organization(name="Acme", slug=f"acme-{uuid.uuid4().hex[:6]}")
        self.db.add(org)
        await self.db.flush()
        self.ws_a = Workspace(organization_id=org.id, name="A")
        self.ws_b = Workspace(organization_id=org.id, name="B")
        self.db.add_all([self.ws_a, self.ws_b])
        await self.db.flush()
        self.lead = Lead(workspace_id=self.ws_a.id, first_name="Ada", last_name="Lovelace",
                         full_name="Ada Lovelace", email="ada@example.com", status=LeadStatus.NEW)
        self.db.add(self.lead)
        await self.db.commit()

    async def asyncTearDown(self):
        await self.db.close()
        await self.engine.dispose()

    async def _automation(self, workspace, trigger, steps, conditions=None):
        auto = Automation(workspace_id=workspace.id, name=f"auto-{trigger}", status="ACTIVE",
                          trigger_type=trigger, trigger_config={"conditions": conditions or []})
        self.db.add(auto)
        await self.db.flush()
        for i, (stype, cfg) in enumerate(steps, start=1):
            self.db.add(AutomationStep(automation_id=auto.id, position=i, type=stype, config=cfg))
        await self.db.commit()
        return auto

    async def _event(self, workspace, etype, lead_id, payload=None):
        ev = Event(workspace_id=workspace.id, type=etype, entity_type="LEAD", entity_id=lead_id,
                   payload={"lead_id": str(lead_id), **(payload or {})})
        self.db.add(ev)
        await self.db.commit()
        return ev

    async def test_full_workflow_creates_real_records(self):
        await self._automation(self.ws_a, "LEAD_QUALIFIED", [
            ("ADD_TAG", {"tag_name": "Hot Lead"}),
            ("CHANGE_LEAD_STATUS", {"status": "qualified"}),
            ("CREATE_TASK", {"title": "Call now", "priority": "urgent", "due_in_days": 2}),
            ("CREATE_DEAL", {"title": "Big deal", "amount": 12000, "stage": "Qualified"}),
        ])
        ev = await self._event(self.ws_a, "LEAD_QUALIFIED", self.lead.id, {"score": 91})
        run_ids = await Engine.process_event(self.db, ev.id)

        self.assertEqual(len(run_ids), 1)
        run = await self.db.get(AutomationRun, run_ids[0])
        self.assertEqual(run.status, "COMPLETED", run.error_message)

        lead = (await self.db.execute(select(Lead).where(Lead.id == self.lead.id))).scalar_one()
        self.assertEqual(lead.status, LeadStatus.QUALIFIED)
        task = (await self.db.execute(select(Task))).scalar_one()
        self.assertEqual((task.priority, task.lead_id), ("URGENT", self.lead.id))
        self.assertIsNotNone(task.due_date)
        deal = (await self.db.execute(select(Deal))).scalar_one()
        self.assertEqual((deal.title, deal.value, deal.lead_id), ("Big deal", 12000.0, self.lead.id))

    async def test_same_event_is_processed_once(self):
        await self._automation(self.ws_a, "LEAD_CREATED", [("CREATE_TASK", {"title": "Once"})])
        ev = await self._event(self.ws_a, "LEAD_CREATED", self.lead.id)
        first = await Engine.process_event(self.db, ev.id)
        second = await Engine.process_event(self.db, ev.id)
        self.assertEqual((len(first), len(second)), (1, 0))
        self.assertEqual(len((await self.db.execute(select(Task))).scalars().all()), 1)

    async def test_conditions_gate_execution(self):
        await self._automation(self.ws_a, "LEAD_QUALIFIED", [("CREATE_TASK", {"title": "x"})],
                               conditions=[{"field": "score", "operator": ">=", "value": 80}])
        low = await self._event(self.ws_a, "LEAD_QUALIFIED", self.lead.id, {"score": 40})
        self.assertEqual(await Engine.process_event(self.db, low.id), [])
        self.assertEqual((await self.db.execute(select(Task))).scalars().all(), [])

    async def test_cannot_act_on_another_workspaces_lead(self):
        """An event in workspace B pointing at workspace A's lead must not mutate it."""
        await self._automation(self.ws_b, "LEAD_CREATED", [
            ("ADD_TAG", {"tag_name": "stolen"}), ("CHANGE_LEAD_STATUS", {"status": "BOUNCED"}),
            ("CREATE_DEAL", {"title": "leak"}),
        ])
        ev = await self._event(self.ws_b, "LEAD_CREATED", self.lead.id)
        run_ids = await Engine.process_event(self.db, ev.id)

        run = await self.db.get(AutomationRun, run_ids[0])
        self.assertEqual(run.status, "PARTIAL")
        steps = (await self.db.execute(select(AutomationStepRun))).scalars().all()
        self.assertTrue(all(s.status == "SKIPPED" for s in steps))
        lead = (await self.db.execute(select(Lead).where(Lead.id == self.lead.id))).scalar_one()
        self.assertEqual(lead.status, LeadStatus.NEW)
        self.assertEqual((await self.db.execute(select(Deal))).scalars().all(), [])

    async def test_bad_config_is_skipped_not_faked_as_success(self):
        await self._automation(self.ws_a, "LEAD_CREATED", [
            ("CHANGE_LEAD_STATUS", {"status": "NOT_A_STATUS"}),
            ("SEND_WEBHOOK", {}),
            ("MAKE_COFFEE", {}),
        ])
        ev = await self._event(self.ws_a, "LEAD_CREATED", self.lead.id)
        run_ids = await Engine.process_event(self.db, ev.id)
        run = await self.db.get(AutomationRun, run_ids[0])
        self.assertEqual(run.status, "PARTIAL")
        steps = (await self.db.execute(select(AutomationStepRun))).scalars().all()
        self.assertEqual([s.status for s in steps], ["SKIPPED"] * 3)

    async def test_failing_step_stops_run_but_not_other_automations(self):
        await self._automation(self.ws_a, "LEAD_CREATED", [("TRIGGER_N8N", {"webhook_path": "http://127.0.0.1:9/none"}),
                                                          ("CREATE_TASK", {"title": "never"})])
        await self._automation(self.ws_a, "LEAD_CREATED", [("CREATE_TASK", {"title": "still runs"})])
        ev = await self._event(self.ws_a, "LEAD_CREATED", self.lead.id)
        run_ids = await Engine.process_event(self.db, ev.id)
        self.assertEqual(len(run_ids), 2)
        runs = [await self.db.get(AutomationRun, r) for r in run_ids]
        statuses = sorted(r.status for r in runs)
        self.assertEqual(statuses, ["COMPLETED", "FAILED"])
        titles = [t.title for t in (await self.db.execute(select(Task))).scalars().all()]
        self.assertEqual(titles, ["still runs"])


if __name__ == "__main__":
    unittest.main()
