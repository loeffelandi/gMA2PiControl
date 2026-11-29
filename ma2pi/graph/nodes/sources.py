"""Source nodes: controls, hardkey triggers, executor state, constants, clock."""

from __future__ import annotations

from ...config import limits as lim
from ..params import param
from ..types import BOOL, DELTA, IN, NUMBER, OUT, PULSE, SOURCE, NodeType, PortRule

_CONTROL_OUTPUTS = (
    PortRule("held", OUT, BOOL),
    PortRule("pressed", OUT, PULSE),
    PortRule("released", OUT, PULSE),
)


def _constant(ctx) -> None:
    if ctx.params["kind"] == BOOL:
        ctx.set("out", ctx.params["flag"])
    else:
        ctx.set("out", ctx.params["number"])


def _clock(ctx) -> None:
    """``tick`` every interval and a ``phase`` that flips with it."""

    state = ctx.state
    interval = ctx.params["interval_ms"] / 1000.0
    running = bool(ctx.get("enable")) if ctx.connected("enable") else True
    if not running:
        state["due"] = None
        ctx.set("phase", False)
        state["phase"] = False
        return
    due = state.get("due")
    if due is None:
        state["due"] = ctx.now + interval
        state["phase"] = False
        ctx.set("phase", False)
    elif ctx.now >= due:
        state["phase"] = not state.get("phase", False)
        ctx.set("phase", state["phase"])
        ctx.set("tick", True)
        while due <= ctx.now:
            due += interval
        state["due"] = due
    if state["due"] is not None:
        ctx.wake(state["due"])


CONTROL = NodeType(
    "input.control",
    "Eingänge",
    SOURCE,
    "Control",
    "Ereignisse eines Controls: Taste (held, pressed, released), relativer Encoder (delta) oder absolutes Control (value).",
    params=(
        param("control", "control-ref", None, "Control", "Logischer Name des Controls", ref_kind="control"),
        param("device", "device-ref", "", "Gerät", "Nur Ereignisse dieses Geräts; leer = jedes Gerät"),
        param("bank", "integer", 0, "Bank", "Nur Ereignisse dieser Bank; 0 = jede Bank", min=0, max=64),
        param("consume", "boolean", False, "Übernehmen", "Das Control gehört dem Graphen; Playback-Router und Mapping sehen es nicht mehr"),
    ),
    ports=(
        *_CONTROL_OUTPUTS,
        PortRule("delta", OUT, DELTA),
        PortRule("value", OUT, NUMBER),
    ),
)

HARDKEY = NodeType(
    "input.hardkey",
    "Eingänge",
    SOURCE,
    "Hardkey-Auslöser",
    "Folgt jedem Control, dessen Mapping den gewählten Hardkey sendet (wie die Automatik für MA und NIPPLE).",
    params=(param("hardkey", "text", "MA", "Hardkey", "Name oder Alias des Hardkeys, zum Beispiel MA oder NIPPLE"),),
    ports=_CONTROL_OUTPUTS,
)

EXECUTOR = NodeType(
    "input.executor",
    "Eingänge",
    SOURCE,
    "Executor-Zustand",
    "Zustand eines Executors der onPC: läuft, Faderstellung, Farbe und ob der Wert gültig ist.",
    params=(
        param("page", "page-ref", "current", "Page", 'Zahl oder "current" für die aktuelle Master-Page'),
        param("executor", "integer", None, "Executor", "Executor-Nummer", min=lim.EXECUTOR_MIN, max=lim.EXECUTOR_MAX),
    ),
    ports=(
        PortRule("running", OUT, BOOL),
        PortRule("fader", OUT, NUMBER),
        PortRule("color", OUT, NUMBER),
        PortRule("valid", OUT, BOOL),
    ),
)

BANK = NodeType(
    "input.bank",
    "Eingänge",
    SOURCE,
    "Bank",
    "Aktive Software-Bank eines Geräts: die Bank als Zahl und ein Impuls bei jedem Wechsel. "
    "Nutzt das Gerät keine Software-Bänke, bleibt die Bank 0.",
    params=(param("device", "text", None, "Gerät", "Gerät mit Software-Bänken"),),
    ports=(
        PortRule("bank", OUT, NUMBER, label="Aktive Bank"),
        PortRule("changed", OUT, PULSE, label="Bank gewechselt"),
    ),
)

CONSTANT = NodeType(
    "input.constant",
    "Eingänge",
    SOURCE,
    "Konstante",
    "Ein fester Wahrheitswert oder eine feste Zahl.",
    params=(
        param("kind", "enum", BOOL, "Typ", "Signaltyp des Ausgangs", enum=(BOOL, NUMBER)),
        param("flag", "boolean", True, "Wahrheitswert", "Wert bei Typ bool", visible_when=("kind", BOOL)),
        param("number", "number", 0.0, "Zahl", "Wert bei Typ number", min=-1e9, max=1e9, visible_when=("kind", NUMBER)),
    ),
    ports=(PortRule("out", OUT, "$kind", label="Wert"),),
    evaluate=_constant,
)

TIMER = NodeType(
    "input.timer",
    "Eingänge",
    SOURCE,
    "Takt",
    "Liefert im Intervall einen Impuls (tick) und einen wechselnden Pegel (phase); mit enable nur solange dieser wahr ist.",
    params=(
        param(
            "interval_ms", "integer", 500, "Intervall", "Zeit zwischen zwei Takten",
            min=lim.CLOCK_INTERVAL_MS_MIN, max=lim.CLOCK_INTERVAL_MS_MAX, unit="ms",
        ),
    ),
    ports=(
        PortRule("enable", IN, BOOL, help="Optional: der Takt läuft nur, solange dieses Signal an ist; ohne Anschluss läuft er immer."),
        PortRule("tick", OUT, PULSE),
        PortRule("phase", OUT, BOOL, help="Wechselt mit jedem Takt zwischen an und aus."),
    ),
    evaluate=_clock,
    timed=True,
)

NODES = (CONTROL, HARDKEY, EXECUTOR, BANK, CONSTANT, TIMER)
