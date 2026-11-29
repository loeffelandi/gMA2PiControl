"""Weiche: leitet ein Signal an genau einen von mehreren Ausgängen."""

from __future__ import annotations

from ...config import limits as lim
from ..params import param
from ..types import BOOL, IN, LOGIC, NUMBER, OUT, PULSE, SIGNALS, NodeType, PortRule


def _index(ctx, count: int) -> int:
    selector = ctx.get("select")
    value = int(bool(selector)) if ctx.params["selector"] == BOOL else int(selector)
    return min(max(value, 0), count - 1)


def _bool_route(ctx, count: int) -> None:
    """A level stays bound to the output chosen when it went true."""

    state = ctx.state
    level = bool(ctx.get("in"))
    if level and state.get("bound") is None:
        state["bound"] = _index(ctx, count)
    elif not level:
        state["bound"] = None
    for index in range(count):
        ctx.set(f"out{index}", level and state["bound"] == index)


def _switch(ctx) -> None:
    count = ctx.params["outputs"]
    signal = ctx.params["signal"]
    if signal == BOOL:
        _bool_route(ctx, count)
        return
    index = _index(ctx, count)
    if signal == NUMBER:
        if ctx.changed("in"):
            ctx.set(f"out{index}", ctx.get("in"))
        return
    value = ctx.get("in")
    for other in range(count):
        ctx.set(f"out{other}", value if other == index else (False if signal == PULSE else 0.0))


SWITCH = NodeType(
    "route.switch",
    "Weichen",
    LOGIC,
    "Weiche",
    "Leitet ein Signal anhand des Selektors an einen Ausgang. Pegel bleiben vom Drücken bis zum Loslassen am gewählten Ausgang.",
    params=(
        param("signal", "enum", BOOL, "Signaltyp", "Typ von Eingang und Ausgängen", enum=SIGNALS),
        param("outputs", "integer", 2, "Ausgänge", "Anzahl der Ausgänge", min=lim.SWITCH_OUTPUTS_MIN, max=lim.SWITCH_OUTPUTS_MAX),
        param("selector", "enum", BOOL, "Selektor", "bool bei zwei Ausgängen, number bei mehr", enum=(BOOL, NUMBER)),
    ),
    ports=(
        PortRule("in", IN, "$signal", required=True),
        PortRule("select", IN, "$selector", required=True),
        PortRule("out{n}", OUT, "$signal", count="$outputs", start=0),
    ),
    evaluate=_switch,
    check=lambda params, ctx: ctx.require(
        params["selector"] != BOOL or params["outputs"] == 2, "selector", "bool-Selektor nur bei zwei Ausgängen"
    ),
)

NODES = (SWITCH,)
