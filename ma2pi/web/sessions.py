"""Server-side PIN sessions with a fixed TTL and exponential lockout."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import math
import secrets
import time
from typing import Callable

SESSION_TTL = 12 * 3600.0
MAX_FREE_FAILURES = 5
INITIAL_LOCKOUT = 15.0
MAX_LOCKOUT = 300.0


class PinSessions:
    """Server-side PIN sessions with fixed 12 h TTL and exponential lockout."""

    def __init__(self, *, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._lock = asyncio.Lock()
        self._tokens: dict[str, float] = {}
        self._failures = 0
        self._locked_until = 0.0
        self._last_lockout = 0.0

    def _prune(self, now: float) -> None:
        expired = [tok for tok, exp in self._tokens.items() if exp <= now]
        for tok in expired:
            self._tokens.pop(tok, None)

    def issue(self) -> str:
        now = self._clock()
        self._prune(now)
        token = secrets.token_urlsafe(32)
        self._tokens[token] = now + SESSION_TTL
        return token

    def valid(self, token: str | None) -> bool:
        if not token:
            return False
        now = self._clock()
        self._prune(now)
        return token in self._tokens

    def revoke(self, token: str | None) -> None:
        if token:
            self._tokens.pop(token, None)

    def clear(self) -> None:
        self._tokens.clear()
        self._failures = 0
        self._locked_until = 0.0
        self._last_lockout = 0.0

    async def authenticate(
        self, supplied: str, expected: str
    ) -> tuple[str | None, int | None]:
        """Verify ``supplied`` against ``expected`` under a single lock.

        Returns ``(token, None)`` on success, ``(None, None)`` on ordinary
        mismatch, or ``(None, retry_after_seconds)`` when locked out.
        Attempts during an active lockout do not advance the failure counter.
        """

        async with self._lock:
            now = self._clock()
            self._prune(now)
            if now < self._locked_until:
                return None, max(1, math.ceil(self._locked_until - now))

            supplied_digest = hashlib.sha256(supplied.encode("utf-8")).digest()
            expected_digest = hashlib.sha256(expected.encode("utf-8")).digest()
            if hmac.compare_digest(supplied_digest, expected_digest):
                self._failures = 0
                self._locked_until = 0.0
                self._last_lockout = 0.0
                token = secrets.token_urlsafe(32)
                self._tokens[token] = now + SESSION_TTL
                return token, None

            self._failures += 1
            if self._failures >= MAX_FREE_FAILURES:
                duration = (
                    INITIAL_LOCKOUT
                    if self._last_lockout == 0.0
                    else min(MAX_LOCKOUT, self._last_lockout * 2.0)
                )
                self._last_lockout = duration
                self._locked_until = now + duration
                return None, max(1, math.ceil(duration))
            return None, None
