"""Pre-flight checks for running our own sending engine. Each check returns {name, ok, detail}; everything
external (DNS, sockets) is injectable so it can be tested without a network."""

import socket
from typing import Any, Callable, Dict, List, Optional

from app.config import get_settings

DNSBLS = ["zen.spamhaus.org", "b.barracudacentral.org", "bl.spamcop.net"]
PROBE_HOST = "gmail-smtp-in.l.google.com"


def _tcp_connect(host: str, port: int, timeout: float) -> None:
    with socket.create_connection((host, port), timeout=timeout):
        pass


def _resolve(name: str, rtype: str) -> List[str]:
    import dns.resolver

    return [str(r) for r in dns.resolver.resolve(name, rtype, lifetime=6.0)]


def check_port25(connect: Callable = _tcp_connect, host: str = PROBE_HOST) -> Dict[str, Any]:
    try:
        connect(host, 25, 8)
        return {"name": "outbound_port_25", "ok": True, "detail": f"Connected to {host}:25"}
    except Exception as exc:
        return {"name": "outbound_port_25", "ok": False,
                "detail": f"Cannot reach {host}:25 ({type(exc).__name__}). Most home/cloud networks block outbound port 25; use a VPS that allows it."}


def check_helo_and_rdns(resolve: Callable = _resolve) -> Dict[str, Any]:
    s = get_settings()
    helo = s.direct_helo_hostname
    if not helo:
        return {"name": "helo_hostname", "ok": False, "detail": "DIRECT_HELO_HOSTNAME is not set; use a hostname that resolves to this server's IP."}
    try:
        ips = resolve(helo, "A")
    except Exception as exc:
        return {"name": "helo_hostname", "ok": False, "detail": f"{helo} has no A record ({type(exc).__name__})"}
    out: Dict[str, Any] = {"name": "helo_hostname", "ok": True, "detail": f"{helo} -> {', '.join(ips)}"}
    ip = s.direct_source_ip or (ips[0] if ips else "")
    if ip:
        try:
            rev = ".".join(reversed(ip.split("."))) + ".in-addr.arpa"
            ptr = [p.rstrip(".") for p in resolve(rev, "PTR")]
            if helo.rstrip(".") not in ptr:
                out.update(ok=False, detail=f"Reverse DNS of {ip} is {ptr}, expected {helo}. Ask your host to set the PTR record.")
        except Exception as exc:
            out.update(ok=False, detail=f"{ip} has no reverse DNS (PTR) record ({type(exc).__name__}). Set it at your host.")
    return out


def check_dnsbl(ip: str, resolve: Callable = _resolve) -> Dict[str, Any]:
    if not ip:
        return {"name": "blocklists", "ok": False, "detail": "No sending IP configured (DIRECT_SOURCE_IP)"}
    rev = ".".join(reversed(ip.split(".")))
    listed = []
    for bl in DNSBLS:
        try:
            resolve(f"{rev}.{bl}", "A")
            listed.append(bl)
        except Exception:
            pass
    return {"name": "blocklists", "ok": not listed, "detail": f"{ip} is listed on: {', '.join(listed)}" if listed else f"{ip} is not on {len(DNSBLS)} checked lists"}


def run_readiness(connect: Callable = _tcp_connect, resolve: Callable = _resolve) -> Dict[str, Any]:
    s = get_settings()
    checks = [
        {"name": "enabled", "ok": bool(s.direct_enabled), "detail": "DIRECT_ENABLED is on" if s.direct_enabled else "Set DIRECT_ENABLED=true to turn the own engine on"},
        check_port25(connect),
        check_helo_and_rdns(resolve),
        check_dnsbl(s.direct_source_ip, resolve),
        {"name": "return_path", "ok": bool(s.direct_return_path_domain),
         "detail": s.direct_return_path_domain or "Set DIRECT_RETURN_PATH_DOMAIN so bounces return to us (VERP)"},
    ]
    return {"ready": all(c["ok"] for c in checks), "checks": checks}
