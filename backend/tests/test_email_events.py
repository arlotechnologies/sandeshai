"""Stage 2 tests: tracking, email events, webhook delivery with retries, bounce/complaint ingestion.
Run from backend/:  python -m unittest tests.test_email_events -v
"""

import base64
import hashlib
import hmac
import json
import os
import tempfile
import time
import unittest
import unittest.mock
import uuid
from datetime import datetime, timedelta

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.api.v1.inbound_events import verify_svix
from app.config import get_settings
from app.database import Base, get_db
from app.main import app
from app.models.models import Email, EmailEvent, EmailStatus, Organization, SuppressionList, WebhookDelivery, WebhookEndpoint, Workspace
from app.services import bulk_sender as bs
from app.services import email_events as ev
from app.services import send_providers as sp
from app.services.bounce_parser import parse_bounce
from app.utils import tracking
from app.utils.security import encrypt_secret

SECRET_RAW = b"super-secret-key-bytes-1234567890"
SECRET = "whsec_" + base64.b64encode(SECRET_RAW).decode()


def sign(body: bytes, msg_id="msg_1", ts=None):
    ts = str(ts or int(time.time()))
    sig = base64.b64encode(hmac.new(SECRET_RAW, f"{msg_id}.{ts}.".encode() + body, hashlib.sha256).digest()).decode()
    return {"svix-id": msg_id, "svix-timestamp": ts, "svix-signature": f"v1,{sig}", "content-type": "application/json"}


class EventsTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{self._tmp.name}", connect_args={"timeout": 60})
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.maker = async_sessionmaker(self.engine, class_=AsyncSession, expire_on_commit=False)
        self.settings = get_settings()
        self._saved = (self.settings.resend_webhook_secret, self.settings.bulk_smtp_host, self.settings.bulk_rate_per_second, self.settings.webhook_max_attempts)
        self.settings.resend_webhook_secret = SECRET
        self.settings.bulk_smtp_host = ""
        self.settings.bulk_rate_per_second = 0
        async with self.maker() as db:
            org = Organization(name="Acme", slug=f"acme-{uuid.uuid4().hex[:6]}")
            db.add(org)
            await db.flush()
            ws = Workspace(organization_id=org.id, name="W")
            db.add(ws)
            await db.commit()
            self.ws_id = ws.id

        async def override_db():
            async with self.maker() as s:
                yield s

        app.dependency_overrides[get_db] = override_db
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")

    async def asyncTearDown(self):
        await self.client.aclose()
        app.dependency_overrides.pop(get_db, None)
        (self.settings.resend_webhook_secret, self.settings.bulk_smtp_host, self.settings.bulk_rate_per_second, self.settings.webhook_max_attempts) = self._saved
        await self.engine.dispose()
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    async def make_email(self, to="user@x.test", status=EmailStatus.SENT, **kw) -> Email:
        async with self.maker() as db:
            e = Email(workspace_id=self.ws_id, subject="Hello", body="Hi", body_html=kw.pop("body_html", None), to_email=to, from_email="a@acme.test",
                      status=status, sent_at=datetime.utcnow(), category="transactional", scheduled_at=datetime.utcnow(), **kw)
            db.add(e)
            await db.commit()
            return e

    async def make_endpoint(self, events=("*",), status="ACTIVE", url="https://hooks.example.com/in"):
        async with self.maker() as db:
            ep = WebhookEndpoint(workspace_id=self.ws_id, name="n", url=url, secret_encrypted=encrypt_secret("s3cret"), status=status, events_subscribed=list(events))
            db.add(ep)
            await db.commit()
            return ep

    async def events(self, etype=None):
        async with self.maker() as db:
            q = select(EmailEvent)
            if etype:
                q = q.where(EmailEvent.type == etype)
            return (await db.execute(q)).scalars().all()

    # ------------------------------------------------------------------ tracking helpers
    def test_link_rewriting_and_pixel(self):
        html = '<body><a href="https://shop.test/a?x=1&amp;y=2">Buy</a> <a href="https://app.test/unsubscribe/abc">Unsub</a> <a href="mailto:a@b.c">m</a></body>'
        out = tracking.apply_tracking(html, "E1", "W1", opens=True, clicks=True)
        self.assertEqual(out.count("/t/c/"), 1)                      # only the real link is tracked
        self.assertIn("https://app.test/unsubscribe/abc", out)       # unsubscribe stays direct
        self.assertIn('href="mailto:a@b.c"', out)
        self.assertIn("/t/o/", out)
        self.assertLess(out.index("/t/o/"), out.index("</body>"))
        token = out.split("/t/c/")[1].split('"')[0]
        self.assertEqual(tracking.read_token(token), ("E1", "W1", "https://shop.test/a?x=1&y=2"))
        self.assertEqual(tracking.apply_tracking(html, "E1", "W1", False, False), html)

    def test_forged_tokens_are_rejected(self):
        token = tracking.make_token("E1", "W1", "https://good.test")
        payload, sig = token.rsplit(".", 1)
        forged = base64.urlsafe_b64encode(json.dumps({"e": "E1", "w": "W1", "u": "https://evil.test"}, sort_keys=True, separators=(",", ":")).encode()).decode().rstrip("=")
        self.assertIsNone(tracking.read_token(f"{forged}.{sig}"))
        self.assertIsNone(tracking.read_token("garbage"))
        self.assertIsNone(tracking.read_token(f"{payload}.{'0' * 32}"))

    # ------------------------------------------------------------------ tracking endpoints
    async def test_open_pixel_counts_and_logs_first_open_only(self):
        e = await self.make_email()
        url = f"/api/v1/t/o/{tracking.make_token(str(e.id), str(self.ws_id))}.gif"
        for _ in range(3):
            r = await self.client.get(url)
            self.assertEqual((r.status_code, r.headers["content-type"]), (200, "image/gif"))
            self.assertTrue(r.content.startswith(b"GIF"))
        async with self.maker() as db:
            row = (await db.execute(select(Email).where(Email.id == e.id))).scalar_one()
        self.assertEqual(row.open_count, 3)
        self.assertEqual(len(await self.events("email.opened")), 1)
        bad = await self.client.get("/api/v1/t/o/forged.token.gif")
        self.assertEqual(bad.status_code, 200)  # looks identical, records nothing

    async def test_click_redirects_to_signed_url_only(self):
        e = await self.make_email()
        tok = tracking.make_token(str(e.id), str(self.ws_id), "https://shop.test/page?a=1")
        r = await self.client.get(f"/api/v1/t/c/{tok}", follow_redirects=False)
        self.assertEqual((r.status_code, r.headers["location"]), (302, "https://shop.test/page?a=1"))
        evs = await self.events("email.clicked")
        self.assertEqual(evs[0].data["url"], "https://shop.test/page?a=1")
        self.assertEqual((await self.client.get("/api/v1/t/c/forged.sig")).status_code, 404)
        js = tracking.make_token(str(e.id), str(self.ws_id), "javascript:alert(1)")
        self.assertEqual((await self.client.get(f"/api/v1/t/c/{js}")).status_code, 404)

    # ------------------------------------------------------------------ events from sending + webhook fan-out
    async def test_sending_records_events_and_queues_matching_webhooks_only(self):
        await self.make_endpoint(events=["email.*"])
        await self.make_endpoint(events=["email.bounced"])
        await self.make_endpoint(events=["*"], status="PAUSED")
        await self.make_endpoint(events=["lead.created"])
        async with self.maker() as db:
            ok = Email(workspace_id=self.ws_id, subject="a", body="b", to_email="u1@x.test", from_email="a@acme.test", status=EmailStatus.QUEUED, scheduled_at=datetime.utcnow(), attempt_count=0)
            bad = Email(workspace_id=self.ws_id, subject="a", body="b", to_email="u2@x.test", from_email="a@acme.test", status=EmailStatus.QUEUED, scheduled_at=datetime.utcnow(), attempt_count=0)
            db.add_all([ok, bad])
            await db.commit()
            ids = [ok.id, bad.id]

        def fake_send(cfg, msgs, limiter):
            return [sp.SendResult(m.id, sp.SENT if m.to_email == "u1@x.test" else sp.BOUNCE, code=550, message_id="<m>") for m in msgs]

        with unittest.mock.patch.object(sp, "is_development_mode", return_value=True):
            await bs.send_now(self.maker, ids, send_fn=fake_send)
        self.assertEqual(sorted(e.type for e in await self.events()), ["email.bounced", "email.sent"])
        async with self.maker() as db:
            rows = (await db.execute(select(WebhookDelivery.event_type, func.count()).group_by(WebhookDelivery.event_type))).all()
        # email.* endpoint gets both, the bounced-only endpoint gets one; paused and unrelated endpoints get none
        self.assertEqual(dict(rows), {"email.sent": 1, "email.bounced": 2})

    async def test_webhook_dispatch_success_retry_and_giving_up(self):
        self.settings.webhook_max_attempts = 3
        good = await self.make_endpoint(url="https://good.example.com")
        flaky = await self.make_endpoint(url="https://flaky.example.com")
        async with self.maker() as db:
            await ev.record_events(db, [{"workspace_id": self.ws_id, "type": "email.sent", "data": {"to": "u@x.test"}}])
            await db.commit()
        calls = []

        async def deliver(url, secret, event_id, etype, ws, payload, allow_dev_localhost=False):
            calls.append(url)
            if "flaky" in url:
                raise RuntimeError("boom")  # exceptions must be contained
            return True, 200, "ok"

        stats = await ev.dispatch_webhooks(self.maker, deliver=deliver)
        self.assertEqual((stats["delivered"], stats["retried"]), (1, 1))
        async with self.maker() as db:
            d = {r.webhook_endpoint_id: r for r in (await db.execute(select(WebhookDelivery))).scalars()}
        self.assertEqual(d[good.id].status, "DELIVERED")
        self.assertEqual((d[flaky.id].status, d[flaky.id].attempt_count), ("QUEUED", 1))
        self.assertGreater(d[flaky.id].next_retry_at, datetime.utcnow())  # backed off, not retried immediately
        self.assertEqual(await ev.dispatch_webhooks(self.maker, deliver=deliver), {"delivered": 0, "retried": 0, "failed": 0})

        for _ in range(2):  # make it due again and exhaust the attempts
            async with self.maker() as db:
                row = (await db.execute(select(WebhookDelivery).where(WebhookDelivery.id == d[flaky.id].id))).scalar_one()
                row.next_retry_at = datetime.utcnow() - timedelta(seconds=1)
                await db.commit()
            await ev.dispatch_webhooks(self.maker, deliver=deliver)
        async with self.maker() as db:
            row = (await db.execute(select(WebhookDelivery).where(WebhookDelivery.id == d[flaky.id].id))).scalar_one()
        self.assertEqual((row.status, row.attempt_count), ("FAILED", 3))
        self.assertIn("boom", row.last_error)

    # ------------------------------------------------------------------ provider webhooks
    def test_svix_signature_verification(self):
        body = b'{"type":"email.delivered"}'
        h = sign(body)
        self.assertTrue(verify_svix(SECRET, h["svix-id"], h["svix-timestamp"], h["svix-signature"], body))
        self.assertFalse(verify_svix(SECRET, h["svix-id"], h["svix-timestamp"], h["svix-signature"], body + b"x"))
        old = sign(body, ts=int(time.time()) - 3600)
        self.assertFalse(verify_svix(SECRET, old["svix-id"], old["svix-timestamp"], old["svix-signature"], body))  # replay
        self.assertFalse(verify_svix(SECRET, "", "", "", body))

    async def post_provider(self, payload, headers=None):
        body = json.dumps(payload).encode()
        return await self.client.post("/api/v1/inbound/resend", content=body, headers=headers or sign(body))

    async def test_provider_bounce_suppresses_and_logs(self):
        await self.make_endpoint(events=["email.bounced"])
        e = await self.make_email(to="gone@x.test")
        r = await self.post_provider({"type": "email.bounced", "data": {"to": ["gone@x.test"], "bounce": {"type": "Permanent", "message": "550 no such user"}}})
        self.assertEqual((r.status_code, r.json()["matched"]), (200, True))
        async with self.maker() as db:
            row = (await db.execute(select(Email).where(Email.id == e.id))).scalar_one()
            supp = (await db.execute(select(SuppressionList.reason).where(SuppressionList.email == "gone@x.test"))).scalar()
            queued = (await db.execute(select(func.count(WebhookDelivery.id)))).scalar()
        self.assertEqual((row.status, supp, queued), (EmailStatus.BOUNCED, "BOUNCED", 1))
        again = await self.post_provider({"type": "email.bounced", "data": {"to": ["gone@x.test"], "bounce": {"type": "Permanent"}}})
        self.assertFalse(again.json()["matched"])  # idempotent: no duplicate event
        self.assertEqual(len(await self.events("email.bounced")), 1)

    async def test_soft_bounce_does_not_suppress(self):
        await self.make_email(to="full@x.test")
        await self.post_provider({"type": "email.bounced", "data": {"to": ["full@x.test"], "bounce": {"type": "Transient"}}})
        async with self.maker() as db:
            self.assertEqual((await db.execute(select(func.count(SuppressionList.id)))).scalar(), 0)

    async def test_complaint_suppresses_and_delivered_updates_status(self):
        e1 = await self.make_email(to="angry@x.test")
        e2 = await self.make_email(to="fine@x.test")
        await self.post_provider({"type": "email.complained", "data": {"to": ["angry@x.test"]}})
        await self.post_provider({"type": "email.delivered", "data": {"to": ["fine@x.test"]}})
        async with self.maker() as db:
            reason = (await db.execute(select(SuppressionList.reason).where(SuppressionList.email == "angry@x.test"))).scalar()
            st = (await db.execute(select(Email.status).where(Email.id == e2.id))).scalar()
        self.assertEqual((reason, st), ("COMPLAINT", EmailStatus.DELIVERED))

    async def test_provider_webhook_auth(self):
        body = {"type": "email.delivered", "data": {"to": ["u@x.test"]}}
        self.assertEqual((await self.post_provider(body, headers={"svix-id": "x", "svix-timestamp": "1", "svix-signature": "v1,AAAA"})).status_code, 401)
        self.assertEqual((await self.post_provider({"type": "email.sent", "data": {"to": ["nobody@x.test"]}})).json().get("ignored"), "email.sent")
        self.assertFalse((await self.post_provider({"type": "email.delivered", "data": {"to": ["nobody@x.test"]}})).json()["matched"])
        self.settings.resend_webhook_secret = ""
        self.assertEqual((await self.post_provider(body)).status_code, 503)

    # ------------------------------------------------------------------ bounce notices (DSN) from IMAP
    def test_bounce_parser(self):
        hard = parse_bounce("MAILER-DAEMON@mx.test", "Undelivered Mail Returned to Sender",
                            "Final-Recipient: rfc822; Gone@Example.com\nAction: failed\nStatus: 5.1.1\nDiagnostic-Code: smtp; 550 5.1.1 User unknown")
        self.assertEqual((hard["recipient"], hard["status"], hard["hard"]), ("gone@example.com", "5.1.1", True))
        full = parse_bounce("postmaster@mx.test", "Delivery Status Notification (Failure)", "Final-Recipient: rfc822; a@b.com\nStatus: 5.2.2\n")
        self.assertFalse(full["hard"])  # mailbox full is temporary
        policy = parse_bounce("mailer-daemon@x", "Mail delivery failed", "Final-Recipient: rfc822; a@b.com\nStatus: 5.7.1\n")
        self.assertFalse(policy["hard"])  # a policy block is not a bad address
        plain = parse_bounce("mailer-daemon@x", "Mail delivery failed", "The following address failed:\n\n<bad@x.com>: host said: 550 5.1.1 no such user")
        self.assertEqual((plain["recipient"], plain["hard"]), ("bad@x.com", True))
        self.assertIsNone(parse_bounce("alice@x.com", "Lunch?", "Final-Recipient: rfc822; a@b.com"))
        self.assertIsNone(parse_bounce("mailer-daemon@x", "Mail delivery failed", "no address in here"))

    # ------------------------------------------------------------------ tracking applied at send time
    async def test_tracking_is_applied_only_when_requested(self):
        async with self.maker() as db:
            tracked = Email(workspace_id=self.ws_id, subject="a", body="b", body_html='<a href="https://s.test">x</a>', to_email="u1@x.test", from_email="a@acme.test",
                            status=EmailStatus.QUEUED, scheduled_at=datetime.utcnow(), attempt_count=0, track_opens=True, track_clicks=True)
            plain = Email(workspace_id=self.ws_id, subject="a", body="b", body_html='<a href="https://s.test">x</a>', to_email="u2@x.test", from_email="a@acme.test",
                          status=EmailStatus.QUEUED, scheduled_at=datetime.utcnow(), attempt_count=0)
            db.add_all([tracked, plain])
            await db.commit()
            ids = [tracked.id, plain.id]
        seen = {}

        def fake_send(cfg, msgs, limiter):
            seen.update({m.to_email: m.body_html for m in msgs})
            return [sp.SendResult(m.id, sp.SENT) for m in msgs]

        with unittest.mock.patch.object(sp, "is_development_mode", return_value=True):
            await bs.send_now(self.maker, ids, send_fn=fake_send)
        self.assertIn("/t/c/", seen["u1@x.test"])
        self.assertIn("/t/o/", seen["u1@x.test"])
        self.assertEqual(seen["u2@x.test"], '<a href="https://s.test">x</a>')  # OTP-style mail is left untouched


if __name__ == "__main__":
    import unittest.mock  # noqa: F401
    unittest.main()
