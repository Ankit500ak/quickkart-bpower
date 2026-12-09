"""In-process throttling for the auth endpoints (red-team D-6 / I-04).

Deliberately small and dependency-free: a sliding-window counter per
key, kept in memory. That is the right size for this deployment (one
API process on Render's free tier); a multi-process deployment would
move the counters to Redis and keep the same interface.

Two limiters are used by the auth router:

- login: FAILED attempts keyed by (email, client IP) — a handful of
  failures inside the window locks that pair out with a 429, while the
  same account from another network (or another account from the same
  network) is unaffected. A successful login clears the pair's count.
- login account ceiling: FAILED attempts keyed by email alone, with a
  higher threshold — a backstop for attackers whose source IP rotates
  per request (NAT pools, botnets), where the pair key never repeats.
  The trade-off is the standard one for account throttling: sustained
  failures against one account briefly lock that account for everyone.
- register: ALL attempts keyed by client IP — a light ceiling against
  mass account creation.
"""

import time
from collections import defaultdict, deque

from .config import settings


class SlidingWindowLimiter:
    def __init__(self, max_events: int, window_seconds: float):
        self.max_events = max_events
        self.window_seconds = window_seconds
        self._events: dict[str, deque[float]] = defaultdict(deque)

    def _prune(self, key: str, now: float) -> deque[float]:
        events = self._events[key]
        cutoff = now - self.window_seconds
        while events and events[0] <= cutoff:
            events.popleft()
        return events

    def is_limited(self, key: str) -> bool:
        return len(self._prune(key, time.monotonic())) >= self.max_events

    def record(self, key: str) -> None:
        now = time.monotonic()
        self._prune(key, now).append(now)

    def clear(self, key: str) -> None:
        self._events.pop(key, None)

    def reset(self) -> None:
        """Drop all counters (used by tests)."""
        self._events.clear()


login_failure_limiter = SlidingWindowLimiter(
    max_events=settings.login_max_failures,
    window_seconds=settings.login_window_seconds,
)
login_account_limiter = SlidingWindowLimiter(
    max_events=15,
    window_seconds=settings.login_window_seconds,
)
register_attempt_limiter = SlidingWindowLimiter(
    max_events=settings.register_max_attempts,
    window_seconds=settings.register_window_seconds,
)
