"""In-memory sliding-window rate limiter for API protection & abuse throttling."""

from collections import defaultdict, deque
from threading import Lock
import time


class SlidingWindowRateLimiter:
    """Thread-safe sliding window counter per client key."""

    def __init__(self, max_requests: int = 240, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check_and_record(self, key: str) -> tuple[bool, int]:
        """Return (allowed, remaining) for the current window."""
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            bucket = self._buckets[key]
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= self.max_requests:
                return False, 0
            bucket.append(now)
            return True, max(0, self.max_requests - len(bucket))

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()
