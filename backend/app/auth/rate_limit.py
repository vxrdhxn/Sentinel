"""Login throttling (#102).

Counts failed sign-ins per client IP and per account in a sliding window. Once either
count reaches its limit, further attempts are refused with 429 and a ``Retry-After``
header until the oldest failure in the window expires. A successful sign-in clears the
account's failures, not the IP's, so one known password cannot reset an attacker's IP
budget.

State is in process memory. That matches the backend's single uvicorn worker (#75); with
several workers or replicas each keeps its own counts, so the effective limit multiplies.

Limits are read from settings at every call unless given to the constructor, so tests and
operators can change or disable them (``LOGIN_RATE_LIMIT_ENABLED=false``).
"""

from __future__ import annotations

import math
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass

from backend.app.config import settings

MAX_TRACKED_KEYS = 10_000


@dataclass(frozen=True)
class Throttle:
    """A refused attempt: which limit was hit, and how long until the next try."""

    scope: str  # "ip" or "account"
    retry_after: int  # seconds, at least 1


class LoginRateLimiter:
    def __init__(
        self,
        *,
        enabled: bool | None = None,
        max_failures_per_account: int | None = None,
        max_failures_per_ip: int | None = None,
        window_seconds: float | None = None,
        clock: Callable[[], float] = time.monotonic,
        max_keys: int = MAX_TRACKED_KEYS,
    ) -> None:
        self._enabled = enabled
        self._per_account = max_failures_per_account
        self._per_ip = max_failures_per_ip
        self._window = window_seconds
        self._clock = clock
        self._max_keys = max_keys
        self._failures: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    # Limits: constructor values, else the current settings.
    @property
    def enabled(self) -> bool:
        return settings.login_rate_limit_enabled if self._enabled is None else self._enabled

    @property
    def window(self) -> float:
        return settings.login_failure_window_seconds if self._window is None else self._window

    def _limits(self, ip: str, account: str) -> list[tuple[str, str, int]]:
        per_ip = settings.login_max_failures_per_ip if self._per_ip is None else self._per_ip
        per_account = (
            settings.login_max_failures_per_account
            if self._per_account is None
            else self._per_account
        )
        return [("ip", f"ip:{ip}", per_ip), ("account", f"account:{account}", per_account)]

    def check(self, ip: str, account: str) -> Throttle | None:
        """Return a ``Throttle`` if this attempt must be refused, else None."""
        if not self.enabled:
            return None
        now = self._clock()
        refusals: list[Throttle] = []
        with self._lock:
            for scope, key, limit in self._limits(ip, account):
                failures = self._recent(key, now, create=False)
                if len(failures) >= limit:
                    # Allowed again once enough old failures have left the window.
                    unblock_at = failures[len(failures) - limit] + self.window
                    refusals.append(Throttle(scope, max(1, math.ceil(unblock_at - now))))
        return max(refusals, key=lambda item: item.retry_after) if refusals else None

    def record_failure(self, ip: str, account: str) -> None:
        if not self.enabled:
            return
        now = self._clock()
        with self._lock:
            for _, key, _ in self._limits(ip, account):
                self._recent(key, now, create=True).append(now)
            self._bound(now)

    def record_success(self, account: str) -> None:
        with self._lock:
            self._failures.pop(f"account:{account}", None)

    def reset(self) -> None:
        with self._lock:
            self._failures.clear()

    def _recent(self, key: str, now: float, *, create: bool) -> deque[float]:
        """Failures for ``key`` still inside the window. Only failures create entries."""
        failures = self._failures.setdefault(key, deque()) if create else self._failures.get(key)
        if failures is None:
            return deque()
        while failures and failures[0] <= now - self.window:
            failures.popleft()
        return failures

    def _bound(self, now: float) -> None:
        """Keep memory bounded: drop expired keys, then the oldest ones."""
        if len(self._failures) <= self._max_keys:
            return
        for key in list(self._failures):
            if not self._recent(key, now, create=False):
                del self._failures[key]
        while len(self._failures) > self._max_keys:
            del self._failures[next(iter(self._failures))]


login_rate_limiter = LoginRateLimiter()


def get_login_rate_limiter() -> LoginRateLimiter:
    """FastAPI dependency: the process-wide login limiter."""
    return login_rate_limiter
