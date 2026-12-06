"""Stage 3 tests: the AI reply agent (drafting, safety guards, auto-send, opt-outs, stopping sequences, approval API).
Run from backend/:  python -m unittest tests.test_reply_agent -v
"""

import os
import tempfile
import unittest
import unittest.mock
import uuid
from datetime import datetime, timedelta

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import get_settings
from app.database import Base, get_db
from app.main import app
from app.models.models import (
    AgentPolicy, Campaign, CampaignLead, CampaignStatus, Email, EmailAnalysis, EmailMessage, EmailStatus, Lead, LeadStatus, Mailbox,
    MemberRole, Organization, OrganizationMember, ReplyDraft, SuppressionList, User, Workspace, WorkspaceOutreachSettings,
)
from app.services import reply_agent as ra
from app.services import send_providers as sp


def make_send():
    sent = []

    def send(cfg, messages, limiter):
        sent.extend(messages)
        return [sp.SendResult(m.id, sp.SENT, message_id="<out@test>") for m in messages]

    send.sent = sent
    return send


def make_draft_fn(body="Happy to help. Book a time: https://cal.test/acme", confidence=0.93, needs_human=False, reason=""):
    calls = []

    async def draft(ctx):
        calls.append(ctx)
        return {"body": body, "confidence": confidence, "needs_human": needs_human, "reason": reason, "model": "test-model"}

    draft.calls = calls
    return draft


class AgentTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{self._tmp.name}", connect_args={"timeout": 60})
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.maker = async_sessionmaker(self.engine, class_=AsyncSession, expire_on_commit=False)
        self.settings = get_settings()
        self._saved = (self.settings.bulk_smtp_host, self.settings.bulk_rate_per_second)
        self.settings.bulk_smtp_host, self.settings.bulk_rate_per_second = "", 0
        self._dev = unittest.mock.patch.object(sp, "is_development_mode", return_value=True)
        self._dev.start()

        async with self.maker() as db:
            org = Organization(name="Acme", slug=f"acme-{uuid.uuid4().hex[:6]}")
            db.add(org)
            await db.flush()
            ws = Workspace(organization_id=org.id, name="W")
            user = User(email=f"owner-{uuid.uuid4().hex[:6]}@acme.test", name="Owner")
            db.add_all([ws, user])
            await db.flush()
            db.add(OrganizationMember(organization_id=org.id, user_id=user.id, role=MemberRole.OWNER))
            mb = Mailbox(workspace_id=ws.id, display_name="Sales", from_name="Sales Team", email="sales@acme.test")
            lead = Lead(workspace_id=ws.id, first_name="Pat", email="pat@prospect.test", status=LeadStatus.CONTACTED)
            camp = Campaign(workspace_id=ws.id, name="Outbound", status=CampaignStatus.ACTIVE)
            db.add_all([mb, lead, camp])
            await db.flush()
            db.add(CampaignLead(workspace_id=ws.id, campaign_id=camp.id, lead_id=lead.id, status="WAITING", current_step=2))
            db.add(WorkspaceOutreachSettings(workspace_id=ws.id, sender_name="Sam from Acme", default_signature="-- Sam, Acme"))
            await db.commit()
            self.ws_id, self.mb_id, self.lead_id, self.user_email, self.user_id = ws.id, mb.id, lead.id, user.email, user.id

    async def asyncTearDown(self):
        self._dev.stop()
        app.dependency_overrides.pop(get_db, None)
        self.settings.bulk_smtp_host, self.settings.bulk_rate_per_second = self._saved
        await self.engine.dispose()
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    async def policy(self, **kw):
        async with self.maker() as db:
            db.add(AgentPolicy(workspace_id=self.ws_id, company_context=kw.pop("company_context", "Acme sells widgets. Book: https://cal.test/acme"), **kw))
            await db.commit()

    async def inbound(self, subject="Re: Quick question", body="Sounds interesting, can we talk Tuesday?", from_email="pat@prospect.test", intent="MEETING_REQUEST",
                      sentiment="POSITIVE", priority="MEETING_REQUEST", analysis_kw=None, **msg_kw) -> uuid.UUID:
        async with self.maker() as db:
            m = EmailMessage(workspace_id=self.ws_id, mailbox_id=self.mb_id, provider_message_id=uuid.uuid4().hex, thread_id="<t1@acme.test>", from_email=from_email,
                             from_name="Pat", to_emails=["sales@acme.test"], subject=subject, body_text=body, folder="INBOX", message_date=datetime.utcnow(),
                             message_id_header="<in1@prospect.test>", **msg_kw)
            db.add(m)
            await db.flush()
            kw = dict(meeting_requested=intent == "MEETING_REQUEST", positive_reply=sentiment == "POSITIVE", questions=[], recommended_response="Canned reply.")
            kw.update(analysis_kw or {})
            db.add(EmailAnalysis(workspace_id=self.ws_id, email_message_id=m.id, intent=intent, sentiment=sentiment, priority=priority, confidence_score=0.9, **kw))
            await db.commit()
            return m.id

    async def run_agent(self, msg_id, draft_fn=None, send=None):
        async with self.maker() as db:
            return await ra.process_inbound(db, msg_id, session_factory=self.maker, draft_fn=draft_fn or make_draft_fn(), send_fn=send or make_send())

    async def one(self, model, **where):
        async with self.maker() as db:
            return (await db.execute(select(model).filter_by(**where))).scalars().first()

    # ------------------------------------------------------------------ modes
    async def test_approval_mode_drafts_but_never_sends(self):
        await self.policy(mode="APPROVAL")
        send = make_send()
        draft = await self.run_agent(await self.inbound(), send=send)
        self.assertEqual(draft.status, "PENDING_APPROVAL")
        self.assertEqual(send.sent, [])
        self.assertIn("-- Sam, Acme", draft.body)             # workspace signature appended
        self.assertEqual(draft.subject, "Re: Quick question")
        self.assertIsNone(await self.one(Email, category="agent_reply"))

    async def test_default_without_policy_is_draft_only(self):
        send = make_send()
        draft = await self.run_agent(await self.inbound(), send=send)
        self.assertEqual((draft.status, send.sent), ("PENDING_APPROVAL", []))

    async def test_each_message_is_handled_once(self):
        await self.policy()
        mid = await self.inbound()
        fn = make_draft_fn()
        await self.run_agent(mid, draft_fn=fn)
        self.assertIsNone(await self.run_agent(mid, draft_fn=fn))
        self.assertEqual(len(fn.calls), 1)

    async def test_auto_mode_sends_safe_reply_threaded_and_updates_crm(self):
        await self.policy(mode="AUTO")
        send = make_send()
        draft = await self.run_agent(await self.inbound(), send=send)
        self.assertEqual((draft.status, draft.auto_sent, draft.reason), ("SENT", True, None))
        self.assertEqual(len(send.sent), 1)
        out = send.sent[0]
        self.assertEqual((out.to_email, out.from_email, out.from_name), ("pat@prospect.test", "sales@acme.test", "Sales Team"))
        self.assertEqual(out.in_reply_to, "<in1@prospect.test>")  # lands in the same thread
        self.assertIn("<t1@acme.test>", out.references)
        email = await self.one(Email, category="agent_reply")
        self.assertEqual((email.status, email.priority), (EmailStatus.SENT, 5))
        self.assertEqual((await self.one(Lead, id=self.lead_id)).status, LeadStatus.INTERESTED)
        self.assertEqual((await self.one(CampaignLead, lead_id=self.lead_id)).status, "REPLIED")  # follow-ups stop
        self.assertIsNotNone(await self.one(EmailMessage, folder="SENT"))

    async def test_draft_receives_grounding_context(self):
        await self.policy(company_context="Acme sells widgets.", tone="playful")
        fn = make_draft_fn()
        await self.run_agent(await self.inbound(body="Hi, interested!\n\nOn Mon, Sam wrote:\n> old quoted text"), draft_fn=fn)
        ctx = fn.calls[0]
        self.assertEqual((ctx["company_context"], ctx["tone"], ctx["sender_name"]), ("Acme sells widgets.", "playful", "Sam from Acme"))
        self.assertNotIn("old quoted text", ctx["body"])  # quoted history is not fed back to the model

    # ------------------------------------------------------------------ AUTO escalations (must NOT send)
    async def assert_escalated(self, msg_id, expect, draft_fn=None, **policy):
        send = make_send()
        draft = await self.run_agent(msg_id, draft_fn=draft_fn, send=send)
        self.assertEqual((draft.status, send.sent), ("PENDING_APPROVAL", []), draft.reason)
        self.assertIn(expect, draft.reason)

    async def test_auto_escalations(self):
        await self.policy(mode="AUTO", min_confidence=0.8)
        await self.assert_escalated(await self.inbound(body="What's your pricing for 50 seats?"), "Sensitive topic")
        await self.assert_escalated(await self.inbound(intent="PRICING_INQUIRY", body="Tell me more"), "not approved")
        await self.assert_escalated(await self.inbound(sentiment="NEGATIVE", analysis_kw={"positive_reply": False}), "negative")
        await self.assert_escalated(await self.inbound(), "Confidence", draft_fn=make_draft_fn(confidence=0.6))
        await self.assert_escalated(await self.inbound(), "can't ground", draft_fn=make_draft_fn(needs_human=True, reason="can't ground this in the context"))

    async def test_ai_outage_falls_back_to_template_for_human_review(self):
        await self.policy(mode="AUTO")

        async def broken(ctx):
            raise RuntimeError("groq down")

        send = make_send()
        draft = await self.run_agent(await self.inbound(), draft_fn=broken, send=send)
        self.assertEqual((draft.status, draft.generated_by, send.sent), ("PENDING_APPROVAL", "template", []))
        self.assertIn("Canned reply.", draft.body)

    async def test_daily_cap_loop_guard_and_pause(self):
        await self.policy(mode="AUTO", max_auto_per_day=1)
        send = make_send()
        first = await self.run_agent(await self.inbound(), send=send)
        self.assertEqual(first.status, "SENT")
        second = await self.run_agent(await self.inbound(), send=send)
        self.assertEqual((second.status, len(send.sent)), ("PENDING_APPROVAL", 1))
        self.assertIn("Daily auto-reply limit", second.reason)

        async with self.maker() as db:  # raise the cap: the per-recipient loop guard must still stop the third reply
            p = (await db.execute(select(AgentPolicy))).scalar_one()
            p.max_auto_per_day = 100
            await db.commit()
        await self.run_agent(await self.inbound(), send=send)  # second reply to Pat today
        third = await self.run_agent(await self.inbound(), send=send)
        self.assertIn("possible loop", third.reason)

        async with self.maker() as db:
            ws = (await db.execute(select(WorkspaceOutreachSettings))).scalar_one()
            ws.emergency_paused = True
            await db.commit()
        paused = await self.run_agent(await self.inbound(from_email="other@prospect.test"), send=send)
        self.assertIn("paused", paused.reason)

    # ------------------------------------------------------------------ never reply to machines / opt-outs
    async def test_machines_are_skipped_without_calling_the_model(self):
        await self.policy(mode="AUTO")
        fn = make_draft_fn()
        cases = [dict(is_auto_reply=True), dict(from_email="no-reply@vendor.test"), dict(from_email="MAILER-DAEMON@mx.test", subject="Undelivered Mail Returned to Sender"),
                 dict(subject="Automatic reply: out of office")]
        for kw in cases:
            d = await self.run_agent(await self.inbound(**kw), draft_fn=fn)
            self.assertEqual(d.status, "SKIPPED", kw)
        self.assertEqual(fn.calls, [])
        self.assertEqual((await self.one(CampaignLead, lead_id=self.lead_id)).status, "WAITING")  # an auto-responder is not a reply

    async def test_unsubscribe_reply_suppresses_and_stops_everything(self):
        await self.policy(mode="AUTO")
        send = make_send()
        d = await self.run_agent(await self.inbound(body="Please remove me from your list", intent="UNSUBSCRIBE", sentiment="NEGATIVE",
                                                    analysis_kw={"unsubscribe_requested": True, "positive_reply": False}), send=send)
        self.assertEqual((d.status, send.sent), ("SKIPPED", []))
        self.assertEqual((await self.one(SuppressionList, email="pat@prospect.test")).reason, "UNSUBSCRIBED")
        self.assertEqual((await self.one(Lead, id=self.lead_id)).status, LeadStatus.UNSUBSCRIBED)
        self.assertEqual((await self.one(CampaignLead, lead_id=self.lead_id)).status, "SUPPRESSED")

    async def test_not_interested_updates_lead_without_replying(self):
        await self.policy(mode="AUTO")
        send = make_send()
        d = await self.run_agent(await self.inbound(body="No thanks, not for us.", intent="NOT_INTERESTED", sentiment="NEGATIVE", analysis_kw={"positive_reply": False, "negative_reply": True}), send=send)
        self.assertEqual((d.status, send.sent), ("SKIPPED", []))
        self.assertEqual((await self.one(Lead, id=self.lead_id)).status, LeadStatus.NOT_INTERESTED)
        self.assertEqual((await self.one(CampaignLead, lead_id=self.lead_id)).status, "REPLIED")

    async def test_off_mode_still_stops_sequences_but_drafts_nothing(self):
        await self.policy(mode="OFF")
        self.assertIsNone(await self.run_agent(await self.inbound()))
        self.assertEqual((await self.one(CampaignLead, lead_id=self.lead_id)).status, "REPLIED")
        async with self.maker() as db:
            self.assertEqual((await db.execute(select(func.count(ReplyDraft.id)))).scalar(), 0)

    # ------------------------------------------------------------------ approval API
    async def api(self):
        async def override_db():
            async with self.maker() as s:
                yield s

        app.dependency_overrides[get_db] = override_db
        return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test", headers={"X-User-Email": self.user_email})

    async def test_policy_api_guards_auto_mode(self):
        async with await self.api() as c:
            q = f"?workspace_id={self.ws_id}"
            self.assertEqual((await c.put(f"/api/v1/agent/policy{q}", json={"mode": "FULL_SEND"})).status_code, 422)
            r = await c.put(f"/api/v1/agent/policy{q}", json={"mode": "AUTO"})
            self.assertEqual(r.status_code, 422)  # AUTO needs company_context to ground replies
            self.assertEqual((await c.put(f"/api/v1/agent/policy{q}", json={"company_context": "We sell widgets.", "mode": "AUTO", "min_confidence": 0.9})).json()["mode"], "AUTO")
            self.assertEqual((await c.get(f"/api/v1/agent/policy{q}")).json()["min_confidence"], 0.9)
            other = uuid.uuid4()
            self.assertEqual((await c.get(f"/api/v1/agent/policy?workspace_id={other}")).status_code, 403)

    async def test_approve_edits_and_sends_then_cannot_resend(self):
        await self.policy(mode="APPROVAL")
        draft = await self.run_agent(await self.inbound())
        send = make_send()
        with unittest.mock.patch.object(sp, "send_chunk", send):
            async with await self.api() as c:
                with unittest.mock.patch("app.database.async_session", self.maker):
                    listing = (await c.get(f"/api/v1/agent/drafts?workspace_id={self.ws_id}&status=PENDING_APPROVAL")).json()
                    self.assertEqual([d["id"] for d in listing], [str(draft.id)])
                    r = await c.post(f"/api/v1/agent/drafts/{draft.id}/approve", json={"body": "Edited by a human."})
                    self.assertEqual((r.status_code, r.json()["status"]), (200, "SENT"))
                    again = await c.post(f"/api/v1/agent/drafts/{draft.id}/approve")
                    self.assertEqual(again.status_code, 409)
        self.assertEqual(len(send.sent), 1)
        self.assertEqual(send.sent[0].body_text, "Edited by a human.")

    async def test_reject_and_cross_workspace_access(self):
        await self.policy(mode="APPROVAL")
        draft = await self.run_agent(await self.inbound())
        async with await self.api() as c:
            self.assertEqual((await c.post(f"/api/v1/agent/drafts/{draft.id}/reject")).json()["status"], "REJECTED")
            self.assertEqual((await c.post(f"/api/v1/agent/drafts/{draft.id}/reject")).status_code, 409)
        async with self.maker() as db:  # a user from another organisation cannot touch it
            org2 = Organization(name="Other", slug=f"o-{uuid.uuid4().hex[:6]}")
            db.add(org2)
            await db.flush()
            u2 = User(email=f"x-{uuid.uuid4().hex[:6]}@other.test", name="X")
            db.add(u2)
            await db.flush()
            db.add(OrganizationMember(organization_id=org2.id, user_id=u2.id, role=MemberRole.OWNER))
            await db.commit()
        async with await self.api() as c:
            r = await c.post(f"/api/v1/agent/drafts/{draft.id}/approve", headers={"X-User-Email": u2.email})
            self.assertEqual(r.status_code, 403)


if __name__ == "__main__":
    unittest.main()
