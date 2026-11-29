"""Priority send queue, token bucket and backpressure guard."""

from __future__ import annotations

import asyncio
import time
from collections import OrderedDict, deque
from dataclasses import dataclass, field
from typing import Awaitable, Callable

from ..actions import Action, EncoderAction, EncoderAttribute, EncoderSlot, PlaybackFader, PlaybacksRequest, encoder_key, is_encoder, merge_encoder


class SendQueue:
    """One queue, four priorities; encoders, faders and requests coalesce."""

    def __init__(self) -> None:
        self._control: deque[Action] = deque()
        self._encoder: OrderedDict[tuple[str, str | int], EncoderAction] = OrderedDict()
        self._playback: OrderedDict[tuple[int | str, int], PlaybackFader] = OrderedDict()
        self._requests: OrderedDict[tuple[int | str, int, int, int], PlaybacksRequest] = OrderedDict()
        self._ready = asyncio.Event()
        self.closed = False

    def put(self, action: Action) -> None:
        if self.closed:
            return
        if is_encoder(action):
            assert isinstance(action, (EncoderSlot, EncoderAttribute))
            key = encoder_key(action)
            existing = self._encoder.get(key)
            if existing is None:
                self._encoder[key] = action
            else:
                merged = merge_encoder(existing, action)
                if merged is None:
                    self._encoder.pop(key, None)
                else:
                    self._encoder[key] = merged
        elif isinstance(action, PlaybackFader):
            # Absolute values: only the latest value per executor matters.
            self._playback[(action.page, action.executor)] = action
        elif isinstance(action, PlaybacksRequest):
            # Background polling sits below live controls and coalesces per block.
            self._requests[(action.page, action.start, action.count, action.items_type)] = action
        else:
            self._control.append(action)
        self._ready.set()

    async def get(self) -> Action:
        while True:
            if self._control:
                return self._control.popleft()
            if self._encoder:
                _, action = self._encoder.popitem(last=False)
                return action
            if self._playback:
                _, action = self._playback.popitem(last=False)
                return action
            if self._requests:
                _, action = self._requests.popitem(last=False)
                return action
            self._ready.clear()
            await self._ready.wait()

    def clear(self) -> None:
        self._control.clear()
        self._encoder.clear()
        self._playback.clear()
        self._requests.clear()

    @property
    def control_depth(self) -> int:
        return len(self._control)

    @property
    def total_depth(self) -> int:
        return (
            len(self._control)
            + len(self._encoder)
            + len(self._playback)
            + len(self._requests)
        )

    def __len__(self) -> int:
        return self.total_depth


class TokenBucket:
    """Global token bucket with an injectable clock for deterministic tests."""

    def __init__(
        self,
        rate: int,
        burst: int,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self.rate = float(rate)
        self.burst = float(burst)
        self._clock = clock
        self._sleep = sleep
        self._tokens = float(burst)
        self._updated = clock()
        self.multiplier = 1.0

    @property
    def effective_rate(self) -> float:
        return max(0.1, self.rate * self.multiplier)

    async def acquire(self) -> None:
        while True:
            now = self._clock()
            elapsed = max(0.0, now - self._updated)
            self._tokens = min(self.burst, self._tokens + elapsed * self.effective_rate)
            self._updated = now
            if self._tokens >= 1.0:
                self._tokens -= 1.0
                return
            wait = (1.0 - self._tokens) / self.effective_rate
            await self._sleep(max(wait, 0.001))


@dataclass
class BackpressureGuard:
    """Halves the rate while the control queue or socket buffer is saturated."""

    depth_threshold: int = 100
    buffer_threshold: int = 64 * 1024
    hold_seconds: float = 2.0
    recover_seconds: float = 5.0
    active: bool = False
    _high_since: float | None = field(default=None, init=False)
    _low_since: float | None = field(default=None, init=False)

    def observe(self, now: float, control_depth: int, buffer_bytes: int) -> str | None:
        high = control_depth > self.depth_threshold or buffer_bytes > self.buffer_threshold
        if high:
            self._low_since = None
            if self._high_since is None:
                self._high_since = now
            if not self.active and now - self._high_since >= self.hold_seconds:
                self.active = True
                return "engaged"
            return None
        self._high_since = None
        if self.active:
            if self._low_since is None:
                self._low_since = now
            if now - self._low_since >= self.recover_seconds:
                self.active = False
                self._low_since = None
                return "released"
        return None
