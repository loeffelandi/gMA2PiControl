"""Display nodes: LED, status signal, log and note. They never replay and never brake."""

from __future__ import annotations

import logging
import re

from ...config import limits as lim
from ..effects import Effect
from ..params import param
from ..types import BOOL, DELTA, DISPLAY, IN, NUMBER, PULSE, SIGNALS, NodeType, PortRule

LOGGER = logging.getLogger("ma2pi.graph")
_CATEGORY = "Anzeige"
SIGNAL_NAME = re.compile(r"^[a-z0-9_]{1,48}$")


def _led(ctx) -> None:
    p = ctx.params
    on = bool(ctx.get("on"))
    color = p["color_on"] if on else p["color_off"]
    level = p["level_on"] if on else p["level_off"]
    if on and ctx.connected("color"):
        color = int(ctx.get("color"))
    if on and ctx.connected("brightness"):
        level = int(ctx.get("brightness"))
    state = (max(0, min(127, color)), max(0, min(127, level)))
    if ctx.state.get("shown") != state:
        ctx.state["shown"] = state
        ctx.emit(Effect("led", (ctx.owner, p["device"], p["note"], state[0], state[1])))


def _status(ctx) -> None:
    ctx.emit(Effect("status_signal", (ctx.params["name"], ctx.get("in"))))


def _log(ctx) -> None:
    value = ctx.get("in")
    signal = ctx.port_type("in")
    if signal == PULSE and not value:
        return
    if signal == DELTA and not value:
        return
    if ctx.state.get("last", object()) != value or signal in (PULSE, DELTA):
        ctx.state["last"] = value
        LOGGER.info("Graph %s Knoten %s (%s): %s", ctx.graph_id, ctx.node_id, ctx.params["label"] or "Log", value)


def _check_status_name(params, ctx) -> None:
    ctx.require(bool(SIGNAL_NAME.match(params["name"])), "name", "erlaubt sind a-z, 0-9 und _ (höchstens 48 Zeichen)")


LED = NodeType(
    "led.set", _CATEGORY, DISPLAY, "LED", "Steuert eine LED eines Geräts über dessen LED-Protokoll; on wählt den Zustand.",
    params=(
        param("device", "text", None, "Gerät", "Gerät mit LED-Protokoll"),
        param("note", "integer", None, "Note", "MIDI-Note der LED", min=lim.LED_NOTE_MIN, max=lim.LED_NOTE_MAX),
        param("color_on", "integer", 127, "Farbe an", "Farbindex im Zustand an", min=lim.LED_COLOR_MIN, max=lim.LED_COLOR_MAX),
        param("color_off", "integer", 0, "Farbe aus", "Farbindex im Zustand aus", min=lim.LED_COLOR_MIN, max=lim.LED_COLOR_MAX),
        param("level_on", "integer", 127, "Helligkeit an", "Helligkeit im Zustand an", min=lim.LED_LEVEL_MIN, max=lim.LED_LEVEL_MAX),
        param("level_off", "integer", 0, "Helligkeit aus", "Helligkeit im Zustand aus", min=lim.LED_LEVEL_MIN, max=lim.LED_LEVEL_MAX),
    ),
    ports=(
        PortRule("on", IN, BOOL, required=True),
        PortRule("color", IN, NUMBER),
        PortRule("brightness", IN, NUMBER),
    ),
    evaluate=_led,
)
STATUS = NodeType(
    "status.signal", _CATEGORY, DISPLAY, "Status-Signal", "Veröffentlicht einen benannten Wert im Status.",
    params=(
        param("name", "text", None, "Name", "Eindeutiger Name des Signals"),
        param("signal", "enum", BOOL, "Signaltyp", "Typ des Eingangs", enum=(BOOL, NUMBER)),
    ),
    ports=(PortRule("in", IN, "$signal", required=True),),
    evaluate=_status,
    check=_check_status_name,
)
LOG = NodeType(
    "debug.log", _CATEGORY, DISPLAY, "Log", "Schreibt jede Wertänderung des Eingangs in das Terminal-Log.",
    params=(
        param("signal", "enum", BOOL, "Signaltyp", "Typ des Eingangs", enum=SIGNALS),
        param("label", "text", "", "Name", "Bezeichnung im Log"),
    ),
    ports=(PortRule("in", IN, "$signal", required=True),),
    evaluate=_log,
)
NOTE = NodeType(
    "meta.note", "Notiz", DISPLAY, "Notiz", "Text für Leser; ohne Ports und ohne Wirkung.",
    params=(param("text", "text", "", "Text", "Notiz"),),
)

NODES = (LED, STATUS, LOG, NOTE)
