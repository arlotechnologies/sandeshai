"""Email-logs API, API-key rate limit, monthly plan quota, and the Stripe billing adapter/webhooks.
Run from backend/:  python -m unittest tests.test_platform_limits -v
"""

import hashlib
import hmac
import json
import os
import tempfile
import time
import unittest
import uuid
from datetime import datetime
from unittest.mock import patch
from urllib.parse import parse_qs

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.billing.provider_adapter import StripeBillingAdapter
from app.config import get_settings
from app.database import Base, get_db
from app.main import app
from app.middleware.api_key_auth import hash_api_key
from app.models.models import (
    APIKey, BillingEvent, Email, EmailEvent, EmailStatus, MemberRole, Organization, OrganizationMember, Plan, PlanFeature, Subscription,
    User, Workspace,
)
from app.utils.rate_limit import SlidingWindowLimiter, RedisWindowLimiter

KEY = "nx_live_limitskey"


class LimitsAndLogsTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{self._tmp.name}", connect_args={"timeout": 60})
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.maker = async_sessionmaker(self.engine, class_=AsyncSession, expire_on_commit=False)
        self.s = get_settings()
        self._saved = (self.s.api_rate_per_minute, self.s.billing_provider, self.s.stripe_secret_key, self.s.stripe_webhook_secret)
        async with self.maker() as db:
            org = Organization(name="Acme", slug=f"acme-{uuid.uuid4().hex[:6]}")
            db.add(org)
            await db.flush()
            ws = Workspace(organization_id=org.id, name="W")
            user = User(email=f"o-{uuid.uuid4().hex[:6]}@acme.test", name="Owner")
            db.add_all([ws, user])
            await db.flush()
            db.add(OrganizationMember(organization_id=org.id, user_id=user.id, role=MemberRole.OWNER))
            db.add(APIKey(workspace_id=ws.id, name="k", key_hash=hash_api_key(KEY), key_prefix="nx_live_limi", permissions=["emails:send"]))
            await db.commit()
            self.org_id, self.ws_id, self.user_email = org.id, ws.id, user.email

        async def override_db():
            async with self.maker() as s:
                yield s

        app.dependency_overrides[get_db] = override_db
        self._p = [patch("app.api.v1.transactional.bulk_sender.send_now", lambda *a, **k: _noop()),
                   patch("app.services.send_providers.is_development_mode", return_value=True)]
        for p in self._p:
            p.start()

    async def asyncTearDown(self):
        for p in self._p:
            p.stop()
        app.dependency_overrides.pop(get_db, None)
        self.s.api_rate_per_minute, self.s.billing_provider, self.s.stripe_secret_key, self.s.stripe_webhook_secret = self._saved
        await self.engine.dispose()
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    def client(self, **headers):
        return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test", headers=headers)

    async def add_email(self, to, status=EmailStatus.SENT, ws=None, subject="Hello"):
        async with self.maker() as db:
            e = Email(workspace_id=ws or self.ws_id, subject=subject, body="b", to_email=to, from_email="a@acme.test", status=status,
                      scheduled_at=datetime.utcnow(), attempt_count=1, sent_at=datetime.utcnow())
            db.add(e)
            await db.commit()
            return e.id

    # ------------------------------------------------------------------ email logs
    async def test_logs_filter_search_stats_and_events(self):
        a = await self.add_email("alice@x.test", subject="Welcome aboard")
        await self.add_email("bob@x.test", EmailStatus.BOUNCED)
        await self.add_email("carol@x.test", EmailStatus.QUEUED)
        async with self.maker() as db:
            db.add_all([EmailEvent(workspace_id=self.ws_id, email_id=a, type="email.sent", data={}),
                        EmailEvent(workspace_id=self.ws_id, email_id=a, type="email.opened", data={})])
            await db.commit()
        async with self.client(**{"X-User-Email": self.user_email}) as c:
            q = f"?workspace_id={self.ws_id}"
            self.assertEqual(len((await c.get(f"/api/v1/email-logs{q}")).json()), 3)
            self.assertEqual([r["to_email"] for r in (await c.get(f"/api/v1/email-logs{q}&status=bounced")).json()], ["bob@x.test"])
            self.assertEqual([r["to_email"] for r in (await c.get(f"/api/v1/email-logs{q}&q=welcome")).json()], ["alice@x.test"])
            self.assertEqual((await c.get(f"/api/v1/email-logs{q}&status=nonsense")).status_code, 422)
            st = (await c.get(f"/api/v1/email-logs/stats{q}")).json()
            self.assertEqual((st["attempted"], st["queued"], st["by_status"]["BOUNCED"]), (2, 1, 1))
            self.assertEqual(st["bounce_rate"], 50.0)
            self.assertEqual(st["open_rate"], 50.0)
            ev = (await c.get(f"/api/v1/email-logs/{a}/events")).json()
            self.assertEqual([e["type"] for e in ev], ["email.sent", "email.opened"])

    async def test_logs_are_tenant_isolated(self):
        async with self.maker() as db:
            org2 = Organization(name="Other", slug=f"o-{uuid.uuid4().hex[:6]}")
            db.add(org2)
            await db.flush()
            ws2 = Workspace(organization_id=org2.id, name="W2")
            db.add(ws2)
            await db.commit()
            other_ws = ws2.id
        other_email = await self.add_email("secret@y.test", ws=other_ws)
        async with self.client(**{"X-User-Email": self.user_email}) as c:
            self.assertEqual((await c.get(f"/api/v1/email-logs?workspace_id={other_ws}")).status_code, 403)
            self.assertEqual((await c.get(f"/api/v1/email-logs/{other_email}/events")).status_code, 403)

    # ------------------------------------------------------------------ rate limit + quota
    def test_sliding_window(self):
        lim = SlidingWindowLimiter(2, 10)
        self.assertTrue(lim.allow("k", now=0)[0] and lim.allow("k", now=1)[0])
        ok, retry = lim.allow("k", now=2)
        self.assertFalse(ok)
        self.assertGreaterEqual(retry, 8)
        self.assertTrue(lim.allow("k", now=10.5)[0])  # first hit aged out
        self.assertTrue(lim.allow("other", now=2)[0])  # independent per key
        self.assertTrue(SlidingWindowLimiter(0).allow("k")[0])  # 0 = unlimited

    async def test_api_key_rate_limit_returns_429_with_retry_after(self):
        self.s.api_rate_per_minute = 2
        body = {"from": "a@acme.test", "to": "u@x.test", "subject": "Hi", "text": "Hello"}
        async with self.client(**{"X-API-Key": KEY}) as c:
            codes = [(await c.post("/api/v1/emails", json=body)).status_code for _ in range(3)]
            last = await c.post("/api/v1/emails", json=body)
        self.assertEqual(codes, [202, 202, 429])
        self.assertIn("retry-after", last.headers)

    async def test_monthly_quota_blocks_sending_over_plan(self):
        self.s.api_rate_per_minute = 0
        async with self.maker() as db:
            plan = Plan(code="TINY", name="Tiny", monthly_price=0)
            db.add(plan)
            await db.flush()
            db.add(PlanFeature(plan_id=plan.id, feature_key="monthly_email_sends", enabled=True, limit_value=2))
            db.add(Subscription(organization_id=self.org_id, plan_id=plan.id, provider="local_mock", status="ACTIVE"))
            await db.commit()
        body = {"from": "a@acme.test", "subject": "Hi", "text": "Hello"}
        async with self.client(**{"X-API-Key": KEY}) as c:
            self.assertEqual((await c.post("/api/v1/emails", json={**body, "to": "a@x.test"})).status_code, 202)
            self.assertEqual((await c.post("/api/v1/emails", json={**body, "to": ["b@x.test", "c@x.test"]})).status_code, 429)  # 1 used + 2 > 2
            self.assertEqual((await c.post("/api/v1/emails", json={**body, "to": "b@x.test"})).status_code, 202)
            r = await c.post("/api/v1/emails", json={**body, "to": "d@x.test"})
            self.assertEqual(r.status_code, 429)
            self.assertIn("limit", r.json()["detail"].lower())

    # ------------------------------------------------------------------ stripe
    async def test_stripe_adapter_sends_authoritative_price_and_metadata(self):
        seen = []

        def handler(request: httpx.Request):
            seen.append((request.url.path, parse_qs(request.content.decode()), request.headers["authorization"]))
            if request.url.path == "/v1/customers":
                return httpx.Response(200, json={"id": "cus_123"})
            return httpx.Response(200, json={"id": "cs_1", "url": "https://checkout.stripe.com/c/cs_1"})
        ad = StripeBillingAdapter("sk_test_x", transport=httpx.MockTransport(handler))
        cust = await ad.create_customer("org-1", "o@acme.test", "Owner")
        out = await ad.create_checkout_session("org-1", cust, "PRO", 4900, "yearly", "https://app.test/ok", "https://app.test/no")
        self.assertEqual(out["checkout_url"], "https://checkout.stripe.com/c/cs_1")
        form = seen[1][1]
        self.assertEqual(seen[1][2], "Bearer sk_test_x")
        self.assertEqual(form["line_items[0][price_data][unit_amount]"], ["4900"])
        self.assertEqual(form["line_items[0][price_data][recurring][interval]"], ["year"])
        self.assertEqual(form["metadata[plan_code]"], ["PRO"])
        err = StripeBillingAdapter("k", transport=httpx.MockTransport(lambda r: httpx.Response(402, json={"error": {"message": "Card declined"}})))
        with self.assertRaises(RuntimeError):
            await err.create_customer("o", "e@x.test", "n")

    def test_stripe_signature_checks_secret_and_freshness(self):
        ad, secret, payload, now = StripeBillingAdapter("k"), "whsec_x", b'{"id":"evt_1"}', 1_000_000
        sig = lambda t, sec=secret: f"t={t},v1=" + hmac.new(sec.encode(), f"{t}.".encode() + payload, hashlib.sha256).hexdigest()  # noqa: E731
        self.assertTrue(ad.verify_webhook_signature(payload, sig(now), secret, now=now + 10))
        self.assertFalse(ad.verify_webhook_signature(payload, sig(now), secret, now=now + 1000))  # replay window
        self.assertFalse(ad.verify_webhook_signature(payload, sig(now, "whsec_other"), secret, now=now))
        self.assertFalse(ad.verify_webhook_signature(payload + b"x", sig(now), secret, now=now))
        self.assertFalse(ad.verify_webhook_signature(payload, "", secret, now=now))

    async def test_stripe_webhook_activates_updates_and_cancels_subscription(self):
        self.s.billing_provider, self.s.stripe_secret_key, self.s.stripe_webhook_secret = "stripe", "sk_test_x", "whsec_t"
        async with self.maker() as db:
            db.add(Plan(code="PRO", name="Pro", monthly_price=4900))
            await db.commit()

        async def post(event):
            raw = json.dumps(event).encode()
            t = int(time.time())
            sig = f"t={t},v1=" + hmac.new(b"whsec_t", f"{t}.".encode() + raw, hashlib.sha256).hexdigest()
            async with self.client() as c:
                return await c.post("/api/v1/billing/webhooks/stripe", content=raw, headers={"Stripe-Signature": sig, "Content-Type": "application/json"})

        async def sub():
            async with self.maker() as db:
                return (await db.execute(select(Subscription).where(Subscription.organization_id == self.org_id))).scalar_one_or_none()

        done = {"id": "evt_1", "type": "checkout.session.completed", "data": {"object": {
            "customer": "cus_1", "subscription": "sub_1", "client_reference_id": str(self.org_id), "metadata": {"organization_id": str(self.org_id), "plan_code": "PRO", "interval": "monthly"}}}}
        self.assertEqual((await post(done)).json()["status"], "PROCESSED")
        s = await sub()
        self.assertEqual((s.status, s.provider, s.provider_subscription_id), ("ACTIVE", "stripe", "sub_1"))
        self.assertEqual((await post(done)).json()["status"], "IGNORED")  # idempotent replay
        await post({"id": "evt_2", "type": "invoice.payment_failed", "data": {"object": {"subscription": "sub_1"}}})
        self.assertEqual((await sub()).status, "PAST_DUE")
        await post({"id": "evt_3", "type": "invoice.paid", "data": {"object": {"subscription": "sub_1"}}})
        self.assertEqual((await sub()).status, "ACTIVE")
        await post({"id": "evt_4", "type": "customer.subscription.deleted", "data": {"object": {"id": "sub_1"}}})
        self.assertEqual((await sub()).status, "CANCELLED")

    async def test_stripe_webhook_rejects_missing_or_bad_signature(self):
        self.s.billing_provider, self.s.stripe_secret_key, self.s.stripe_webhook_secret = "stripe", "sk_test_x", "whsec_t"
        async with self.client() as c:
            self.assertEqual((await c.post("/api/v1/billing/webhooks/stripe", json={"id": "evt_x"})).status_code, 401)
            r = await c.post("/api/v1/billing/webhooks/stripe", json={"id": "evt_x"}, headers={"Stripe-Signature": "t=1,v1=bad"})
            self.assertEqual(r.status_code, 401)
        async with self.maker() as db:
            self.assertEqual((await db.execute(select(BillingEvent))).scalars().all(), [])


async def _noop():
    return None


if __name__ == "__main__":
    unittest.main()



class _FakePipe:
    def __init__(self, store): self.store, self.ops = store, []
    def incr(self, k): self.ops.append(k)
    def expire(self, k, s): pass
    def execute(self):
        out = []
        for k in self.ops:
            self.store[k] = self.store.get(k, 0) + 1
            out.append(self.store[k])
        return out


class _FakeRedis:
    def __init__(self): self.store = {}
    def pipeline(self): return _FakePipe(self.store)


class _DownRedis:
    def pipeline(self): raise ConnectionError("down")


class RedisLimiterTests(unittest.TestCase):
    def test_shared_counter_blocks_after_limit(self):
        shared = _FakeRedis()
        a = RedisWindowLimiter(2, "x", client=shared)
        b = RedisWindowLimiter(2, "x", client=shared)  # second "worker" sharing the same Redis
        self.assertTrue(a.allow("k", now=100.0)[0])
        self.assertTrue(b.allow("k", now=101.0)[0])
        ok, retry = a.allow("k", now=102.0)
        self.assertFalse(ok)
        self.assertGreaterEqual(retry, 1)
        self.assertTrue(a.allow("k", now=121.0)[0])  # next window

    def test_fails_open_to_local_limit_when_redis_down(self):
        lim = RedisWindowLimiter(1, "x", client=_DownRedis())
        self.assertTrue(lim.allow("k", now=1.0)[0])
        self.assertFalse(lim.allow("k", now=2.0)[0])
