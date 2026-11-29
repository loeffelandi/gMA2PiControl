"""Logic, selection and conversion nodes (pure functions of their inputs)."""

from __future__ import annotations

from ...config import limits as lim
from ..params import param
from ..types import BOOL, DELTA, IN, LOGIC, NUMBER, OUT, PULSE, NodeType, PortRule

_CATEGORY = "Logik"


def _not(ctx) -> None:
    ctx.set("out", not ctx.get("in"))


def _and(ctx) -> None:
    count = ctx.params["inputs"]
    ctx.set("out", all(ctx.get(f"in{n}") for n in range(1, count + 1)))


def _or(ctx) -> None:
    count = ctx.params["inputs"]
    ctx.set("out", any(ctx.get(f"in{n}") for n in range(1, count + 1)))


_OPS = {
    "eq": lambda value, limit: value == limit,
    "ne": lambda value, limit: value != limit,
    "lt": lambda value, limit: value < limit,
    "gt": lambda value, limit: value > limit,
}


def _compare(ctx) -> None:
    ctx.set("out", _OPS[ctx.params["op"]](ctx.get("in"), ctx.params["threshold"]))


def _edge(ctx) -> None:
    level = bool(ctx.get("in"))
    previous = ctx.state.get("last", level if ctx.settle else False)
    ctx.state["last"] = level
    ctx.set("rising", level and not previous)
    ctx.set("falling", previous and not level)


def _select(ctx) -> None:
    selector = ctx.get("select")
    index = int(bool(selector)) if ctx.params["selector"] == BOOL else int(selector)
    count = ctx.params["inputs"]
    ctx.set("out", ctx.get(f"in{min(max(index, 0), count - 1) + 1}"))


def _table(ctx) -> None:
    values = ctx.params["values"]
    index = int(ctx.get("index"))
    if 0 <= index < len(values):
        ctx.state["last"] = float(values[index])
    ctx.set("out", ctx.state.get("last", float(values[0])))


def _scale(ctx) -> None:
    factor = ctx.get("factor") if ctx.connected("factor") else ctx.params["factor"]
    ctx.set("out", ctx.get("in") * factor)


def _count(path: str, default: int, low: int, high: int, label: str):
    return param(path, "integer", default, label, f"Anzahl, {low} bis {high}", min=low, max=high)


NOT = NodeType(
    "logic.not", _CATEGORY, LOGIC, "Nicht", "Kehrt einen Pegel um.",
    ports=(PortRule("in", IN, BOOL, required=True), PortRule("out", OUT, BOOL)),
    evaluate=_not,
)
AND = NodeType(
    "logic.and", _CATEGORY, LOGIC, "Und", "Wahr, wenn alle Eingänge wahr sind.",
    params=(_count("inputs", 2, lim.LOGIC_INPUTS_MIN, lim.LOGIC_INPUTS_MAX, "Eingänge"),),
    ports=(PortRule("in{n}", IN, BOOL, required=True, count="$inputs", start=1), PortRule("out", OUT, BOOL)),
    evaluate=_and,
)
OR = NodeType(
    "logic.or", _CATEGORY, LOGIC, "Oder", "Wahr (bool) oder ein Impuls (pulse), wenn mindestens ein Eingang wahr ist.",
    params=(
        _count("inputs", 2, lim.LOGIC_INPUTS_MIN, lim.LOGIC_INPUTS_MAX, "Eingänge"),
        param("signal", "enum", BOOL, "Signaltyp", "Pegel (bool) oder Impuls (pulse)", enum=(BOOL, PULSE)),
    ),
    ports=(
        PortRule("in{n}", IN, "$signal", required=True, count="$inputs", start=1),
        PortRule("out", OUT, "$signal"),
    ),
    evaluate=_or,
)
COMPARE = NodeType(
    "logic.compare", _CATEGORY, LOGIC, "Vergleich", "Vergleicht eine Zahl mit einem Schwellwert.",
    params=(
        param("op", "enum", "eq", "Vergleich", "gleich, ungleich, kleiner, größer", enum=tuple(_OPS)),
        param("threshold", "number", 0.0, "Schwellwert", "Vergleichswert", min=-1e9, max=1e9),
    ),
    ports=(PortRule("in", IN, NUMBER, required=True), PortRule("out", OUT, BOOL)),
    evaluate=_compare,
)
EDGE = NodeType(
    "logic.edge", _CATEGORY, LOGIC, "Flanke", "Bildet aus einem Pegel Impulse beim Wechsel auf wahr und auf falsch.",
    ports=(PortRule("in", IN, BOOL, required=True), PortRule("rising", OUT, PULSE, label="wird an"), PortRule("falling", OUT, PULSE, label="wird aus")),
    evaluate=_edge,
)
SELECT = NodeType(
    "route.select", "Weichen", LOGIC, "Auswahl", "Reicht anhand des Selektors einen von mehreren Eingängen durch.",
    params=(
        param("signal", "enum", NUMBER, "Signaltyp", "Typ der Eingänge", enum=(BOOL, NUMBER)),
        param("selector", "enum", BOOL, "Selektor", "bool bei zwei Eingängen, number bei mehr", enum=(BOOL, NUMBER)),
        _count("inputs", 2, 2, lim.LOGIC_INPUTS_MAX, "Eingänge"),
    ),
    ports=(
        PortRule("in{n}", IN, "$signal", count="$inputs", start=1),
        PortRule("select", IN, "$selector", required=True),
        PortRule("out", OUT, "$signal"),
    ),
    evaluate=_select,
    check=lambda params, ctx: ctx.require(
        params["selector"] != BOOL or params["inputs"] == 2, "selector", "bool-Selektor nur bei zwei Eingängen"
    ),
)
TABLE = NodeType(
    "route.table", "Weichen", LOGIC, "Wertetabelle", "Übersetzt einen Index in einen Zahlenwert; außerhalb der Tabelle bleibt der letzte Wert.",
    params=(param("values", "number-list", [0.0, 1.0], "Werte", "Wert je Index, beginnend bei 0", min=-1e9, max=1e9),),
    ports=(PortRule("index", IN, NUMBER, required=True), PortRule("out", OUT, NUMBER)),
    evaluate=_table,
    check=lambda params, ctx: ctx.require(
        len(params["values"]) <= lim.TABLE_VALUES_MAX, "values", f"höchstens {lim.TABLE_VALUES_MAX} Werte"
    ),
)
SCALE = NodeType(
    "route.scale", "Weichen", LOGIC, "Skalieren", "Multipliziert Encoder-Schritte mit einem Faktor (Parameter oder Eingang).",
    params=(param("factor", "number", 1.0, "Faktor", "Faktor, endlich und ungleich null", min=-1e6, max=1e6),),
    ports=(
        PortRule("in", IN, DELTA, required=True, label="Drehschritte"),
        PortRule("factor", IN, NUMBER, help="Optional: ein Zahlensignal ersetzt den festen Faktor."),
        PortRule("out", OUT, DELTA, label="Drehschritte"),
    ),
    evaluate=_scale,
    check=lambda params, ctx: ctx.require(params["factor"] != 0, "factor", "darf nicht 0 sein"),
)

NODES = (NOT, AND, OR, COMPARE, EDGE, SELECT, TABLE, SCALE)
