"""Bulk sender tests. Only the SMTP call is faked; claiming, batching, threading, retries, recovery and
bookkeeping are the real code. Run from backend/:  python -m unittest tests.test_bulk_sender -v
"""

import os
import tempfile
import time
import unittest
import uuid
from datetime import datetime, timedelta
from unittest.mock import patch

from sqlalchemy import func, insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import get_settings
from app.database import Base
from app.models.models import (
    Campaign, CampaignLead, CampaignStatus, Email, EmailStatus, Lead, Mailbox, Organization, Sequence, SequenceStep,
    StepType, SuppressionList, Workspace, WorkspaceOutreachSettings,
)
from app.services.scheduler import CampaignSchedulerEngine
from app.services import bulk_sender as bs
from app.services import send_providers as sp


def make_send_fn(bounce_every=0, transient_first_try_every=0, always=None, calls=None):
    """Fake SMTP layer with the same contract as send_providers.send_chunk."""
    seen = set()

    def send(cfg, messages, limiter):
        out = []
        for i, m in enumerate(messages):
            if calls is not None:
                calls.append(m.id)
            n = int(m.to_email.split("@")[0].replace("u", "") or 0)
            if always is not None:
                out.append(sp.SendResult(m.id, always, code=550 if always == sp.BOUNCE else None, error=f"fake {always}"))
            elif bounce_every and n % bounce_every == 0:
                out.append(sp.SendResult(m.id, sp.BOUNCE, code=550, error="550 5.1.1 user unknown"))
            elif transient_first_try_every and n % transient_first_try_every == 0 and m.id not in seen:
                seen.add(m.id)
                out.append(sp.SendResult(m.id, sp.TRANSIENT, code=451, error="451 try again later"))
            else:
                out.append(sp.SendResult(m.id, sp.SENT, message_id=f"<{m.id}@test>"))
        return out

    return send


class BulkSenderTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{self._tmp.name}", connect_args={"timeout": 60})
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.maker = async_sessionmaker(self.engine, class_=AsyncSession, expire_on_commit=False)

        self.settings = get_settings()
        self._saved = {k: getattr(self.settings, k) for k in ("bulk_rate_per_second", "bulk_max_attempts", "bulk_batch_size", "bulk_daily_quota", "bulk_smtp_host")}
        self.settings.bulk_rate_per_second = 0  # unlimited in tests
        self.settings.bulk_max_attempts = 3
        self.settings.bulk_daily_quota = 0
        self.settings.bulk_smtp_host = ""  # a relay in .env must not leak into tests
        self._bp = patch.object(bs, "backoff_seconds", lambda attempt: 0)
        self._bp.start()

        async with self.maker() as db:
            org = Organization(name="Acme", slug=f"acme-{uuid.uuid4().hex[:6]}")
            db.add(org)
            await db.flush()
            self.ws = Workspace(organization_id=org.id, name="W")
            db.add(self.ws)
            await db.flush()
            self.mb = Mailbox(workspace_id=self.ws.id, display_name="M", from_name="Sales", email="sales@acme.test")
            self.camp = Campaign(workspace_id=self.ws.id, name="Blast", status=CampaignStatus.ACTIVE)
            db.add_all([self.mb, self.camp])
            await db.commit()
        self.ws_id, self.mb_id, self.camp_id = self.ws.id, self.mb.id, self.camp.id

    async def asyncTearDown(self):
        self._bp.stop()
        for k, v in self._saved.items():
            setattr(self.settings, k, v)
        await self.engine.dispose()
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    async def seed(self, n, campaign_id="default", status=EmailStatus.QUEUED, updated_at=None):
        cid = self.camp_id if campaign_id == "default" else campaign_id
        now = datetime.utcnow()
        rows = [dict(id=uuid.uuid4(), workspace_id=self.ws_id, campaign_id=cid, lead_id=uuid.uuid4(), mailbox_id=self.mb_id,
                     subject=f"Hi {i}", body="Hello", to_email=f"u{i}@x.test", from_email="sales@acme.test", status=status,
                     scheduled_at=now - timedelta(seconds=1), attempt_count=0, created_at=now, updated_at=updated_at or now,
                     unsubscribe_url="https://app.test/unsubscribe/t") for i in range(1, n + 1)]
        async with self.maker() as db:
            for i in range(0, len(rows), 5000):
                await db.execute(insert(Email), rows[i:i + 5000])
            await db.commit()

    async def counts(self):
        async with self.maker() as db:
            rows = (await db.execute(select(Email.status, func.count(Email.id)).group_by(Email.status))).all()
        return {s.value: c for s, c in rows}

    # ------------------------------------------------------------------ scale
    async def test_50k_emails_drain_completely_with_retries_and_bounces(self):
        total = 50_000
        await self.seed(total)
        started = time.monotonic()
        send_fn = make_send_fn(bounce_every=250, transient_first_try_every=100)  # 0.4% bounces, 1% retry once
        cycles = 0
        while cycles < 20:
            cycles += 1
            stats = await bs.run_send_cycle(self.maker, max_seconds=120, batch_size=1000, send_fn=send_fn)
            print(f"[50k] cycle {cycles}: {stats} t={time.monotonic()-started:.0f}s")
            c = await self.counts()
            if not c.get("QUEUED") and not c.get("SENDING"):
                break
        elapsed = time.monotonic() - started

        c = await self.counts()
        expected_bounces = total // 250
        self.assertEqual(c.get("QUEUED", 0) + c.get("SENDING", 0), 0, c)
        self.assertEqual(c.get("BOUNCED"), expected_bounces)
        self.assertEqual(c.get("SENT"), total - expected_bounces)
        self.assertEqual(c.get("FAILED", 0), 0)
        async with self.maker() as db:
            camp = (await db.execute(select(Campaign).where(Campaign.id == self.camp_id))).scalar_one()
            self.assertEqual((camp.sent_count, camp.bounced_count), (total - expected_bounces, expected_bounces))
            suppressed = (await db.execute(select(func.count(SuppressionList.id)))).scalar()
            self.assertEqual(suppressed, expected_bounces)  # every hard bounce is suppressed
            self.assertEqual(camp.status, CampaignStatus.ACTIVE)  # 0.4% bounce rate must not trip the safety pause
        print(f"\n[50k] drained {total} emails in {elapsed:.1f}s over {cycles} cycle(s) -> {total / elapsed:,.0f}/s of pipeline overhead")

    async def test_no_email_is_sent_twice(self):
        await self.seed(3000)
        calls = []
        await bs.run_send_cycle(self.maker, max_seconds=60, batch_size=500, send_fn=make_send_fn(calls=calls))
        self.assertEqual(len(calls), 3000)
        self.assertEqual(len(set(calls)), 3000)

    async def test_claims_are_disjoint(self):
        await self.seed(100)
        async with self.maker() as a, self.maker() as b:
            first = await bs.claim_batch(a, 60)
            second = await bs.claim_batch(b, 60)
        self.assertEqual(len(first), 60)
        self.assertEqual(len(second), 40)
        self.assertFalse(set(first) & set(second))

    # ------------------------------------------------------------------ resilience
    async def test_dead_worker_rows_are_recovered_but_live_ones_are_not(self):
        await self.seed(5, status=EmailStatus.SENDING, updated_at=datetime.utcnow() - timedelta(hours=1))
        await self.seed(3, status=EmailStatus.SENDING)  # claimed just now: a worker is still on it
        async with self.maker() as db:
            self.assertEqual(await bs.recover_stale(db), 5)
        c = await self.counts()
        self.assertEqual((c.get("QUEUED"), c.get("SENDING")), (5, 3))

    async def test_provider_outage_holds_mail_without_burning_attempts(self):
        await self.seed(200)
        stats = await bs.run_send_cycle(self.maker, max_seconds=30, batch_size=200, send_fn=make_send_fn(always=sp.FATAL))
        self.assertGreater(stats.get("held", 0), 0)
        c = await self.counts()
        self.assertEqual(c.get("QUEUED"), 200)
        async with self.maker() as db:
            attempts = (await db.execute(select(func.max(Email.attempt_count)))).scalar()
            future = (await db.execute(select(func.count(Email.id)).where(Email.next_retry_at > datetime.utcnow() + timedelta(minutes=5)))).scalar()
        self.assertEqual(attempts, 0)   # a broken provider is not the email's fault
        self.assertEqual(future, 200)   # and the queue backs off instead of hammering it

    async def test_crash_mid_batch_releases_rows_instead_of_stranding_them(self):
        await self.seed(50)

        def boom(cfg, messages, limiter):
            raise RuntimeError("worker exploded")

        stats = await bs.run_send_cycle(self.maker, max_seconds=30, batch_size=50, send_fn=boom)
        c = await self.counts()
        self.assertEqual(c.get("SENDING", 0), 0, c)  # nothing left stuck
        self.assertEqual(c.get("SENT", 0), 0)

    async def test_transient_failures_give_up_after_max_attempts(self):
        await self.seed(10)
        send_fn = make_send_fn(always=sp.TRANSIENT)
        for _ in range(5):
            await bs.run_send_cycle(self.maker, max_seconds=30, batch_size=50, send_fn=send_fn)
        c = await self.counts()
        self.assertEqual(c, {"FAILED": 10})

    async def test_missing_credentials_marks_unsendable_not_stuck(self):
        async with self.maker() as db:
            await db.execute(update(Mailbox).where(Mailbox.id == self.mb_id).values(smtp_host=None))
            await db.commit()
        await self.seed(4)
        with patch.object(sp, "is_development_mode", return_value=False):
            await bs.run_send_cycle(self.maker, max_seconds=30, batch_size=50, send_fn=make_send_fn())
        self.assertEqual(await self.counts(), {"FAILED": 4})

    # ------------------------------------------------------------------ reputation & control
    async def test_bounce_storm_pauses_the_campaign_before_the_whole_list_is_burned(self):
        await self.seed(2000)
        # every 3rd address bounces (33%) -> far above the 10% safety limit
        await bs.run_send_cycle(self.maker, max_seconds=60, batch_size=100, send_fn=make_send_fn(bounce_every=3))
        async with self.maker() as db:
            camp = (await db.execute(select(Campaign).where(Campaign.id == self.camp_id))).scalar_one()
        c = await self.counts()
        self.assertEqual(camp.status, CampaignStatus.PAUSED)
        self.assertGreater(c.get("QUEUED", 0), 1500)   # the rest of the list was never touched
        async with self.maker() as db:
            self.assertEqual(await bs.claim_batch(db, 100), [])  # and a paused campaign yields nothing to send

    async def test_emergency_pause_and_inactive_campaigns_are_never_claimed(self):
        await self.seed(10)
        async with self.maker() as db:
            db.add(WorkspaceOutreachSettings(workspace_id=self.ws_id, emergency_paused=True))
            await db.commit()
        async with self.maker() as db:
            self.assertEqual(await bs.claim_batch(db, 50), [])
        async with self.maker() as db:
            await db.execute(update(WorkspaceOutreachSettings).values(emergency_paused=False))
            await db.execute(update(Campaign).values(status=CampaignStatus.PAUSED))
            await db.commit()
        async with self.maker() as db:
            self.assertEqual(await bs.claim_batch(db, 50), [])

    async def test_provider_daily_quota_is_respected(self):
        self.settings.bulk_daily_quota = 120
        await self.seed(300)
        await bs.run_send_cycle(self.maker, max_seconds=30, batch_size=100, send_fn=make_send_fn())
        c = await self.counts()
        self.assertEqual(c.get("SENT"), 120)
        self.assertEqual(c.get("QUEUED"), 180)

    async def test_progress_stats(self):
        await self.seed(10)
        await bs.run_send_cycle(self.maker, max_seconds=30, batch_size=4, send_fn=make_send_fn(), )
        async with self.maker() as db:
            st = await bs.queue_stats(db, self.ws_id, self.camp_id)
        self.assertEqual((st["total"], st["sent"], st["queued"], st["percent_complete"]), (10, 10, 0, 100.0))

    # ------------------------------------------------------------------ scheduler -> sender, end to end
    async def test_scheduler_enqueues_thousands_then_sender_delivers_them(self):
        n = 5000
        async with self.maker() as db:
            await db.execute(update(Mailbox).where(Mailbox.id == self.mb_id).values(daily_limit=100000, sent_today=0))
            seq = Sequence(workspace_id=self.ws_id, campaign_id=self.camp_id, name="S")
            db.add(seq)
            await db.flush()
            db.add(SequenceStep(sequence_id=seq.id, order_index=1, step_type=StepType.EMAIL,
                                subject_template="Hi {{first_name}}", body_template="Hello {{first_name}} at {{company}}"))
            leads = [Lead(workspace_id=self.ws_id, first_name=f"F{i}", email=f"u{i}@x.test") for i in range(1, n + 1)]
            db.add_all(leads)
            await db.flush()
            db.add_all([CampaignLead(workspace_id=self.ws_id, campaign_id=self.camp_id, lead_id=l.id, status="PENDING", current_step=1) for l in leads])
            db.add(SuppressionList(workspace_id=self.ws_id, email="u7@x.test", reason="unsubscribed"))
            await db.commit()

        async with self.maker() as db:
            totals = await CampaignSchedulerEngine.process_due_campaign_steps(db)
        self.assertEqual(totals["queued"], n - 1)
        self.assertEqual(totals["suppressed"], 1)

        async with self.maker() as db:  # a second tick must not enqueue anything twice
            again = await CampaignSchedulerEngine.process_due_campaign_steps(db)
        self.assertEqual(again["queued"], 0)

        async with self.maker() as db:
            row = (await db.execute(select(Email).where(Email.to_email == "u1@x.test"))).scalar_one()
        self.assertIn("Hello F1", row.body)
        self.assertIn("/unsubscribe/", row.unsubscribe_url)

        await bs.run_send_cycle(self.maker, max_seconds=120, batch_size=1000, send_fn=make_send_fn())
        c = await self.counts()
        self.assertEqual(c, {"SENT": n - 1})
        async with self.maker() as db:
            camp = (await db.execute(select(Campaign).where(Campaign.id == self.camp_id))).scalar_one()
        self.assertEqual(camp.sent_count, n - 1)


class TransportTests(unittest.TestCase):
    def test_error_classification(self):
        self.assertEqual(sp.classify_error(550, "5.1.1 user unknown"), sp.BOUNCE)
        self.assertEqual(sp.classify_error(554, "Message rejected: Email address is not verified"), sp.FATAL)
        self.assertEqual(sp.classify_error(535, "authentication failed"), sp.FATAL)
        self.assertEqual(sp.classify_error(451, "try again"), sp.TRANSIENT)
        self.assertEqual(sp.classify_error(552, "mailbox full"), sp.TRANSIENT)
        self.assertEqual(sp.classify_error(None, "connection reset"), sp.TRANSIENT)

    def test_mime_has_one_click_unsubscribe_headers(self):
        m = sp.build_mime(sp.OutboundMessage("1", "a@acme.test", "Acme", "b@x.test", "Hi", "Body", unsubscribe_url="https://u/x"))
        self.assertEqual(m["List-Unsubscribe"], "<https://u/x>")
        self.assertEqual(m["List-Unsubscribe-Post"], "List-Unsubscribe=One-Click")
        self.assertTrue(m["Message-ID"].endswith("@acme.test>"))

    def test_send_chunk_stops_early_when_provider_is_down(self):
        class DeadSession:
            def __init__(self, cfg): self.n = 0
            def send(self, msg):
                self.n += 1
                return sp.SendResult(msg.id, sp.TRANSIENT, error="connection refused")
            def close(self): pass

        msgs = [sp.OutboundMessage(str(i), "a@b.test", "", f"{i}@x.test", "s", "b") for i in range(100)]
        res = sp.send_chunk(sp.TransportConfig("h"), msgs, sp.TokenBucket(0), session_factory=DeadSession)
        self.assertEqual(len(res), 100)
        attempted = [r for r in res if r.kind != sp.DEFERRED]
        self.assertEqual(len(attempted), 5)  # gave up after 5 consecutive connection failures, not 100 timeouts

    def test_token_bucket_limits_rate(self):
        slept = []
        clock = {"t": 0.0}
        with patch.object(sp.time, "monotonic", lambda: clock["t"]):
            bucket = sp.TokenBucket(100, burst=1)  # built under the fake clock
            bucket.acquire(sleep=lambda s: (slept.append(s), clock.update(t=clock["t"] + s)))  # burst token
            bucket.acquire(sleep=lambda s: (slept.append(s), clock.update(t=clock["t"] + s)))  # must wait ~10ms
        self.assertTrue(slept and 0.005 <= sum(slept) <= 0.05)


if __name__ == "__main__":
    unittest.main()
