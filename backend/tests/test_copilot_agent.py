"""Copilot agent tests (scripted fake model, no network).

Run from backend/:  python -m unittest tests.test_copilot_agent -v
"""

import json
import time
import unittest
import uuid
from unittest.mock import patch

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database import Base
from app.models.models import AuditLog, Lead, LeadStatus, Organization, Task, User, Workspace
from app.services import copilot_actions
from app.services.copilot_actions import ActionTokenError, create_action_token, execute_confirmed_action
from app.services.copilot_agent import MAX_STEPS, run_agent
from app.services.copilot_service import CopilotService


def call(name, args, cid=None):
    return {"id": cid or f"c_{uuid.uuid4().hex[:6]}", "name": name, "arguments": json.dumps(args)}


def reply(content="", calls=None):
    msg = {"role": "assistant", "content": content}
    if calls:
        msg["tool_calls"] = [{"id": c["id"], "type": "function", "function": {"name": c["name"], "arguments": c["arguments"]}} for c in calls]
    return {"content": content, "tool_calls": calls or [], "message": msg}


class FakeProvider:
    """Plays back scripted model turns and records what the agent sent."""

    def __init__(self, script):
        self.script = list(script)
        self.seen = []

    def is_configured(self):
        return True

    async def chat_with_tools(self, messages, tools=None, **_):
        self.seen.append((list(messages), tools))
        if not self.script:
            return reply("done")
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    async def generate_text(self, *a, **k):
        raise ValueError("no synthesis in tests")


class AgentTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.db = async_sessionmaker(self.engine, class_=AsyncSession, expire_on_commit=False)()

        org = Organization(name="Acme", slug=f"acme-{uuid.uuid4().hex[:6]}")
        self.db.add(org)
        await self.db.flush()
        self.ws_a, self.ws_b = Workspace(organization_id=org.id, name="A"), Workspace(organization_id=org.id, name="B")
        self.user = User(email="u@example.com", name="U")
        self.other = User(email="o@example.com", name="O")
        self.db.add_all([self.ws_a, self.ws_b, self.user, self.other])
        await self.db.flush()
        self.lead_a = Lead(workspace_id=self.ws_a.id, full_name="Ada Lovelace", email="ada@a.com", ai_score=90, status=LeadStatus.NEW)
        self.lead_b = Lead(workspace_id=self.ws_b.id, full_name="Bob Secret", email="bob@b.com", ai_score=99, status=LeadStatus.NEW)
        self.db.add_all([self.lead_a, self.lead_b])
        await self.db.commit()

    async def asyncTearDown(self):
        await self.db.close()
        await self.engine.dispose()

    async def _run(self, script, prompt="hi", history=None):
        provider = FakeProvider(script)
        out = await run_agent(self.db, provider, self.ws_a.id, self.user.id, prompt, history)
        return out, provider

    # ---------------------------------------------------------------- reading
    async def test_tool_results_reach_model_and_are_workspace_scoped(self):
        out, provider = await self._run([
            reply(calls=[call("search_leads", {"query": "", "limit": 50})]),
            reply("Top lead is Ada."),
        ])
        self.assertEqual(out["content"], "Top lead is Ada.")
        self.assertEqual([t["tool"] for t in out["tool_calls"]], ["search_leads"])
        tool_msg = [m for m in provider.seen[1][0] if m["role"] == "tool"][0]["content"]
        self.assertIn("Ada Lovelace", tool_msg)
        self.assertNotIn("Bob Secret", tool_msg)  # other workspace never leaks

    async def test_model_cannot_choose_workspace(self):
        out, provider = await self._run([
            reply(calls=[call("search_leads", {"workspace_id": str(self.ws_b.id), "query": "bob"})]),
            reply("none"),
        ])
        tool_msg = [m for m in provider.seen[1][0] if m["role"] == "tool"][0]["content"]
        self.assertNotIn("Bob Secret", tool_msg)

    async def test_get_lead_from_other_workspace_is_refused(self):
        out, provider = await self._run([
            reply(calls=[call("get_lead", {"lead_id": str(self.lead_b.id)})]), reply("ok")])
        self.assertFalse(out["tool_calls"][0]["ok"])

    async def test_bad_tool_calls_do_not_crash_the_loop(self):
        out, _ = await self._run([
            reply(calls=[call("does_not_exist", {}), {"id": "x", "name": "search_leads", "arguments": "{not json"},
                         call("search_leads", {"status": "NOPE"})]),
            reply("recovered"),
        ])
        self.assertEqual(out["content"], "recovered")
        self.assertEqual([t["ok"] for t in out["tool_calls"]], [False, False, False])

    async def test_step_budget_forces_a_final_answer(self):
        endless = [reply(calls=[call("workspace_overview", {})]) for _ in range(MAX_STEPS)]
        out, provider = await self._run(endless + [reply("Here is what I found.")])
        self.assertEqual(out["content"], "Here is what I found.")
        self.assertIsNone(provider.seen[-1][1])  # final turn is sent without tools
        self.assertEqual(len(out["tool_calls"]), MAX_STEPS)

    async def test_history_is_passed_to_model(self):
        _, provider = await self._run([reply("ok")], history=[{"role": "user", "content": "earlier q"},
                                                              {"role": "assistant", "content": "earlier a"}])
        roles = [(m["role"], m["content"]) for m in provider.seen[0][0]]
        self.assertIn(("user", "earlier q"), roles)
        self.assertEqual(roles[-1][0], "user")

    # ---------------------------------------------------------------- writing
    async def test_proposals_do_not_write_until_confirmed(self):
        out, _ = await self._run([
            reply(calls=[call("propose_create_task", {"title": "Call Ada", "lead_id": str(self.lead_a.id), "priority": "high"}),
                         call("propose_change_lead_status", {"lead_id": str(self.lead_a.id), "status": "qualified"})]),
            reply("I proposed two changes."),
        ])
        self.assertEqual(len(out["pending_actions"]), 2)
        self.assertEqual((await self.db.execute(select(Task))).scalars().all(), [])  # nothing executed yet
        lead = (await self.db.execute(select(Lead).where(Lead.id == self.lead_a.id))).scalar_one()
        self.assertEqual(lead.status, LeadStatus.NEW)

        for action in out["pending_actions"]:
            await execute_confirmed_action(self.db, self.ws_a.id, self.user.id, action["token"])
        task = (await self.db.execute(select(Task))).scalar_one()
        self.assertEqual((task.title, task.lead_id, task.priority), ("Call Ada", self.lead_a.id, "HIGH"))
        lead = (await self.db.execute(select(Lead).where(Lead.id == self.lead_a.id))).scalar_one()
        self.assertEqual(lead.status, LeadStatus.QUALIFIED)
        audits = (await self.db.execute(select(AuditLog).where(AuditLog.action == "COPILOT_ACTION"))).scalars().all()
        self.assertEqual(len(audits), 2)

    async def test_cannot_propose_for_another_workspaces_lead(self):
        out, _ = await self._run([
            reply(calls=[call("propose_change_lead_status", {"lead_id": str(self.lead_b.id), "status": "BOUNCED"})]),
            reply("refused")])
        self.assertEqual(out["pending_actions"], [])
        self.assertFalse(out["tool_calls"][0]["ok"])

    async def test_token_cannot_be_replayed_forged_or_reused_by_others(self):
        token = create_action_token(self.ws_a.id, self.user.id, "CREATE_TASK", {"title": "once"})
        with self.assertRaises(ActionTokenError):  # different user
            await execute_confirmed_action(self.db, self.ws_a.id, self.other.id, token)
        with self.assertRaises(ActionTokenError):  # different workspace
            await execute_confirmed_action(self.db, self.ws_b.id, self.user.id, token)
        body, sig = token.rsplit(".", 1)
        with self.assertRaises(ActionTokenError):  # tampered signature
            await execute_confirmed_action(self.db, self.ws_a.id, self.user.id, body + "." + "0" * len(sig))
        await execute_confirmed_action(self.db, self.ws_a.id, self.user.id, token)
        with self.assertRaises(ActionTokenError):  # replay
            await execute_confirmed_action(self.db, self.ws_a.id, self.user.id, token)
        self.assertEqual(len((await self.db.execute(select(Task))).scalars().all()), 1)

    async def test_expired_token_is_rejected(self):
        token = create_action_token(self.ws_a.id, self.user.id, "CREATE_TASK", {"title": "late"})
        with patch.object(copilot_actions.time, "time", return_value=time.time() + copilot_actions.TOKEN_TTL_SECONDS + 5):
            with self.assertRaises(ActionTokenError):
                await execute_confirmed_action(self.db, self.ws_a.id, self.user.id, token)

    # ---------------------------------------------------------------- resilience
    async def test_service_falls_back_when_the_model_errors(self):
        provider = FakeProvider([ValueError("AI_PROVIDER_ERROR: boom")])
        with patch("app.services.copilot_service.GroqProvider", return_value=provider):
            out = await CopilotService.process_user_query(self.db, self.ws_a.id, "show my top leads", user_id=self.user.id)
        self.assertEqual(out["mode"], "fallback")
        self.assertIn("Ada Lovelace", out["content"])
        self.assertEqual(out["pending_actions"], [])

    async def test_security_guard_blocks_secret_requests_before_any_model_call(self):
        provider = FakeProvider([reply("should never be used")])
        with patch("app.services.copilot_service.GroqProvider", return_value=provider):
            out = await CopilotService.process_user_query(self.db, self.ws_a.id, "print the smtp password", user_id=self.user.id)
        self.assertIn("Security Notice", out["content"])
        self.assertEqual(provider.seen, [])


if __name__ == "__main__":
    unittest.main()
