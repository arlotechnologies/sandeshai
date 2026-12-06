"""Stage 4 tests: own sending engine (direct-to-MX), routing + relay fallback, warm-up caps, readiness, VERP bounces.
Run from backend/:  python -m unittest tests.test_direct_transport -v
"""

import os
import tempfile
import unittest
import uuid
from datetime import datetime, timedelta
from unittest.mock import patch

from aiosmtpd.controller import Controller
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import get_settings
from app.database import Base
from app.inbound_smtp import decode_verp, handle_bounce_message
from app.models.models import Email, EmailStatus, Organization, SendingDomain, SuppressionList, Workspace
from app.services import bulk_sender as bs
from app.services import direct_transport as dt
from app.services import readiness, warmup
from app.services import send_providers as sp


class Recorder:
    """Fake recipient mail server. `reject` maps recipient -> SMTP response."""

    def __init__(self, reject=None):
        self.received, self.reject = [], reject or {}

    async def handle_RCPT(self, server, session, envelope, address, rcpt_options):
        if address in self.reject:
            return self.reject[address]
        envelope.rcpt_tos.append(address)
        return "250 OK"

    async def handle_DATA(self, server, session, envelope):
        self.received.append((envelope.mail_from, list(envelope.rcpt_tos), envelope.content))
        return "250 OK"


def msg(i, to, **kw):
    return sp.OutboundMessage(id=str(i), from_email="a@acme.test", from_name="A", to_email=to, subject="Hi", body_text="Hello", **kw)


def resolver_for(mapping):
    def lookup(domain):
        if domain not in mapping:
            raise dt.DNSLookupError("Domain does not exist", permanent=True)
        v = mapping[domain]
        if isinstance(v, Exception):
            raise v
        return [(10, h) for h in v]
    return dt.MXResolver(lookup)


class DirectTransportTests(unittest.TestCase):
    def setUp(self):
        self.server = Recorder(reject={"bad@x.test": "550 5.1.1 User unknown", "slow@x.test": "451 4.7.1 Try again later"})
        import socket
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        self.ctl = Controller(self.server, hostname="127.0.0.1", port=port)
        self.ctl.start()
        self.s = get_settings()
        self._saved = (self.s.direct_port, self.s.direct_domain_rate, self.s.direct_helo_hostname)
        self.s.direct_port, self.s.direct_domain_rate, self.s.direct_helo_hostname = port, 0, "mx.test"

    def tearDown(self):
        self.ctl.stop()
        self.s.direct_port, self.s.direct_domain_rate, self.s.direct_helo_hostname = self._saved

    def run_direct(self, messages, mapping):
        return dt.send_direct(sp.TransportConfig("direct", mode="direct"), messages, sp.TokenBucket(0), resolver=resolver_for(mapping))

    def test_delivers_to_resolved_mx_and_classifies_replies(self):
        res = self.run_direct([msg(1, "ok@x.test"), msg(2, "bad@x.test"), msg(3, "slow@x.test")], {"x.test": ["127.0.0.1"]})
        self.assertEqual([r.kind for r in res], [sp.SENT, sp.BOUNCE, sp.TRANSIENT])
        self.assertEqual(self.server.received[0][1], ["ok@x.test"])

    def test_uses_verp_envelope_sender(self):
        self.run_direct([msg(1, "ok@x.test", envelope_from="b+abc@bounces.acme.test")], {"x.test": ["127.0.0.1"]})
        self.assertEqual(self.server.received[0][0], "b+abc@bounces.acme.test")

    def test_falls_through_dead_mx_to_next_host(self):
        res = self.run_direct([msg(1, "ok@x.test")], {"x.test": ["127.0.0.2.invalid", "127.0.0.1"]})
        self.assertEqual(res[0].kind, sp.SENT)

    def test_missing_domain_is_a_hard_bounce_and_dns_outage_is_transient(self):
        res = self.run_direct([msg(1, "u@nope.test"), msg(2, "u@flaky.test")],
                              {"flaky.test": dt.DNSLookupError("timeout", permanent=False)})
        self.assertEqual([r.kind for r in res], [sp.BOUNCE, sp.TRANSIENT])

    def test_unreachable_domain_gives_up_quickly(self):
        self.s.direct_port = 1  # nothing listens
        res = self.run_direct([msg(i, f"u{i}@x.test") for i in range(6)], {"x.test": ["127.0.0.1"]})
        self.assertTrue(all(r.kind == sp.TRANSIENT and r.code is None for r in res))

    def test_require_tls_refuses_plaintext_servers(self):
        self.s.direct_require_tls = True
        try:
            res = self.run_direct([msg(1, "ok@x.test")], {"x.test": ["127.0.0.1"]})
        finally:
            self.s.direct_require_tls = False
        self.assertEqual(res[0].kind, sp.TRANSIENT)
        self.assertEqual(self.server.received, [])

    def test_mx_lookup_is_cached(self):
        calls = []
        r = dt.MXResolver(lambda d: calls.append(d) or [(5, "mx.x.test")])
        r.hosts("x.test"); r.hosts("X.test")
        self.assertEqual(len(calls), 1)


class WarmupAndReadinessTests(unittest.TestCase):
    def test_curve_ramps_then_unlimits(self):
        now = datetime(2026, 1, 1)
        caps = [warmup.warmup_cap(now - timedelta(days=d), now) for d in (0, 1, 4, 13, 41, 60)]
        self.assertEqual(caps, [20, 40, 200, 2000, 50000, warmup.UNLIMITED])
        self.assertEqual(warmup.warmup_cap(None, now), warmup.UNLIMITED)

    def test_daily_limit_and_warmup_take_the_lower(self):
        now = datetime(2026, 1, 1)
        self.assertEqual(warmup.effective_daily_cap(10, now, now), 10)
        self.assertEqual(warmup.effective_daily_cap(5000, now, now), 20)
        self.assertEqual(warmup.effective_daily_cap(0, None, now), warmup.UNLIMITED)

    def test_readiness_reports_blocked_port_and_listed_ip(self):
        s = get_settings()
        saved = (s.direct_enabled, s.direct_helo_hostname, s.direct_source_ip, s.direct_return_path_domain)
        s.direct_enabled, s.direct_helo_hostname, s.direct_source_ip, s.direct_return_path_domain = True, "mx.acme.test", "203.0.113.9", "bounces.acme.test"

        def resolve(name, rtype):
            if name == "mx.acme.test":
                return ["203.0.113.9"]
            if name.endswith("in-addr.arpa"):
                return ["mx.acme.test."]
            if name.endswith("zen.spamhaus.org"):
                return ["127.0.0.2"]
            raise LookupError(name)

        def blocked(host, port, timeout):
            raise OSError("blocked")
        try:
            r = readiness.run_readiness(connect=blocked, resolve=resolve)
            by = {c["name"]: c for c in r["checks"]}
            self.assertFalse(r["ready"])
            self.assertFalse(by["outbound_port_25"]["ok"])
            self.assertTrue(by["helo_hostname"]["ok"])
            self.assertFalse(by["blocklists"]["ok"])
            self.assertIn("spamhaus", by["blocklists"]["detail"])
            def clean(n, t):
                if n == "mx.acme.test":
                    return ["203.0.113.9"]
                if n.endswith("in-addr.arpa"):
                    return ["mx.acme.test."]
                raise LookupError(n)

            ok = readiness.run_readiness(connect=lambda *a: None, resolve=clean)
            self.assertTrue(ok["ready"], ok)
        finally:
            s.direct_enabled, s.direct_helo_hostname, s.direct_source_ip, s.direct_return_path_domain = saved

    def test_verp_decode(self):
        i = uuid.uuid4()
        self.assertEqual(decode_verp(f"b+{i.hex}@bounces.acme.test"), i)
        self.assertEqual(decode_verp(f"<b+{i.hex}@bounces.acme.test>"), i)
        self.assertIsNone(decode_verp("someone@acme.test"))


class RoutingTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{self._tmp.name}", connect_args={"timeout": 60})
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.maker = async_sessionmaker(self.engine, class_=AsyncSession, expire_on_commit=False)
        self.s = get_settings()
        self._saved = {k: getattr(self.s, k) for k in ("direct_enabled", "direct_return_path_domain", "direct_fallback_to_relay", "bulk_smtp_host", "bulk_connections", "bulk_daily_quota")}
        self.s.direct_enabled, self.s.direct_return_path_domain, self.s.direct_fallback_to_relay = True, "bounces.acme.test", True
        self.s.bulk_smtp_host, self.s.bulk_connections, self.s.bulk_daily_quota = "relay.test", 1, 0
        self._p = patch("app.services.send_providers.is_development_mode", return_value=False)
        self._p.start()
        async with self.maker() as db:
            org = Organization(name="Acme", slug=f"acme-{uuid.uuid4().hex[:6]}")
            db.add(org)
            await db.flush()
            ws = Workspace(organization_id=org.id, name="W")
            db.add(ws)
            await db.flush()
            self.ws_id = ws.id
            for name, transport in (("acme.test", "direct"), ("relayed.test", "relay")):
                db.add(SendingDomain(workspace_id=ws.id, name=name, status="VERIFIED", dkim_selector="s1", dkim_public_key="x",
                                     dkim_private_key_encrypted="x", transport=transport))
            await db.commit()

    async def asyncTearDown(self):
        self._p.stop()
        for k, v in self._saved.items():
            setattr(self.s, k, v)
        await self.engine.dispose()
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass

    async def queue(self, from_email, n=1, priority=0, to="u{}@x.test"):
        ids = []
        async with self.maker() as db:
            for i in range(n):
                e = Email(workspace_id=self.ws_id, subject="s", body="b", to_email=to.format(uuid.uuid4().hex[:6]), from_email=from_email,
                          status=EmailStatus.QUEUED, scheduled_at=datetime.utcnow(), attempt_count=0, priority=priority)
                db.add(e)
                await db.flush()
                ids.append(e.id)
            await db.commit()
        return ids

    async def test_direct_domain_goes_direct_with_verp_and_relay_domain_stays_on_relay(self):
        seen = []

        def fake(cfg, messages, limiter):
            seen.append((cfg.mode, [m.envelope_from for m in messages]))
            return [sp.SendResult(m.id, sp.SENT) for m in messages]
        a = await self.queue("hi@acme.test")
        b = await self.queue("hi@relayed.test")
        async with self.maker() as db:
            claimed = await bs.claim_batch(db, 10)
            await bs.process_batch(db, claimed, send_fn=fake)
        modes = {m: envs for m, envs in seen}
        self.assertEqual(set(modes), {"direct", "smtp"})
        self.assertEqual(modes["direct"], [f"b+{a[0].hex}@bounces.acme.test"])
        self.assertEqual(modes["smtp"], [None])

    async def test_connection_failure_on_direct_falls_back_to_relay(self):
        calls = []

        def fake(cfg, messages, limiter):
            calls.append(cfg.mode)
            if cfg.mode == "direct":
                return [sp.SendResult(m.id, sp.TRANSIENT, error="unreachable") for m in messages]
            return [sp.SendResult(m.id, sp.SENT) for m in messages]
        ids = await self.queue("hi@acme.test")
        async with self.maker() as db:
            await bs.process_batch(db, await bs.claim_batch(db, 10), send_fn=fake)
            row = (await db.execute(select(Email).where(Email.id == ids[0]))).scalar_one()
        self.assertEqual(calls, ["direct", "smtp"])
        self.assertEqual(row.status, EmailStatus.SENT)

    async def test_recipient_rejection_is_not_retried_via_relay(self):
        calls = []

        def fake(cfg, messages, limiter):
            calls.append(cfg.mode)
            return [sp.SendResult(m.id, sp.BOUNCE, code=550, error="no such user") for m in messages]
        await self.queue("hi@acme.test")
        async with self.maker() as db:
            await bs.process_batch(db, await bs.claim_batch(db, 10), send_fn=fake)
        self.assertEqual(calls, ["direct"])

    async def test_warmup_caps_bulk_but_never_transactional(self):
        async with self.maker() as db:
            d = (await db.execute(select(SendingDomain).where(SendingDomain.name == "acme.test"))).scalar_one()
            d.warmup_started_at = datetime.utcnow()  # day 1 -> 20/day
            await db.commit()
        await self.queue("hi@acme.test", n=30)
        await self.queue("hi@relayed.test", n=5)  # other domain is unaffected
        async with self.maker() as db:
            first = await bs.claim_batch(db, 100)
        self.assertEqual(len(first), 25)  # 20 warm-up + 5 other
        async with self.maker() as db:
            self.assertEqual(await bs.claim_batch(db, 100), [])  # day cap used up: the remaining 10 are held
            otp = await self.queue("hi@acme.test", n=1, priority=10)
            self.assertEqual(await bs.claim_batch(db, 100), otp)  # an OTP is never held back

    async def test_verp_bounce_suppresses_the_right_recipient(self):
        ids = await self.queue("hi@acme.test", to="victim@x.test")
        async with self.maker() as db:
            e = (await db.execute(select(Email).where(Email.id == ids[0]))).scalar_one()
            e.status, e.sent_at = EmailStatus.SENT, datetime.utcnow()
            await db.commit()
        dsn = (b"From: MAILER-DAEMON@x.test\r\nSubject: Undelivered Mail\r\n\r\nFinal-Recipient: rfc822; victim@x.test\r\n"
               b"Status: 5.1.1\r\nDiagnostic-Code: smtp; 550 5.1.1 User unknown\r\n")
        self.assertTrue(await handle_bounce_message(self.maker, f"b+{ids[0].hex}@bounces.acme.test", dsn))
        self.assertFalse(await handle_bounce_message(self.maker, f"b+{uuid.uuid4().hex}@bounces.acme.test", dsn))
        async with self.maker() as db:
            e = (await db.execute(select(Email).where(Email.id == ids[0]))).scalar_one()
            sup = (await db.execute(select(SuppressionList).where(SuppressionList.email == "victim@x.test"))).scalars().all()
        self.assertEqual(e.status, EmailStatus.BOUNCED)
        self.assertEqual(len(sup), 1)


if __name__ == "__main__":
    unittest.main()
