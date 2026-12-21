"""Tests for unified engine pipelines, scheduler windows/A/B/completion, and mail sync improvements."""

import os
import tempfile
import unittest
import uuid
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, patch

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import get_settings
from app.database import Base, get_db
from app.main import app
from app.models.models import (
    Campaign,
    CampaignActivity,
    CampaignLead,
    CampaignStatus,
    Email,
    EmailStatus,
    Experiment,
    ExperimentAssignment,
    ExperimentVariant,
    Lead,
    Mailbox,
    MemberRole,
    Notification,
    Organization,
    OrganizationMember,
    PipelineRun,
    Sequence,
    SequenceStep,
    StepType,
    User,
    Workspace,
)
from app.services import bulk_sender as bs
from app.services import pipeline_runner as pr
from app.services import send_providers as sp
from app.services.mail_sync_service import MailSyncService
from app.services.scheduler import CampaignSchedulerEngine
from app.utils.jwt import create_access_token
from app.utils.security import decrypt_secret, encrypt_secret


class EnginePipelinesTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{self._tmp.name}", connect_args={"timeout": 60})
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.maker = async_sessionmaker(self.engine, class_=AsyncSession, expire_on_commit=False)
        self.settings = get_settings()
        self._saved = (self.settings.bulk_smtp_host, self.settings.bulk_rate_per_second)
        self.settings.bulk_smtp_host = ""
        self.settings.bulk_rate_per_second = 0

        async with self.maker() as db:
            org = Organization(name="PipeOrg", slug=f"pipe-{uuid.uuid4().hex[:6]}")
            db.add(org)
            await db.flush()
            user = User(email=f"ops-{uuid.uuid4().hex[:6]}@acme.test", name="Ops User", hashed_password="x", is_active=True)
            db.add(user)
            await db.flush()
            db.add(OrganizationMember(organization_id=org.id, user_id=user.id, role=MemberRole.OWNER))
            ws = Workspace(organization_id=org.id, name="PipeWS")
            db.add(ws)
            await db.flush()
            mb = Mailbox(
                workspace_id=ws.id, display_name="Main", from_name="Sales", email="sales@acme.test",
                provider="IMAP/SMTP", imap_host="imap.acme.test", encrypted_password=encrypt_secret("pw"),
                daily_limit=1000, sent_today=0, is_active=True,
            )
            db.add(mb)
            await db.commit()
            self.org_id, self.ws_id, self.user_id, self.mb_id = org.id, ws.id, user.id, mb.id
            self.token = create_access_token(str(user.id), {"email": user.email})

        async def override_db():
            async with self.maker() as s:
                yield s

        app.dependency_overrides[get_db] = override_db
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")

    async def asyncTearDown(self):
        await self.client.aclose()
        app.dependency_overrides.pop(get_db, None)
        self.settings.bulk_smtp_host, self.settings.bulk_rate_per_second = self._saved
        await self.engine.dispose()
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def test_sending_window_timezone_and_overnight(self):
        # Wednesday 2026-12-23 14:00 UTC == 09:00 America/New_York
        wed_14utc = datetime(2026, 12, 23, 14, 0)
        c = Campaign(
            workspace_id=self.ws_id, name="W", timezone="America/New_York",
            sending_days=["Wed"], sending_window_start="09:00", sending_window_end="17:00",
        )
        self.assertTrue(CampaignSchedulerEngine.is_within_sending_window(c, wed_14utc))
        # Outside window in NY (08:30 EST == 13:30 UTC)
        self.assertFalse(CampaignSchedulerEngine.is_within_sending_window(c, datetime(2026, 12, 23, 13, 30)))
        # Wrong day
        self.assertFalse(CampaignSchedulerEngine.is_within_sending_window(c, datetime(2026, 12, 24, 15, 0)))
        # Overnight window
        c_night = Campaign(
            workspace_id=self.ws_id, name="Night", timezone="UTC",
            sending_days=["Wed"], sending_window_start="22:00", sending_window_end="06:00",
        )
        self.assertTrue(CampaignSchedulerEngine.is_within_sending_window(c_night, datetime(2026, 12, 23, 23, 0)))
        self.assertTrue(CampaignSchedulerEngine.is_within_sending_window(c_night, datetime(2026, 12, 23, 4, 0)))
        self.assertFalse(CampaignSchedulerEngine.is_within_sending_window(c_night, datetime(2026, 12, 23, 12, 0)))
        # Invalid timezone falls back gracefully to UTC
        c_bad = Campaign(workspace_id=self.ws_id, name="Bad", timezone="Not/Real", sending_days=["Wed"], sending_window_start="13:00", sending_window_end="15:00")
        self.assertTrue(CampaignSchedulerEngine.is_within_sending_window(c_bad, wed_14utc))
        # Empty sending_days = unrestricted
        c_any = Campaign(workspace_id=self.ws_id, name="Any", sending_days=[])
        self.assertTrue(CampaignSchedulerEngine.is_within_sending_window(c_any, wed_14utc))

    async def test_scheduler_enforces_daily_limit_and_ab_variants_and_completes(self):
        async with self.maker() as db:
            camp = Campaign(
                workspace_id=self.ws_id, mailbox_id=self.mb_id, name="AB Test",
                status=CampaignStatus.ACTIVE, sending_days=["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
                sending_window_start="00:00", sending_window_end="23:59", timezone="UTC", daily_limit=2,
            )
            db.add(camp)
            await db.flush()
            seq = Sequence(workspace_id=self.ws_id, campaign_id=camp.id, name="Seq")
            db.add(seq)
            await db.flush()
            step = SequenceStep(sequence_id=seq.id, order_index=1, step_type=StepType.EMAIL, subject_template="Base", body_template="Base body")
            db.add(step)
            await db.flush()
            exp = Experiment(workspace_id=self.ws_id, campaign_id=camp.id, sequence_step_id=step.id, name="Subject Test", status="RUNNING")
            db.add(exp)
            await db.flush()
            va = ExperimentVariant(experiment_id=exp.id, name="Variant A", subject_template="Hello A {{first_name}}", body_template="Body A", weight=50)
            vb = ExperimentVariant(experiment_id=exp.id, name="Variant B", subject_template="Hello B {{first_name}}", body_template="Body B", weight=50)
            db.add_all([va, vb])
            leads = [Lead(workspace_id=self.ws_id, first_name=f"L{i}", email=f"l{i}@x.test") for i in range(4)]
            db.add_all(leads)
            await db.flush()
            db.add_all([CampaignLead(workspace_id=self.ws_id, campaign_id=camp.id, lead_id=l.id, status="PENDING", current_step=1) for l in leads])
            await db.commit()
            camp_id = camp.id

        async with self.maker() as db:
            totals = await CampaignSchedulerEngine.process_due_campaign_steps(db)
        self.assertEqual(totals["queued"], 2)  # daily_limit=2 enforced

        async with self.maker() as db:
            emails = (await db.execute(select(Email).where(Email.campaign_id == camp_id))).scalars().all()
            assigns = (await db.execute(select(ExperimentAssignment))).scalars().all()
            self.assertEqual(len(assigns), 2)
            for e in emails:
                self.assertTrue(e.subject.startswith("Hello A ") or e.subject.startswith("Hello B "))
                self.assertIn("/unsubscribe/", e.unsubscribe_url)
                self.assertNotIn("/api/v1/unsubscribe/", e.unsubscribe_url)

        # Mark all leads completed and verify campaign finalization + notification
        async with self.maker() as db:
            for cl in (await db.execute(select(CampaignLead).where(CampaignLead.campaign_id == camp_id))).scalars():
                cl.status = "COMPLETED"
            for em in (await db.execute(select(Email).where(Email.campaign_id == camp_id))).scalars():
                em.status = EmailStatus.SENT
            await db.commit()
            completed = await CampaignSchedulerEngine.finalize_completed_campaigns(db)
            self.assertEqual(completed, 1)
            c_row = (await db.execute(select(Campaign).where(Campaign.id == camp_id))).scalar_one()
            self.assertEqual(c_row.status, CampaignStatus.COMPLETED)
            notif = (await db.execute(select(Notification).where(Notification.type == "CAMPAIGN_FINISHED"))).scalar_one()
            self.assertIn("AB Test", notif.title)
            act = (await db.execute(select(CampaignActivity).where(CampaignActivity.type == "CAMPAIGN_COMPLETED"))).scalar_one()
            self.assertIsNotNone(act)

    async def test_unsendable_email_releases_mailbox_daily_quota(self):
        async with self.maker() as db:
            mb = (await db.execute(select(Mailbox).where(Mailbox.id == self.mb_id))).scalar_one()
            mb.smtp_host = None
            mb.sent_today = 5
            em = Email(
                workspace_id=self.ws_id, mailbox_id=self.mb_id, subject="S", body="B",
                to_email="u@x.test", from_email="sales@acme.test", status=EmailStatus.QUEUED,
                scheduled_at=datetime.utcnow() - timedelta(seconds=1),
            )
            db.add(em)
            await db.commit()

        with patch.object(sp, "is_development_mode", return_value=False):
            stats = await bs.run_send_cycle(self.maker, max_seconds=10, batch_size=10)
        self.assertEqual(stats.get("failed"), 1)
        async with self.maker() as db:
            mb = (await db.execute(select(Mailbox).where(Mailbox.id == self.mb_id))).scalar_one()
            self.assertEqual(mb.sent_today, 4)

    async def test_mail_sync_persists_oauth_token_and_auto_analyzes_inbound(self):
        async with self.maker() as db:
            mb = Mailbox(
                workspace_id=self.ws_id, display_name="Gmail", from_name="G", email="g@acme.test",
                provider="Gmail", auth_type="OAUTH2", oauth_refresh_token_encrypted=encrypt_secret("refresh-123"),
                is_active=True,
            )
            db.add(mb)
            await db.commit()
            gmail_id = mb.id

        fake_msg = [{
            "provider_message_id": "g-msg-1", "thread_id": "t1", "from_email": "lead@prospect.com",
            "from_name": "Prospect", "to_emails": ["g@acme.test"], "subject": "Interested in demo",
            "body_text": "Sounds great, let us schedule a call next week!", "folder": "INBOX", "is_sent": False,
        }]
        with patch("app.services.mail_sync_service.GmailService.refresh_access_token", new=AsyncMock(return_value=("fresh-access-tok", 3600, None))), \
             patch("app.services.mail_sync_service.GmailService.fetch_messages", new=AsyncMock(return_value=(fake_msg, None, None))), \
             patch("app.services.email_analysis_service.EmailAnalysisService.analyze_email", new=AsyncMock(return_value=True)) as mock_analyze:
            async with self.maker() as db:
                res = await MailSyncService.sync_mailbox(db, gmail_id)
        self.assertEqual(res["status"], "success")
        self.assertEqual(res["synced_count"], 1)
        self.assertEqual(res["analyzed_count"], 1)
        mock_analyze.assert_awaited_once()
        async with self.maker() as db:
            mb = (await db.execute(select(Mailbox).where(Mailbox.id == gmail_id))).scalar_one()
            self.assertEqual(decrypt_secret(mb.oauth_access_token_encrypted), "fresh-access-tok")
            self.assertIsNotNone(mb.oauth_token_expires_at)

    async def test_pipeline_orchestrator_and_api_endpoints(self):
        pr._state.clear()
        pr._last_tick_ts.clear()
        with patch("app.services.mail_sync_service.MailSyncService.sync_all_active_mailboxes", new=AsyncMock(return_value={})):
            results = await pr.run_pipeline_by_name(self.maker, "all", trigger="manual")
        self.assertEqual(len(results), 7)
        self.assertTrue(all(r["status"] == "SUCCESS" for r in results), results)

        async with self.maker() as db:
            count = (await db.execute(select(func.count(PipelineRun.id)))).scalar()
            self.assertEqual(count, 7)

        r = await self.client.get(
            f"/api/v1/pipelines/status?workspace_id={self.ws_id}",
            headers={"Authorization": f"Bearer {self.token}"},
        )
        self.assertEqual(r.status_code, 200, r.text)
        data = r.json()
        self.assertEqual(len(data["pipelines"]), 7)
        self.assertIn("emails_queued", data["queues"])
        self.assertIn("broadcasts_scheduled", data["queues"])

        with patch("app.api.v1.pipelines.async_session", self.maker):
            run_r = await self.client.post(
                "/api/v1/pipelines/run",
                headers={"Authorization": f"Bearer {self.token}"},
                json={"pipeline": "daily_maintenance", "workspace_id": str(self.ws_id)},
            )
        self.assertEqual(run_r.status_code, 200, run_r.text)
        self.assertEqual(run_r.json()["results"][0]["status"], "SUCCESS")


if __name__ == "__main__":
    unittest.main()
