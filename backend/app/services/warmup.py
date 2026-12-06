"""Sending-domain warm-up: a new domain/IP has no reputation, so daily volume must ramp up gradually.

The curve is (days since warm-up started -> max messages per rolling 24h). After the last step the domain is
only limited by its own `daily_limit` (0 = unlimited). Transactional mail (priority >= 10) is never held back.
"""

from datetime import datetime
from typing import Optional

WARMUP_CURVE = [(1, 20), (2, 40), (3, 80), (5, 200), (7, 500), (10, 1000), (14, 2000), (21, 5000), (28, 10000), (35, 25000), (42, 50000)]
UNLIMITED = 10 ** 9


def warmup_day(started_at: Optional[datetime], now: Optional[datetime] = None) -> int:
    if started_at is None:
        return 0
    return max(1, (((now or datetime.utcnow()) - started_at).days) + 1)


def warmup_cap(started_at: Optional[datetime], now: Optional[datetime] = None) -> int:
    """Max sends per 24h from warm-up alone. No warm-up configured -> unlimited."""
    if started_at is None:
        return UNLIMITED
    day = warmup_day(started_at, now)
    cap = WARMUP_CURVE[0][1]
    for d, c in WARMUP_CURVE:
        if day >= d:
            cap = c
    return UNLIMITED if day > WARMUP_CURVE[-1][0] else cap


def effective_daily_cap(daily_limit: Optional[int], started_at: Optional[datetime], now: Optional[datetime] = None) -> int:
    caps = [warmup_cap(started_at, now)]
    if daily_limit and daily_limit > 0:
        caps.append(daily_limit)
    return min(caps)
