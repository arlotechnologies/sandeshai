"""Tests for Resend-style features: cc/bcc/headers/tags/attachments/templates/scheduling/batch/cancel/resend,
audiences & contacts, broadcasts, webhook delivery logs & replay, DKIM rotation, and template CRUD/preview.
"""

import base64
import os
import tempfile
import unittest
import uuid
from datetime import datetime, timedelta
from unittest.mock import patch

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import get_settings
from app.database import Base, get_db
from app.main import app
from app.middleware.api_key_auth import hash_api_key
from app.models.models import (
    APIKey,
    Broadcast,
    Email,
    EmailEvent,
    EmailStatus,
    EmailTemplate,
    MemberRole,
    Organization,
    OrganizationMember,
    SuppressionList,
    User,
    WebhookDelivery,
    WebhookEndpoint,
    Workspace,
)
from app.services import broadcast_service
from app.services import bulk_sender as bs
from app.services import domain_service as ds
from app.services import send_providers as sp
from app.utils.jwt import create_access_token
from app.utils.security import encrypt_secret

API_KEY = "nx_live_resend_test_key"


class ResendFeaturesTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{self._tmp.name}", connect_args={"timeout": 60})
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.maker = async_sessionmaker(self.engine, class_=AsyncSession, expire_on_commit=False)
        self.settings = get_settings()
        self._saved = (self.settings.mail_require_verified_domain, self.settings.bulk_smtp_host, self.settings.bulk_rate_per_second)
        self.settings.bulk_smtp_host = ""
        self.settings.bulk_rate_per_second = 0

        async with self.maker() as db:
            org = Organization(name="ResendOrg", slug=f"res-{uuid.uuid4().hex[:6]}")
            db.add(org)
            await db.flush()
            user = User(email=f"u-{uuid.uuid4().hex[:6]}@acme.test", name="Dev", hashed_password="x", is_active=True)
            db.add(user)
            await db.flush()
            db.add(OrganizationMember(organization_id=org.id, user_id=user.id, role=MemberRole.OWNER))
            ws = Workspace(organization_id=org.id, name="Main")
            db.add(ws)
            await db.flush()
            db.add(APIKey(
                workspace_id=ws.id, name="full", key_hash=hash_api_key(API_KEY), key_prefix="nx_live_rese",
                permissions=["emails:send", "emails:read", "audiences:read", "audiences:write", "broadcasts:read", "broadcasts:write"],
            ))
            tmpl = EmailTemplate(workspace_id=ws.id, name="OTP Template", subject="Code for {{user}}", body="Your code is {{code}}")
            db.add(tmpl)
            await db.commit()
            self.ws_id, self.tmpl_id = ws.id, tmpl.id
            self.jwt = create_access_token(str(user.id), {"email": user.email})

        async def override_db():
            async with self.maker() as s:
                yield s

        app.dependency_overrides[get_db] = override_db
        self.sent_now_ids = []

        async def fake_send_now(session_factory, ids, send_fn=None):
            self.sent_now_ids.extend(ids)

        async def fake_run_cycle(session_factory, max_seconds=None, batch_size=None, send_fn=None):
            return {"sent": 0}

        self._patches = [
            patch("app.api.v1.transactional.bulk_sender.send_now", fake_send_now),
            patch("app.api.v1.broadcasts.bulk_sender.run_send_cycle", fake_run_cycle),
            patch("app.api.v1.email_logs.bulk_sender.send_now", fake_send_now),
            patch("app.services.send_providers.is_development_mode", return_value=True),
        ]
        for p in self._patches:
            p.start()
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")

    async def asyncTearDown(self):
        await self.client.aclose()
        for p in self._patches:
            p.stop()
        app.dependency_overrides.pop(get_db, None)
        (self.settings.mail_require_verified_domain, self.settings.bulk_smtp_host, self.settings.bulk_rate_per_second) = self._saved
        await self.engine.dispose()
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def api_headers(self, **extra):
        return {"X-API-Key": API_KEY, **extra}

    def jwt_headers(self):
        return {"Authorization": f"Bearer {self.jwt}"}

    # ------------------------------------------------------------------ MIME & envelope
    def test_mime_supports_cc_bcc_hidden_headers_tags_and_attachments(self):
        payload_b64 = base64.b64encode(b"PDF-BYTES").decode()
        msg = sp.OutboundMessage(
            id="1", from_email="hi@acme.test", from_name="Acme", to_email="to@x.test",
            subject="Invoice", body_text="See attached", body_html="<p>See <img src='cid:logo1'/></p>",
            cc_emails=["cc@x.test"], bcc_emails=["secret@x.test"],
            custom_headers={"X-Custom": "abc", "From": "spoof@evil.test"},
            tags=[{"name": "env", "value": "prod"}],
            attachments=[
                {"filename": "logo.png", "content": payload_b64, "content_type": "image/png", "content_id": "logo1"},
                {"filename": "inv.pdf", "content": payload_b64, "content_type": "application/pdf"},
            ],
        )
        mime = sp.build_mime(msg)
        self.assertEqual(mime["Cc"], "cc@x.test")
        self.assertIsNone(mime["Bcc"])  # BCC never leaks into headers
        self.assertEqual(mime["X-Custom"], "abc")
        self.assertEqual(mime["From"], "Acme <hi@acme.test>")  # reserved header override blocked
        self.assertIn("prod", mime["X-Sandesh-Tags"])
        raw = mime.as_bytes()
        self.assertIn(b"inv.pdf", raw)
        self.assertIn(b"<logo1>", raw)

        # Verify SMTP envelope includes To + CC + BCC
        captured = {}

        class FakeSMTP:
            def sendmail(self, sender, rcpts, data):
                captured["rcpts"] = rcpts
                return {}

            def quit(self):
                pass

        sess = sp.SMTPSession(sp.TransportConfig("localhost"))
        sess._server = FakeSMTP()
        res = sess.send(msg)
        self.assertTrue(res.ok)
        self.assertEqual(captured["rcpts"], ["to@x.test", "cc@x.test", "secret@x.test"])

    # ------------------------------------------------------------------ Emails API
    async def test_send_with_template_cc_bcc_tags_attachments_and_filter(self):
        att = base64.b64encode(b"receipt data").decode()
        r = await self.client.post("/api/v1/emails", headers=self.api_headers(), json={
            "from": "Acme <no-reply@acme.test>",
            "to": "alice@x.test",
            "cc": ["cc@acme.test"],
            "bcc": "audit@acme.test",
            "template_id": str(self.tmpl_id),
            "variables": {"user": "Alice", "code": "998877"},
            "headers": {"X-Order-Id": "ord-42"},
            "tags": [{"name": "flow", "value": "otp"}],
            "attachments": [{"filename": "receipt.txt", "content": att, "content_type": "text/plain"}],
        })
        self.assertEqual(r.status_code, 202, r.text)
        email_id = r.json()["id"]

        got = await self.client.get(f"/api/v1/emails/{email_id}", headers=self.api_headers())
        data = got.json()
        self.assertEqual(data["subject"], "Code for Alice")
        self.assertEqual(data["cc"], ["cc@acme.test"])
        self.assertEqual(data["bcc"], ["audit@acme.test"])
        self.assertTrue(data["has_attachments"])
        self.assertEqual(data["tags"], [{"name": "flow", "value": "otp"}])

        listed = await self.client.get("/api/v1/emails?tag=flow:otp", headers=self.api_headers())
        self.assertEqual(len(listed.json()), 1)
        listed_miss = await self.client.get("/api/v1/emails?tag=flow:other", headers=self.api_headers())
        self.assertEqual(len(listed_miss.json()), 0)

    async def test_schedule_reschedule_cancel_and_resend(self):
        future = (datetime.utcnow() + timedelta(hours=6)).isoformat() + "Z"
        r = await self.client.post("/api/v1/emails", headers=self.api_headers(), json={
            "from": "a@acme.test", "to": "later@x.test", "subject": "Reminder", "text": "Ping", "scheduled_at": future,
        })
        self.assertEqual(r.status_code, 202, r.text)
        self.assertEqual(r.json()["status"], "scheduled")
        self.assertEqual(self.sent_now_ids, [])  # future email must NOT be sent immediately
        eid = r.json()["id"]

        # Claim batch must skip future-scheduled email
        async with self.maker() as db:
            self.assertEqual(await bs.claim_batch(db, 10), [])

        # Reschedule
        later = (datetime.utcnow() + timedelta(hours=12)).isoformat() + "Z"
        p = await self.client.patch(f"/api/v1/emails/{eid}", headers=self.api_headers(), json={"scheduled_at": later})
        self.assertEqual(p.status_code, 200)
        self.assertEqual(p.json()["status"], "SCHEDULED")

        # Cancel
        c = await self.client.post(f"/api/v1/emails/{eid}/cancel", headers=self.api_headers())
        self.assertEqual(c.status_code, 200)
        self.assertEqual(c.json()["status"], "CANCELLED")
        async with self.maker() as db:
            self.assertEqual(await bs.claim_batch(db, 10), [])  # cancelled never sent

        # Resend copy
        rs = await self.client.post(f"/api/v1/emails/{eid}/resend", headers=self.api_headers())
        self.assertEqual(rs.status_code, 202)
        self.assertEqual(rs.json()["resend_of"], eid)
        self.assertEqual(len(self.sent_now_ids), 1)

    async def test_batch_send_and_idempotency(self):
        batch = [
            {"from": "a@acme.test", "to": "b1@x.test", "subject": "One", "text": "1"},
            {"from": "a@acme.test", "to": "b2@x.test", "subject": "Two", "text": "2"},
        ]
        r1 = await self.client.post("/api/v1/emails/batch", headers=self.api_headers(**{"Idempotency-Key": "bkey"}), json=batch)
        self.assertEqual(r1.status_code, 202, r1.text)
        self.assertEqual(r1.json()["count"], 2)
        r2 = await self.client.post("/api/v1/emails/batch", headers=self.api_headers(**{"Idempotency-Key": "bkey"}), json=batch)
        self.assertEqual(r2.status_code, 202)
        self.assertTrue(all(x["idempotent_replay"] for x in r2.json()["data"]))
        async with self.maker() as db:
            self.assertEqual((await db.execute(select(func.count(Email.id)))).scalar(), 2)

    # ------------------------------------------------------------------ Audiences & Broadcasts
    async def test_audiences_contacts_and_broadcast_pipeline(self):
        # Create audience via API key
        ar = await self.client.post("/api/v1/audiences", headers=self.api_headers(), json={"name": "Release List"})
        self.assertEqual(ar.status_code, 201, ar.text)
        aud_id = ar.json()["id"]

        # Bulk upsert contacts (one unsubscribed)
        br = await self.client.post(f"/api/v1/audiences/{aud_id}/contacts/bulk", headers=self.api_headers(), json={
            "contacts": [
                {"email": "ok@x.test", "first_name": "Alice"},
                {"email": "unsub@x.test", "first_name": "Bob", "unsubscribed": True},
                {"email": "supp@x.test", "first_name": "Carol"},
                {"email": "not-an-email"},
            ]
        })
        self.assertEqual(br.json(), {"created": 3, "updated": 0, "invalid": 1})

        async with self.maker() as db:
            db.add(SuppressionList(workspace_id=self.ws_id, email="supp@x.test", reason="BOUNCED"))
            await db.commit()

        # Verify JWT caller sees the same audience
        list_r = await self.client.get(f"/api/v1/audiences?workspace_id={self.ws_id}", headers=self.jwt_headers())
        self.assertEqual(list_r.json()[0]["contact_count"], 3)
        self.assertEqual(list_r.json()[0]["unsubscribed_count"], 1)

        # Create draft broadcast and send -> only ok@x.test gets queued!
        bc = await self.client.post("/api/v1/broadcasts", headers=self.api_headers(), json={
            "audience_id": aud_id, "name": "v2 Launch", "from": "Acme <news@acme.test>",
            "subject": "Hi {{first_name}}", "html": "<p>Update for {{first_name}}</p>",
        })
        self.assertEqual(bc.status_code, 201, bc.text)
        bc_id = bc.json()["id"]

        sent = await self.client.post(f"/api/v1/broadcasts/{bc_id}/send", headers=self.api_headers())
        self.assertEqual(sent.status_code, 202, sent.text)
        self.assertEqual((sent.json()["queued"], sent.json()["suppressed"]), (1, 2))

        # Verify scheduled broadcast dispatched & finalized by process_due_broadcasts
        past = (datetime.utcnow() - timedelta(minutes=1)).isoformat() + "Z"
        async with self.maker() as db:
            db.add(Broadcast(
                workspace_id=self.ws_id, audience_id=uuid.UUID(aud_id), name="Past Sched",
                from_email="news@acme.test", subject="Hello", body_text="Body", status="SCHEDULED", scheduled_at=datetime.utcnow() - timedelta(minutes=1),
            ))
            await db.commit()
            res = await broadcast_service.process_due_broadcasts(db)
            self.assertEqual(res["dispatched"], 1)
            self.assertEqual(res["queued"], 1)

    # ------------------------------------------------------------------ Webhooks logs/replay, DKIM rotate, Template CRUD
    async def test_webhook_patch_deliveries_and_replay(self):
        async with self.maker() as db:
            ep = WebhookEndpoint(workspace_id=self.ws_id, name="EP", url="https://example.com/wh", secret_encrypted=encrypt_secret("sec"), status="ACTIVE", events_subscribed=["*"])
            db.add(ep)
            await db.flush()
            ev = EmailEvent(workspace_id=self.ws_id, type="email.sent", data={"to": "a@x.test"})
            db.add(ev)
            await db.flush()
            dl = WebhookDelivery(
                workspace_id=self.ws_id, webhook_endpoint_id=ep.id, email_event_id=ev.id,
                event_type="email.sent", status="FAILED", http_status=500, attempt_count=3,
                last_error="500 error", payload={"type": "email.sent"},
            )
            db.add(dl)
            await db.commit()
            ep_id, dl_id = ep.id, dl.id

        pr = await self.client.patch(f"/api/v1/webhooks/{ep_id}", headers=self.jwt_headers(), json={"status": "PAUSED", "name": "Paused EP"})
        self.assertEqual(pr.status_code, 200)
        self.assertEqual(pr.json()["status"], "PAUSED")

        logs = await self.client.get(f"/api/v1/webhooks/{ep_id}/deliveries", headers=self.jwt_headers())
        self.assertEqual(logs.status_code, 200)
        self.assertEqual(logs.json()[0]["status"], "FAILED")

        with patch("app.services.email_events.dispatch_webhooks") as mock_disp:
            rp = await self.client.post(f"/api/v1/webhooks/deliveries/{dl_id}/replay", headers=self.jwt_headers())
        self.assertEqual(rp.status_code, 200)
        self.assertEqual(rp.json()["status"], "QUEUED")
        mock_disp.assert_called_once()

    async def test_dkim_rotation_and_template_crud_preview(self):
        async with self.maker() as db:
            d = await ds.create_domain(db, self.ws_id, "rotate.example.com")
            old_pub = d.dkim_public_key
            d.status = "VERIFIED"
            d.dkim_verified = True
            await db.commit()
            did = d.id

        rr = await self.client.post(f"/api/v1/domains/{did}/rotate-dkim", headers=self.jwt_headers())
        self.assertEqual(rr.status_code, 200)
        self.assertEqual((rr.json()["status"], rr.json()["dkim_verified"]), ("PENDING", False))
        self.assertNotIn(old_pub, str(rr.json()["records"]))

        pv = await self.client.post(f"/api/v1/templates/{self.tmpl_id}/preview", headers=self.jwt_headers(), json={"variables": {"user": "Sam", "code": "1234"}})
        self.assertEqual(pv.json(), {"subject": "Code for Sam", "body": "Your code is 1234"})
        up = await self.client.patch(f"/api/v1/templates/{self.tmpl_id}", headers=self.jwt_headers(), json={"name": "OTP v2"})
        self.assertEqual(up.json()["name"], "OTP v2")
        dl = await self.client.delete(f"/api/v1/templates/{self.tmpl_id}", headers=self.jwt_headers())
        self.assertEqual(dl.status_code, 204)


if __name__ == "__main__":
    unittest.main()
