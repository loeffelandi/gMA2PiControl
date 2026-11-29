"""State nodes: they remember a value between evaluations (and open loops)."""

from __future__ import annotations

from ...config import limits as lim
from ..params import param
from ..types import BOOL, IN, NUMBER, OUT, PULSE, STATE, NodeType, PortRule

_CATEGORY = "Zustand"


def _toggle(ctx) -> None:
    state = ctx.state
    if "value" not in state:
        state["value"] = ctx.params["initial"]
    if ctx.get("reset"):
        state["value"] = False
    elif ctx.get("set"):
        state["value"] = True
    elif ctx.get("toggle"):
        state["value"] = not state["value"]
    ctx.set("out", state["value"])


def _cycle(ctx) -> None:
    state = ctx.state
    count = ctx.params["count"]
    if "index" not in state:
        state["index"] = min(ctx.params["start"], count - 1)
    index = state["index"]
    if ctx.get("reset"):
        index = min(ctx.params["start"], count - 1)
    else:
        step = int(bool(ctx.get("next"))) - int(bool(ctx.get("prev")))
        index += step
        if ctx.params["wrap"]:
            index %= count
        else:
            index = max(0, min(count - 1, index))
    state["index"] = index
    ctx.set("index", float(index))


def _delay(ctx) -> None:
    """Delay a level; a change that reverts before its time never shows."""

    state = ctx.state
    level = bool(ctx.get("in"))
    if "out" not in state or ctx.settle:
        state["out"] = level
        state["pending"] = None
    elif level == state["out"]:
        state["pending"] = None
    else:
        pending = state.get("pending")
        if pending is None or pending[0] != level:
            wait = ctx.params["on_ms" if level else "off_ms"] / 1000.0
            state["pending"] = (level, ctx.now + wait)
        target, due = state["pending"]
        if ctx.now >= due:
            state["out"] = target
            state["pending"] = None
    ctx.set("out", state["out"])
    if state.get("pending") is not None:
        ctx.wake(state["pending"][1])


TOGGLE = NodeType(
    "state.toggle", _CATEGORY, STATE, "Umschalter",
    "Hält einen Pegel, der bei jedem toggle-Impuls wechselt; reset hat Vorrang vor set.",
    params=(param("initial", "boolean", False, "Anfangswert", "Zustand beim Start und nach geänderten Parametern"),),
    ports=(
        PortRule("toggle", IN, PULSE),
        PortRule("set", IN, PULSE, label="Einschalten"),
        PortRule("reset", IN, PULSE, label="Ausschalten"),
        PortRule("out", OUT, BOOL, label="Zustand"),
    ),
    evaluate=_toggle,
)
CYCLE = NodeType(
    "state.cycle", _CATEGORY, STATE, "Zyklus",
    "Zählt einen Index zwischen 0 und Anzahl-1 weiter oder zurück.",
    params=(
        param("count", "integer", 3, "Anzahl", "Anzahl der Stufen", min=lim.CYCLE_COUNT_MIN, max=lim.CYCLE_COUNT_MAX),
        param("start", "integer", 0, "Start", "Index beim Start und bei reset", min=0, max=lim.CYCLE_COUNT_MAX - 1),
        param("wrap", "boolean", True, "Überlauf", "Am Ende zum anderen Ende springen"),
    ),
    ports=(
        PortRule("next", IN, PULSE),
        PortRule("prev", IN, PULSE),
        PortRule("reset", IN, PULSE),
        PortRule("index", OUT, NUMBER),
    ),
    evaluate=_cycle,
    check=lambda params, ctx: ctx.require(params["start"] < params["count"], "start", "muss kleiner als die Anzahl sein"),
)
DELAY = NodeType(
    "state.delay", _CATEGORY, STATE, "Verzögerung",
    "Verzögert einen Pegel um eine Einschalt- und Ausschaltzeit (nur Einschaltzeit = Langdruck).",
    params=(
        param("on_ms", "integer", 0, "Einschaltzeit", "Verzögerung beim Wechsel auf wahr", min=0, max=lim.DELAY_MS_MAX, unit="ms"),
        param("off_ms", "integer", 0, "Ausschaltzeit", "Verzögerung beim Wechsel auf falsch", min=0, max=lim.DELAY_MS_MAX, unit="ms"),
    ),
    ports=(PortRule("in", IN, BOOL, required=True), PortRule("out", OUT, BOOL)),
    evaluate=_delay,
    timed=True,
)

NODES = (TOGGLE, CYCLE, DELAY)
