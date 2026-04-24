from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass
import math
from threading import Lock
import time


@dataclass(frozen=True, slots=True)
class RateLimitDecision:
    allowed: bool
    limit: int
    remaining: int
    reset_after_seconds: int
    retry_after_seconds: int | None = None


class InMemoryRateLimiter:
    def __init__(self, max_requests: int, window_seconds: int) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._requests: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(self, key: str) -> RateLimitDecision:
        now = time.time()

        with self._lock:
            bucket = self._requests[key]
            self._evict_expired(bucket, now)

            if len(bucket) >= self.max_requests:
                retry_after = max(1, math.ceil(self.window_seconds - (now - bucket[0])))
                return RateLimitDecision(
                    allowed=False,
                    limit=self.max_requests,
                    remaining=0,
                    reset_after_seconds=retry_after,
                    retry_after_seconds=retry_after,
                )

            bucket.append(now)
            reset_after = max(1, math.ceil(self.window_seconds - (now - bucket[0])))
            remaining = max(self.max_requests - len(bucket), 0)
            return RateLimitDecision(
                allowed=True,
                limit=self.max_requests,
                remaining=remaining,
                reset_after_seconds=reset_after,
            )

    def _evict_expired(self, bucket: deque[float], now: float) -> None:
        boundary = now - self.window_seconds
        while bucket and bucket[0] <= boundary:
            bucket.popleft()
