"""Small in-process sliding-window rate limiter (per API key). Multi-process deployments get a per-process limit,
which is still a hard ceiling against runaway clients; swap `allow` for a Redis counter if a global limit is needed."""

import threading
import time
from collections import defaultdict, deque
from typing import Deque, Dict, Optional, Tuple


class SlidingWindowLimiter:
    def __init__(self, limit: int, window_seconds: float = 60.0):
        self.limit, self.window = limit, window_seconds
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str, now: Optional[float] = None) -> Tuple[bool, int]:
        """(allowed, retry_after_seconds)."""
        if self.limit <= 0:
            return True, 0
        now = time.monotonic() if now is None else now
        with self._lock:
            q = self._hits[key]
            while q and now - q[0] >= self.window:
                q.popleft()
            if len(q) >= self.limit:
                return False, max(1, int(self.window - (now - q[0])) + 1)
            q.append(now)
            return True, 0


class RedisWindowLimiter:
    """Cross-process limiter: one Redis counter per key per window (fixed window). Fails open to the in-process
    sliding window if Redis is unreachable, so an outage never blocks customer sends."""

    def __init__(self, limit: int, url: str, window_seconds: int = 60, client=None):
        self.limit, self.window = limit, int(window_seconds)
        self._fallback = SlidingWindowLimiter(limit, window_seconds)
        self._client = client
        self._url = url

    def _redis(self):
        if self._client is None:
            import redis

            self._client = redis.Redis.from_url(self._url, socket_timeout=0.25, socket_connect_timeout=0.25)
        return self._client

    def allow(self, key: str, now: Optional[float] = None) -> Tuple[bool, int]:
        if self.limit <= 0:
            return True, 0
        try:
            t = time.time() if now is None else now
            bucket = int(t // self.window)
            name = f"rl:{key}:{bucket}"
            r = self._redis()
            pipe = r.pipeline()
            pipe.incr(name)
            pipe.expire(name, self.window + 1)
            count = int(pipe.execute()[0])
        except Exception:
            return self._fallback.allow(key, now)
        if count > self.limit:
            return False, max(1, int(self.window - (t % self.window)) + 1)
        return True, 0


def make_limiter(limit: int, redis_url: str = ""):
    return RedisWindowLimiter(limit, redis_url) if redis_url else SlidingWindowLimiter(limit)
