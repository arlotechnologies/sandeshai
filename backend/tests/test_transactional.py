"""Stage 1 tests: sender domains (DNS verification, DKIM) and the transactional email API.
Run from backend/:  python -m unittest tests.test_transactional -v
"""

import os
import tempfile
import unittest
import uuid
from datetime import datetime, timedelta
from unittest.mock import patch

import dkim
import httpx
from sqlalchemy import func, insert, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import get_settings
from app.database import Base, get_db
from app.main import app
from app.middleware.api_key_auth import hash_api_key
from app.models.models import APIKey, Email, EmailStatus, Organization, SendingDomain, SuppressionList, Workspace
from app.services import bulk_sender as bs
from app.services import domain_service as ds
from app.services import send_providers as sp

API_KEY = "nx_live_testkey123"
REAL_SEND_NOW = bs.send_now  # captured before tests patch the module attribute


def fake_dns(records):
    return lambda name: records.get(name, [])


class TransactionalTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{self._tmp.name}", connect_args={"timeout": 60})
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.maker = async_sessionmaker(self.engine, class_=AsyncSession, expire_on_commit=False)
        self.settings = get_settings()
        self._saved = (self.settings.mail_spf_include, self.settings.mail_require_verified_domain)
        self.settings.mail_spf_include = ""

        async with self.maker() as db:
            org = Organization(name="Acme", slug=f"acme-{uuid.uuid4().hex[:6]}")
            db.add(org)
            await db.flush()
            ws = Workspace(organization_id=org.id, name="W")
            db.add(ws)
            await db.flush()
            db.add(APIKey(workspace_id=ws.id, name="k", key_hash=hash_api_key(API_KEY), key_prefix="nx_live_test",
                          permissions=["emails:send", "emails:read"]))
            db.add(APIKey(workspace_id=ws.id, name="readonly", key_hash=hash_api_key("nx_live_readonly"), key_prefix="nx_live_read", permissions=["leads:read"]))
            await db.commit()
            self.ws_id = ws.id

        async def override_db():
            async with self.maker() as s:
                yield s

        app.dependency_overrides[get_db] = override_db
        self.sent_ids = []

        async def fake_send_now(session_factory, ids, send_fn=None):
            self.sent_ids.extend(ids)

        self._p = [patch("app.api.v1.transactional.bulk_sender.send_now", fake_send_now),
                   patch("app.services.send_providers.is_development_mode", return_value=True)]
        for p in self._p:
            p.start()
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")

    async def asyncTearDown(self):
        await self.client.aclose()
        for p in self._p:
            p.stop()
        app.dependency_overrides.pop(get_db, None)
        self.settings.mail_spf_include, self.settings.mail_require_verified_domain = self._saved
        await self.engine.dispose()
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def auth(self, key=API_KEY, **extra):
        return {"X-API-Key": key, **extra}

    # ------------------------------------------------------------------ domains
    async def test_domain_lifecycle_with_fake_dns(self):
        async with self.maker() as db:
            with self.assertRaises(ValueError):
                await ds.create_domain(db, self.ws_id, "not a domain")
            d = await ds.create_domain(db, self.ws_id, "Mail.Example.COM.")
            self.assertEqual(d.name, "mail.example.com")
            with self.assertRaises(ValueError):
                await ds.create_domain(db, self.ws_id, "mail.example.com")  # one owner per domain

            records = {r["purpose"]: r for r in ds.dns_records(d)}
            self.assertEqual(records["DKIM"]["name"], "sandesh._domainkey.mail.example.com")
            self.assertTrue(records["DKIM"]["value"].startswith("v=DKIM1; k=rsa; p="))

            await ds.verify_domain(db, d, fake_dns({}))
            self.assertEqual((d.status, d.spf_verified, d.dkim_verified), ("PENDING", False, False))

            dns = {d.name: ["v=spf1 include:_spf.example.net ~all"], records["DKIM"]["name"]: [records["DKIM"]["value"]]}
            await ds.verify_domain(db, d, fake_dns(dns))
            self.assertEqual(d.status, "VERIFIED")
            self.assertFalse(d.dmarc_verified)  # recommended, not required

            await ds.verify_domain(db, d, fake_dns({}))  # records vanished later
            self.assertEqual(d.status, "FAILED")

    async def test_dkim_key_is_wrong_in_dns_means_not_verified(self):
        async with self.maker() as db:
            d = await ds.create_domain(db, self.ws_id, "wrongkey.com")
            dns = {d.name: ["v=spf1 ~all"], f"sandesh._domainkey.{d.name}": ["v=DKIM1; k=rsa; p=AAAA"]}
            await ds.verify_domain(db, d, fake_dns(dns))
            self.assertEqual((d.spf_verified, d.dkim_verified, d.status), (True, False, "PENDING"))

    async def test_dkim_signature_verifies_against_published_key(self):
        keys = ds.generate_dkim_keypair()
        msg = sp.OutboundMessage("1", "hello@acme.test", "Acme", "u@x.test", "Your code", "123456",
                                 body_html="<b>123456</b>", dkim=sp.DKIMKey("acme.test", "sandesh", keys["private_pem"].encode()))
        raw = sp.serialize_message(msg)
        self.assertTrue(raw.startswith(b"DKIM-Signature:"))
        self.assertIn(b"\r\n", raw)
        dns = lambda name, timeout=5: f"v=DKIM1; k=rsa; p={keys['public_b64']}".encode()
        self.assertTrue(dkim.verify(raw, dnsfunc=dns))
        self.assertFalse(dkim.verify(raw.replace(b"Your code", b"Your c0de"), dnsfunc=dns))  # tampering breaks the signature

    async def test_unsigned_when_no_key(self):
        raw = sp.serialize_message(sp.OutboundMessage("1", "a@b.test", "", "u@x.test", "s", "b"))
        self.assertFalse(raw.startswith(b"DKIM-Signature:"))

    # ------------------------------------------------------------------ transactional API
    async def test_send_returns_202_and_queues_priority_mail(self):
        r = await self.client.post("/api/v1/emails", headers=self.auth(), json={
            "from": "Acme <no-reply@acme.test>", "to": "user@x.test", "subject": "Hi {{name}}",
            "html": "<p>Code: <b>{{code}}</b> for {{name}}</p>", "variables": {"name": "<Ann>", "code": "493021"}})
        self.assertEqual(r.status_code, 202, r.text)
        body = r.json()
        async with self.maker() as db:
            e = (await db.execute(select(Email).where(Email.id == uuid.UUID(body["id"])))).scalar_one()
        self.assertEqual((e.status, e.priority, e.category, e.lead_id, e.mailbox_id), (EmailStatus.QUEUED, 10, "transactional", None, None))
        self.assertEqual((e.subject, e.from_name, e.from_email), ("Hi <Ann>", "Acme", "no-reply@acme.test"))
        self.assertIn("&lt;Ann&gt;", e.body_html)          # values are escaped inside HTML
        self.assertIn("Code: 493021 for <Ann>", e.body)    # text part is derived from the html
        self.assertEqual(self.sent_ids, [e.id])            # an immediate send was scheduled

        got = await self.client.get(f"/api/v1/emails/{body['id']}", headers=self.auth())
        self.assertEqual(got.json()["status"], "QUEUED")

    async def test_scope_and_auth_are_enforced(self):
        payload = {"from": "a@acme.test", "to": "u@x.test", "subject": "s", "text": "t"}
        self.assertEqual((await self.client.post("/api/v1/emails", json=payload)).status_code, 401)
        self.assertEqual((await self.client.post("/api/v1/emails", headers=self.auth("nx_live_readonly"), json=payload)).status_code, 403)
        self.assertEqual((await self.client.post("/api/v1/emails", headers=self.auth("wrong"), json=payload)).status_code, 401)

    async def test_validation(self):
        base = {"from": "a@acme.test", "to": "u@x.test", "subject": "s", "text": "t"}
        for bad in ({**base, "to": "not-an-email"}, {**base, "to": []}, {**base, "to": [f"u{i}@x.test" for i in range(51)]},
                    {**base, "text": None}, {**base, "from": "nope"}):
            r = await self.client.post("/api/v1/emails", headers=self.auth(), json=bad)
            self.assertEqual(r.status_code, 422, bad)

    async def test_idempotency_key_prevents_double_send(self):
        payload = {"from": "a@acme.test", "to": ["a@x.test", "b@x.test"], "subject": "s", "text": "t"}
        first = await self.client.post("/api/v1/emails", headers=self.auth(**{"Idempotency-Key": "order-77"}), json=payload)
        again = await self.client.post("/api/v1/emails", headers=self.auth(**{"Idempotency-Key": "order-77"}), json=payload)
        self.assertEqual(first.json()["ids"], again.json()["ids"])
        self.assertTrue(again.json().get("idempotent_replay"))
        async with self.maker() as db:
            self.assertEqual((await db.execute(select(func.count(Email.id)))).scalar(), 2)

    async def test_unverified_domain_is_rejected_outside_development(self):
        payload = {"from": "a@acme.test", "to": "u@x.test", "subject": "s", "text": "t"}
        with patch("app.services.send_providers.is_development_mode", return_value=False):
            r = await self.client.post("/api/v1/emails", headers=self.auth(), json=payload)
            self.assertEqual(r.status_code, 403)
            self.assertIn("not verified", r.json()["detail"])
            async with self.maker() as db:  # once the domain is verified the same request is accepted
                d = await ds.create_domain(db, self.ws_id, "acme.test")
                await ds.verify_domain(db, d, fake_dns({d.name: ["v=spf1 ~all"], f"sandesh._domainkey.{d.name}": [f"v=DKIM1; k=rsa; p={d.dkim_public_key}"]}))
            self.assertEqual((await self.client.post("/api/v1/emails", headers=self.auth(), json=payload)).status_code, 202)

    async def test_suppressed_recipient_is_not_sent(self):
        async with self.maker() as db:
            db.add(SuppressionList(workspace_id=self.ws_id, email="bounced@x.test", reason="BOUNCED"))
            await db.commit()
        r = await self.client.post("/api/v1/emails", headers=self.auth(), json={
            "from": "a@acme.test", "to": ["bounced@x.test", "ok@x.test"], "subject": "s", "text": "t"})
        self.assertEqual(r.json()["suppressed"], ["bounced@x.test"])
        self.assertEqual(len(self.sent_ids), 1)

    async def test_other_workspaces_cannot_read_my_email(self):
        r = await self.client.post("/api/v1/emails", headers=self.auth(), json={"from": "a@acme.test", "to": "u@x.test", "subject": "s", "text": "t"})
        async with self.maker() as db:
            org = Organization(name="Other", slug=f"o-{uuid.uuid4().hex[:6]}")
            db.add(org)
            await db.flush()
            ws2 = Workspace(organization_id=org.id, name="W2")
            db.add(ws2)
            await db.flush()
            db.add(APIKey(workspace_id=ws2.id, name="k2", key_hash=hash_api_key("nx_live_other"), key_prefix="nx_live_oth", permissions=["emails:read"]))
            await db.commit()
        got = await self.client.get(f"/api/v1/emails/{r.json()['id']}", headers=self.auth("nx_live_other"))
        self.assertEqual(got.status_code, 404)

    # ------------------------------------------------------------------ delivery path
    async def test_transactional_mail_jumps_ahead_of_a_bulk_backlog(self):
        now = datetime.utcnow()
        mk = lambda i, prio, cat: dict(id=uuid.uuid4(), workspace_id=self.ws_id, subject=f"s{i}", body="b", to_email=f"u{i}@x.test",
                                      from_email="a@acme.test", status=EmailStatus.QUEUED, scheduled_at=now - timedelta(minutes=5),
                                      attempt_count=0, created_at=now - timedelta(minutes=5), updated_at=now, priority=prio, category=cat)
        bulk = [mk(i, 0, "campaign") for i in range(300)]
        otp = mk(999, 10, "transactional")
        otp["scheduled_at"] = otp["created_at"] = now  # newest of all, yet must go first
        async with self.maker() as db:
            await db.execute(insert(Email), bulk + [otp])
            await db.commit()
        async with self.maker() as db:
            claimed = await bs.claim_batch(db, 5)
        self.assertEqual(claimed[0], otp["id"])

    async def test_send_now_delivers_mailbox_less_mail_and_signs_it(self):
        async with self.maker() as db:
            d = await ds.create_domain(db, self.ws_id, "acme.test")
            await ds.verify_domain(db, d, fake_dns({d.name: ["v=spf1 ~all"], f"sandesh._domainkey.{d.name}": [f"v=DKIM1; k=rsa; p={d.dkim_public_key}"]}))
            e = Email(workspace_id=self.ws_id, subject="Code", body="1", to_email="u@x.test", from_email="hi@acme.test", from_name="Acme",
                      status=EmailStatus.QUEUED, priority=10, category="transactional", scheduled_at=datetime.utcnow())
            db.add(e)
            await db.commit()
            email_id = e.id
        seen = []

        def fake_send(cfg, messages, limiter):
            seen.extend(messages)
            return [sp.SendResult(m.id, sp.SENT, message_id="<x@test>") for m in messages]

        stats = await REAL_SEND_NOW(self.maker, [email_id], send_fn=fake_send)
        self.assertEqual(stats.get("sent"), 1)
        self.assertEqual(seen[0].from_name, "Acme")
        self.assertIsNotNone(seen[0].dkim)
        self.assertEqual(seen[0].dkim.domain, "acme.test")
        async with self.maker() as db:
            self.assertEqual((await db.execute(select(Email.status).where(Email.id == email_id))).scalar(), EmailStatus.SENT)


if __name__ == "__main__":
    unittest.main()
