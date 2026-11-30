"""Rate-based acceleration for absolute MIDI values.

An absolute encoder reports a position, not a velocity.  To make a fast turn
travel further than its raw delta, the router keeps a virtual value per
``(device, bank, control)`` key and amplifies each raw change by a multiplier
derived from how often the control changed inside a short time window.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

from .config import ValueAccelerationSettings


def multiplier(settings: ValueAccelerationSettings, rate: int) -> float:
    """Map an event rate to a multiplier, capped by the configured maximum."""

    if settings.curve == "none" or rate <= settings.slow_rate:
        return 1.0
    span = max(1, settings.fast_rate - settings.slow_rate)
    progress = min(1.0, (rate - settings.slow_rate) / span)
    if settings.curve == "linear":
        value = 1.0 + (settings.max_multiplier - 1.0) * progress
    else:
        value = settings.max_multiplier**progress
    return max(1.0, min(settings.max_multiplier, value))


@dataclass
class _State:
    last_raw: float
    value: float
    times: deque[float] = field(default_factory=deque)
    anchored: bool = True
    #: Homing pulls toward the knob. A value taken from the console does not
    #: share the knob's coordinate frame, so a nudge stays one detent. The
    #: physical stops still finish the value; see ``apply``.
    home: bool = True
    #: Travel still allowed before the next refill. ``None`` means no event has
    #: spent from it yet, so the first step may use one full window.
    last_move: float | None = None
    budget: float = 0.0


class ValueAccelerator:
    """Turn raw absolute values into a rate-accelerated virtual value."""

    def __init__(self, settings: ValueAccelerationSettings) -> None:
        self._settings = settings
        self._states: dict[object, _State] = {}

    @property
    def settings(self) -> ValueAccelerationSettings:
        return self._settings

    def reset(self) -> None:
        self._states.clear()

    def reanchor(self, key: object, raw: float) -> None:
        """Move the raw baseline without changing the stored value.

        A key that has no value yet is left alone, so its first event still
        adopts the raw position.
        """

        state = self._states.get(key)
        if state is None:
            return
        state.last_raw = max(0.0, min(1.0, raw))
        state.anchored = True

    def seed(self, key: object, raw: float | None, value: float) -> None:
        """Store ``value`` and, when ``raw`` is known, use it as the baseline.

        The rate window starts empty. Homing stays off: the stored value came
        from the console, not from the knob. Reaching raw 0 or 1 still finishes
        the value.
        """

        value = max(0.0, min(1.0, value))
        if raw is None:
            self._states[key] = _State(0.0, value, deque(), anchored=False, home=False)
            return
        self._states[key] = _State(
            max(0.0, min(1.0, raw)), value, deque(), anchored=True, home=False
        )

    def has_baseline(self, key: object) -> bool:
        """True once ``seed`` or ``apply`` has stored a value for ``key``."""

        return key in self._states

    def needs_anchor(self, key: object) -> bool:
        state = self._states.get(key)
        return state is not None and not state.anchored

    def anchor(self, key: object, raw: float) -> None:
        """Set the raw baseline of an existing value without changing it."""

        state = self._states.get(key)
        if state is None:
            return
        state.last_raw = max(0.0, min(1.0, raw))
        state.anchored = True

    def apply(
        self, key: object, raw: float, now: float, *, accelerate: bool = True
    ) -> float:
        raw = max(0.0, min(1.0, raw))
        state = self._states.get(key)
        if state is None:
            self._states[key] = _State(raw, raw, deque([now]), last_move=now)
            return raw

        prev_raw = state.last_raw
        delta = raw - prev_raw
        state.last_raw = raw
        if delta == 0:
            return state.value

        if not accelerate:
            state.last_move = now
            state.value = max(0.0, min(1.0, state.value + delta))
            return state.value

        state.times.append(now)
        cutoff = now - self._settings.window
        while state.times and state.times[0] < cutoff:
            state.times.popleft()

        rate = len(state.times)
        step = delta * multiplier(self._settings, rate)
        # Smooth proportional catch-up toward the physical stop so a slow
        # return reaches 0.0 / 1.0 cleanly without a sudden final-click snap.
        if state.home and delta < 0 and prev_raw > 0.0 and state.value > prev_raw:
            homing_step = -state.value * (-delta / prev_raw)
            step = min(step, homing_step)
        elif (
            state.home
            and delta > 0
            and prev_raw < 1.0
            and (1.0 - state.value) > (1.0 - prev_raw)
        ):
            homing_step = (1.0 - state.value) * (delta / (1.0 - prev_raw))
            step = max(step, homing_step)

        step = self._limit(state, step, delta, now)
        value = state.value + step
        # The knob has hard stops at 0 and 127. Arriving there finishes the
        # fader even when the value was taken from the console (``home`` off)
        # and the speed cap held the approach short.
        if raw <= 0.0 and delta < 0:
            value = 0.0
        elif raw >= 1.0 and delta > 0:
            value = 1.0
        state.value = max(0.0, min(1.0, value))
        return state.value

    def _limit(self, state: _State, step: float, raw_delta: float, now: float) -> float:
        """Keep amplified travel at ``max_speed``, never below the raw delta.

        The budget refills with time and never holds more than one window, so a
        pause cannot be spent as one jump. Anything the cap removes is dropped.
        """

        settings = self._settings
        capacity = settings.max_speed * settings.window
        if state.last_move is None:
            state.budget = capacity
        else:
            elapsed = max(0.0, now - state.last_move)
            state.budget = min(capacity, state.budget + elapsed * settings.max_speed)
        state.last_move = now
        allowed = max(abs(raw_delta), state.budget)
        taken = min(abs(step), allowed)
        state.budget = max(0.0, state.budget - min(taken, state.budget))
        if step < 0:
            return -taken
        return taken
