"""Effect nodes: they act on the console through the secured paths."""

from __future__ import annotations

from dataclasses import replace

from ... import hardkeys
from ...config import limits as lim
from ..effects import Effect
from ..params import param
from ..types import BOOL, DELTA, EFFECT, IN, NUMBER, PULSE, NodeType, PortRule

_CATEGORY = "Ausgänge"
_PAGE = ("page", "page-ref", "current", "Page", 'Zahl oder "current" für die aktuelle Master-Page')


def level_edge(ctx, port: str = "in") -> tuple[bool, bool]:
    """``(previous, current)`` of a level; right after start both are the current value."""

    current = bool(ctx.get(port))
    previous = ctx.state.get("last", current if ctx.settle else False)
    ctx.state["last"] = current
    if ctx.settle:
        return current, current
    return previous, current


def _hardkey(ctx) -> None:
    previous, current = level_edge(ctx)
    keyname = hardkeys.resolve(ctx.params["hardkey"])
    if current and not previous:
        if ctx.allow():
            ctx.state["holding"] = True
            ctx.emit(Effect("key_press", (ctx.owner, keyname)))
    elif previous and not current and ctx.state.pop("holding", False):
        ctx.emit(Effect("key_release", (ctx.owner, keyname), release=True))


def _command(ctx) -> None:
    if ctx.get("in") and not ctx.settle and ctx.allow():
        ctx.emit(Effect("command", (ctx.params["text"],)))


def _screen_shortcut(ctx) -> None:
    if ctx.get("in") and not ctx.settle and ctx.allow():
        ctx.emit(Effect("screen_shortcut", (ctx.params["screen"],)))


def _target(ctx) -> None:
    delta = ctx.get("in")
    if not delta or ctx.settle:
        return
    screen = bool(ctx.get("screen"))
    resolution = ctx.get("resolution") if ctx.connected("resolution") else 1.0
    slot = ctx.params["slot"] or None
    attribute = ctx.params["attribute"] or None
    ctx.emit(Effect("encoder_turn", (ctx.owner, slot, attribute, delta, screen, resolution)))


def _click(ctx) -> None:
    previous, current = level_edge(ctx)
    slot = ctx.params["slot"]
    if current and not previous:
        if ctx.allow():
            screen = bool(ctx.get("screen"))
            ctx.state["bound"] = screen
            ctx.emit(Effect("encoder_press", (ctx.owner, slot, screen, True)))
    elif previous and not current and "bound" in ctx.state:
        screen = ctx.state.pop("bound")
        ctx.emit(Effect("encoder_press", (ctx.owner, slot, screen, False), release=True))


def _cycle_resolution(ctx) -> None:
    if not ctx.get("in") or ctx.settle:
        return
    if ctx.get("screen") or not ctx.allow():
        return
    ctx.emit(Effect("encoder_resolution", (ctx.params["slot"], False)))


def _playback_button(ctx) -> None:
    previous, current = level_edge(ctx)
    p = ctx.params
    address = (p["page"], p["executor"], p["button"], p["transport"])
    if current and not previous:
        if ctx.allow():
            ctx.state["holding"] = True
            ctx.emit(Effect("playback_button", (ctx.owner, *address, True)))
    elif previous and not current and ctx.state.pop("holding", False):
        ctx.emit(Effect("playback_button", (ctx.owner, *address, False), release=True))


def _playback_fader(ctx) -> None:
    value = max(0.0, min(1.0, float(ctx.get("in"))))
    if ctx.settle:
        ctx.state["last"] = value
        return
    if ctx.state.get("last") != value:
        ctx.state["last"] = value
        ctx.emit(Effect("playback_fader", (ctx.owner, ctx.params["page"], ctx.params["executor"], value)))


def _default(ctx) -> None:
    """Run the consumed event through playback router and mapping as if untouched."""

    event = ctx.event
    signal = ctx.params["signal"]
    if signal == BOOL:
        previous, current = level_edge(ctx)
        if current and not previous and event is not None:
            ctx.state["event"] = event
            ctx.emit(Effect("default_event", (replace(event, value=1),)))
        elif previous and not current and "event" in ctx.state:
            held = ctx.state.pop("event")
            ctx.emit(Effect("default_event", (replace(held, value=0),), release=True))
        return
    if event is None or ctx.settle:
        return
    if signal == DELTA:
        steps = ctx.get("in")
        if steps:
            ctx.emit(Effect("default_event", (replace(event, value=int(round(steps))),)))
    elif ctx.changed("in"):
        ctx.emit(Effect("default_event", (replace(event, value=float(ctx.get("in"))),)))


def _bank_select(ctx) -> None:
    if ctx.get("in") and not ctx.settle and ctx.allow():
        ctx.emit(Effect("bank_select", (ctx.owner, ctx.params["device"], ctx.params["bank"])))


def _bank_indicator(ctx) -> None:
    """Hold the bank indicator while the input is true; it only lights LEDs, so no brake."""

    previous, current = level_edge(ctx)
    device = ctx.params["device"]
    if current and not previous:
        ctx.state["holding"] = True
        ctx.emit(Effect("bank_indicator", (ctx.owner, device, True)))
    elif previous and not current and ctx.state.pop("holding", False):
        ctx.emit(Effect("bank_indicator", (ctx.owner, device, False), release=True))


def _slot(name: str = "slot", default: int = 1, low: int = lim.ENCODER_SLOT_MIN):
    return param(name, "integer", default, "Slot", "Encoder-Slot der onPC", min=low, max=lim.ENCODER_SLOT_MAX)


def _check_target(params, ctx) -> None:
    ctx.require(
        (params["slot"] > 0) != bool(params["attribute"]),
        "slot",
        "genau eines von slot oder attribute angeben",
    )


def _check_hardkey(params, ctx) -> None:
    try:
        hardkeys.resolve(params["hardkey"])
    except hardkeys.UnknownHardkey:
        ctx.fail("hardkey", f"unbekannter Hardkey {params['hardkey']!r}")


def _check_software_device(params, ctx):
    config = ctx.config
    device = params["device"]
    entry = config.devices.get(device)
    if entry is None:
        ctx.fail("device", f"unbekanntes Gerät {device!r}")
    settings = config.mapping.device_banks.get(device)
    if settings is None or not settings.software_banks:
        ctx.fail("device", f"Gerät {device!r} nutzt keine Software-Bänke (software_banks = true)")
    return entry


def _check_bank_select(params, ctx) -> None:
    entry = _check_software_device(params, ctx)
    profile = ctx.config.profiles[entry.profile]
    ctx.require(profile.bank(params["bank"]) is not None, "bank", f"Bank {params['bank']} ist im Profil nicht definiert")


def _check_bank_indicator(params, ctx) -> None:
    _check_software_device(params, ctx)


def _check_transport(params, ctx) -> None:
    ctx.require(
        params["transport"] != "midi" or ctx.config.midi_remote.enabled,
        "transport",
        'transport = "midi" braucht [midi_remote] enabled = true',
    )


_PLAYBACK_PARAMS = (
    param(*_PAGE[:3], _PAGE[3], _PAGE[4]),
    param("executor", "integer", None, "Executor", "Executor-Nummer", min=lim.EXECUTOR_MIN, max=lim.EXECUTOR_MAX),
)

HARDKEY_OUT = NodeType(
    "ma.hardkey", _CATEGORY, EFFECT, "MA-Taste", "Sendet Press und Release eines Hardkeys, solange der Eingang wahr ist.",
    params=(param("hardkey", "text", None, "Hardkey", "Name oder Alias des Hardkeys"),),
    ports=(PortRule("in", IN, BOOL, required=True),),
    evaluate=_hardkey,
    check=_check_hardkey,
)
COMMAND_OUT = NodeType(
    "ma.command", _CATEGORY, EFFECT, "MA-Befehl", "Sendet bei einem Impuls eine Befehlszeile.",
    params=(param("text", "text", None, "Befehl", "Befehlszeile der MA"),),
    ports=(PortRule("in", IN, PULSE, required=True, label="Bank wählen"),),
    evaluate=_command,
)
SCREEN_OUT = NodeType(
    "ma.screen_shortcut", _CATEGORY, EFFECT, "Screen-Taste", "Löst bei einem Impuls einen Screen-Shortcut aus.",
    params=(param("screen", "integer", None, "Screen", "Screen 1 bis 6", min=1, max=6),),
    ports=(PortRule("in", IN, PULSE, required=True),),
    evaluate=_screen_shortcut,
)
ENCODER_TARGET = NodeType(
    "encoder.target", _CATEGORY, EFFECT, "Encoder-Ziel", "Leitet Encoder-Schritte an einen Attribut-Slot oder ein festes Attribut.",
    params=(
        _slot(default=0, low=0),
        param("attribute", "text", "", "Attribut", "Festes Attribut statt Slot (Dim, Pan, ...)"),
    ),
    ports=(
        PortRule("in", IN, DELTA, required=True, label="Drehschritte"),
        PortRule("screen", IN, BOOL, help="Optional: bei an steuert der Encoder den Screen statt des Attributs."),
        PortRule("resolution", IN, NUMBER, help="Optional: Auflösung (Faktor) der Schritte; ohne Anschluss 1."),
    ),
    evaluate=_target,
    check=_check_target,
)
ENCODER_CLICK = NodeType(
    "encoder.press", _CATEGORY, EFFECT, "Encoder-Klick", "Sendet den Klick eines Slot-Encoders; das Ziel wird beim Drücken festgehalten.",
    params=(_slot(),),
    ports=(PortRule("in", IN, BOOL, required=True), PortRule("screen", IN, BOOL)),
    evaluate=_click,
)
RESOLUTION = NodeType(
    "encoder.cycle_resolution", _CATEGORY, EFFECT, "Auflösung weiterschalten",
    "Schaltet bei einem Impuls die onPC-Auflösung des Attributs hinter dem Slot weiter (nicht für Screen-Ziele).",
    params=(_slot(),),
    ports=(PortRule("in", IN, PULSE, required=True), PortRule("screen", IN, BOOL)),
    evaluate=_cycle_resolution,
)
PLAYBACK_BUTTON = NodeType(
    "playback.button", _CATEGORY, EFFECT, "Playback-Taste", "Drückt und löst eine Executor-Taste, solange der Eingang wahr ist.",
    params=(
        *_PLAYBACK_PARAMS,
        param("button", "integer", 1, "Taste", "Taste 1 bis 3 des Executors", min=1, max=3),
        param("transport", "enum", "auto", "Transport", "auto wählt wie ein Mapping-Ziel", enum=("auto", "web", "midi")),
    ),
    ports=(PortRule("in", IN, BOOL, required=True),),
    evaluate=_playback_button,
    check=_check_transport,
)
PLAYBACK_FADER = NodeType(
    "playback.fader", _CATEGORY, EFFECT, "Playback-Fader", "Setzt einen Executor-Fader auf den Wert 0 bis 1.",
    params=_PLAYBACK_PARAMS,
    ports=(PortRule("in", IN, NUMBER, required=True),),
    evaluate=_playback_fader,
)
BANK_SELECT = NodeType(
    "bank.select", _CATEGORY, EFFECT, "Bank wählen",
    "Setzt bei einem Impuls die aktive Software-Bank eines Geräts. Die Bank des Geräts selbst bleibt unverändert.",
    params=(
        param("device", "text", None, "Gerät", "Gerät mit Software-Bänken"),
        param("bank", "integer", None, "Bank", "Zu wählende Bank", min=1, max=16),
    ),
    ports=(PortRule("in", IN, PULSE, required=True),),
    evaluate=_bank_select,
    check=_check_bank_select,
)
BANK_INDICATOR = NodeType(
    "bank.indicator", _CATEGORY, EFFECT, "Bank-Anzeige halten",
    "Zeigt die aktive Bank des Geräts auf den LEDs, solange der Eingang wahr ist (Spalte der Bank in der Anzeigefarbe).",
    params=(param("device", "text", None, "Gerät", "Gerät mit Software-Bänken"),),
    ports=(PortRule("in", IN, BOOL, required=True),),
    evaluate=_bank_indicator,
    check=_check_bank_indicator,
)
DEFAULT = NodeType(
    "mapping.default", _CATEGORY, EFFECT, "Standard-Belegung",
    "Führt die Eingabe eines übernommenen Controls aus, als hätte der Graph sie nicht übernommen (Playback-Router und Mapping).",
    params=(param("signal", "enum", BOOL, "Signaltyp", "Taste (bool), Encoder (delta) oder absolutes Control (number)", enum=(BOOL, DELTA, NUMBER)),),
    ports=(PortRule("in", IN, "$signal", required=True),),
    evaluate=_default,
)

NODES = (
    HARDKEY_OUT, COMMAND_OUT, SCREEN_OUT, ENCODER_TARGET, ENCODER_CLICK,
    RESOLUTION, PLAYBACK_BUTTON, PLAYBACK_FADER, BANK_SELECT, BANK_INDICATOR, DEFAULT,
)
