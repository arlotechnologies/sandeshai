"""Own sending engine: deliver straight to the recipient's mail server (MX), no third-party relay.

Per recipient domain it resolves MX records (falling back to the A record, per RFC 5321), connects in preference
order, upgrades to TLS when the server offers it, throttles politely, and maps the server's reply to
sent / bounce / transient exactly like the relay transport does. Runs in worker threads.
"""

import logging
import smtplib
import socket
import ssl
import threading
import time
from typing import Callable, Dict, List, Optional, Tuple

from app.config import get_settings
from app.services import send_providers as sp

logger = logging.getLogger(__name__)

MX_CACHE_SECONDS = 300
MAX_MX_HOSTS = 3
CONSECUTIVE_CONNECT_FAILURES_BEFORE_GIVING_UP_ON_DOMAIN = 2


class DNSLookupError(Exception):
    def __init__(self, message: str, permanent: bool):
        super().__init__(message)
        self.permanent = permanent


def default_mx_lookup(domain: str) -> List[Tuple[int, str]]:
    """[(preference, host)] sorted. Raises DNSLookupError(permanent=True) when the domain cannot receive mail."""
    import dns.exception
    import dns.resolver

    try:
        answers = dns.resolver.resolve(domain, "MX", lifetime=8.0)
        mx = sorted((int(r.preference), str(r.exchange).rstrip(".")) for r in answers)
        if len(mx) == 1 and mx[0][1] == "":
            raise DNSLookupError(f"{domain} publishes a null MX (does not accept mail)", permanent=True)  # RFC 7505
        return mx
    except dns.resolver.NXDOMAIN:
        raise DNSLookupError(f"Domain {domain} does not exist", permanent=True)
    except dns.resolver.NoAnswer:
        pass  # no MX: implicit MX is the domain itself if it has an address record
    except (dns.exception.Timeout, dns.resolver.NoNameservers) as exc:
        raise DNSLookupError(f"DNS lookup for {domain} failed: {type(exc).__name__}", permanent=False)
    try:
        dns.resolver.resolve(domain, "A", lifetime=8.0)
        return [(0, domain)]
    except dns.resolver.NoAnswer:
        raise DNSLookupError(f"{domain} has no MX or address record", permanent=True)
    except dns.resolver.NXDOMAIN:
        raise DNSLookupError(f"Domain {domain} does not exist", permanent=True)
    except Exception as exc:
        raise DNSLookupError(f"DNS lookup for {domain} failed: {type(exc).__name__}", permanent=False)


class MXResolver:
    def __init__(self, lookup: Callable[[str], List[Tuple[int, str]]] = default_mx_lookup, ttl: float = MX_CACHE_SECONDS):
        self._lookup, self._ttl = lookup, ttl
        self._cache: Dict[str, Tuple[float, List[str]]] = {}
        self._lock = threading.Lock()

    def hosts(self, domain: str) -> List[str]:
        domain = domain.lower()
        with self._lock:
            hit = self._cache.get(domain)
            if hit and time.monotonic() - hit[0] < self._ttl:
                return hit[1]
        hosts = [h for _, h in self._lookup(domain)][:MAX_MX_HOSTS]  # permanent errors propagate and are not cached
        with self._lock:
            self._cache[domain] = (time.monotonic(), hosts)
        return hosts


_default_resolver = MXResolver()
_domain_limiters: Dict[Tuple[str, float], sp.TokenBucket] = {}
_domain_limiters_lock = threading.Lock()


def domain_limiter(domain: str, rate: float) -> sp.TokenBucket:
    """One shared bucket per recipient domain so parallel connections together stay polite."""
    with _domain_limiters_lock:
        key = (domain, rate)
        if key not in _domain_limiters:
            _domain_limiters[key] = sp.TokenBucket(rate)
        return _domain_limiters[key]


class DirectSession(sp.SMTPSession):
    """An SMTP session to one recipient domain's MX hosts (tries them in preference order)."""

    def __init__(self, cfg: sp.TransportConfig, hosts: List[str], helo: str, source_ip: str, require_tls: bool):
        super().__init__(cfg)
        self.hosts, self.helo, self.source_ip, self.require_tls = hosts, helo, source_ip, require_tls
        self.tls = False

    def _connect(self) -> smtplib.SMTP:
        last: Optional[Exception] = None
        for host in self.hosts:
            server: Optional[smtplib.SMTP] = None
            try:
                server = smtplib.SMTP(local_hostname=self.helo or None, timeout=self.cfg.timeout,
                                      source_address=(self.source_ip, 0) if self.source_ip else None)
                server.connect(host, self.cfg.port)
                server.ehlo_or_helo_if_needed()
                self.tls = False
                if server.has_extn("starttls"):
                    # Opportunistic TLS: servers' certificates are routinely mismatched, so encrypt without verifying
                    # (the same behaviour as every other MTA); `require_tls` only insists that encryption is offered.
                    ctx = ssl.create_default_context()
                    ctx.check_hostname, ctx.verify_mode = False, ssl.CERT_NONE
                    server.starttls(context=ctx)
                    server.ehlo()
                    self.tls = True
                elif self.require_tls:
                    raise smtplib.SMTPNotSupportedError(f"{host} does not offer STARTTLS")
                return server
            except Exception as exc:
                last = exc
                logger.info(f"[Direct] {host} unavailable: {type(exc).__name__}: {exc}")
                if server is not None:
                    try:
                        server.close()
                    except Exception:
                        pass
        raise ConnectionError(f"No MX host reachable ({type(last).__name__}: {last})" if last else "No MX host reachable")  # code-less => counted as a connection failure


def send_direct(cfg: sp.TransportConfig, messages: List[sp.OutboundMessage], limiter: sp.TokenBucket,
                resolver: Optional[MXResolver] = None, session_factory=DirectSession) -> List[sp.SendResult]:
    """Deliver each message to its recipient's own mail server. Never raises; every message gets a result."""
    s = get_settings()
    resolver = resolver or _default_resolver
    by_domain: Dict[str, List[sp.OutboundMessage]] = {}
    for m in messages:
        by_domain.setdefault(m.to_email.rsplit("@", 1)[-1].strip().lower(), []).append(m)

    results: Dict[str, sp.SendResult] = {}
    for domain, group in by_domain.items():
        try:
            hosts = resolver.hosts(domain)
        except DNSLookupError as exc:
            kind = sp.BOUNCE if exc.permanent else sp.TRANSIENT
            for m in group:
                results[m.id] = sp.SendResult(m.id, kind, code=550 if exc.permanent else None, error=str(exc))
            continue
        except Exception as exc:
            for m in group:
                results[m.id] = sp.SendResult(m.id, sp.TRANSIENT, error=f"MX lookup failed: {type(exc).__name__}")
            continue

        bucket = domain_limiter(domain, s.direct_domain_rate)
        dcfg = sp.TransportConfig(host=domain, port=s.direct_port, encryption="NONE", timeout=s.direct_connect_timeout, mode="direct")
        session = session_factory(dcfg, hosts, s.direct_helo_hostname, s.direct_source_ip, s.direct_require_tls)
        connect_failures, sent_on_connection = 0, 0
        try:
            for i, m in enumerate(group):
                if connect_failures >= CONSECUTIVE_CONNECT_FAILURES_BEFORE_GIVING_UP_ON_DOMAIN:
                    # The domain's servers are unreachable: don't wait out a timeout per message
                    for rest in group[i:]:
                        results[rest.id] = sp.SendResult(rest.id, sp.TRANSIENT, error="Recipient mail servers unreachable")
                    break
                bucket.acquire()
                limiter.acquire()
                if sent_on_connection >= s.direct_max_per_connection:
                    session.close()  # reconnect lazily: long sessions get throttled or dropped by large providers
                    sent_on_connection = 0
                res = session.send(m)
                results[m.id] = res
                sent_on_connection += 1
                connect_failures = connect_failures + 1 if (res.kind == sp.TRANSIENT and res.code is None) else 0
        finally:
            session.close()
    return [results[m.id] for m in messages]
