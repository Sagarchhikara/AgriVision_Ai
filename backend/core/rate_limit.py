"""
backend/core/rate_limit.py

Small in-process rate limits for a public demo deployment.

Two kinds of limit live here:

  - Per-client limits on the public routes (/predict, /report, /feedback),
    keyed by the caller's IP address, so one visitor or script cannot keep the
    single free CPU busy or fill the feedback file.
  - A global cap on calls to the LLM provider (see ReportService), which does
    not depend on knowing who the caller is. That is the limit that actually
    protects the Gemini quota: a client can lie about its IP in a forwarded
    header, but it cannot get past a process-wide count.

Both use a sliding window kept in memory. That is enough for one process with
one worker (Render's free instance); several workers or instances would each
keep their own counts, and a shared store such as Redis would be the next step.
"""

from __future__ import annotations

import math
import threading
import time
from collections import OrderedDict, deque
from typing import Callable

from fastapi import Request

from backend.utils.exceptions import RateLimitedError


class SlidingWindowLimiter:
    """
    Allows at most `limit` events per `window_seconds` for each key.

    Memory stays bounded: at most `max_keys` keys are tracked, and the least
    recently seen key is dropped first, so a flood of distinct (possibly
    spoofed) keys cannot grow the table without limit.
    """

    def __init__(
        self,
        limit: int,
        window_seconds: float,
        max_keys: int = 10_000,
        clock: Callable[[], float] = time.monotonic,
    ):
        self.limit = limit
        self.window_seconds = window_seconds
        self.max_keys = max_keys
        self._clock = clock
        self._events: OrderedDict[str, deque[float]] = OrderedDict()
        self._lock = threading.Lock()

    def hit(self, key: str) -> float | None:
        """
        Record one event for `key` if it is within the limit.

        Returns None when the event is allowed, or the number of seconds until
        the next event would be allowed when it is not. A refused event is not
        recorded, so a client that keeps retrying is not locked out for longer.
        """
        if self.limit <= 0:
            return None

        now = self._clock()
        cutoff = now - self.window_seconds
        with self._lock:
            events = self._events.get(key)
            if events is None:
                events = deque()
                self._events[key] = events
            else:
                self._events.move_to_end(key)

            while events and events[0] <= cutoff:
                events.popleft()

            if len(events) >= self.limit:
                return max(events[0] + self.window_seconds - now, 0.0)

            events.append(now)
            while len(self._events) > self.max_keys:
                self._events.popitem(last=False)
            return None

    def reset(self) -> None:
        with self._lock:
            self._events.clear()


def client_ip(request: Request, trusted_headers: list[str]) -> str:
    """
    The caller's IP address, for keying per-client limits.

    Behind a proxy (Render, Cloudflare) every request reaches the app from an
    internal address, so the real client has to come from a header the proxy
    sets. `trusted_headers` lists the ones to try, in order. For
    X-Forwarded-For the left-most address is the original client.
    """
    for name in trusted_headers:
        value = request.headers.get(name)
        if value:
            first = value.split(",")[0].strip()
            if first:
                return first
    return request.client.host if request.client else "unknown"


class RateLimiters:
    """The per-route limiters for one app, built from settings."""

    def __init__(self, settings):
        window = 60.0
        self.enabled = settings.rate_limit_enabled
        self.trusted_headers = [h.lower() for h in settings.rate_limit_ip_headers]
        self.by_route = {
            "predict": SlidingWindowLimiter(settings.rate_limit_predict_per_minute, window),
            "report": SlidingWindowLimiter(settings.rate_limit_report_per_minute, window),
            "feedback": SlidingWindowLimiter(settings.rate_limit_feedback_per_minute, window),
        }

    def reset(self) -> None:
        for limiter in self.by_route.values():
            limiter.reset()


def rate_limit(route: str) -> Callable[[Request], None]:
    """A FastAPI dependency that enforces the per-client limit for `route`."""

    def _check(request: Request) -> None:
        limiters: RateLimiters | None = getattr(request.app.state, "rate_limiters", None)
        if limiters is None or not limiters.enabled:
            return
        retry_after = limiters.by_route[route].hit(client_ip(request, limiters.trusted_headers))
        if retry_after is not None:
            raise RateLimitedError(
                "Too many requests. Please wait a minute and try again.",
                retry_after_seconds=max(1, math.ceil(retry_after)),
            )

    return _check
