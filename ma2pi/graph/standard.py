"""The standard scenarios as a graph.

``compile_standard`` writes down, as an ordinary graph, what the built-in
implementation does for the encoder mode and the ASL LEDs:

* the fixed screen mode: every key assigned ``screen_mode`` toggles it,
* the momentary modifier (``mapping.screen_mode.momentary``, default MA),
* the effective mode (fixed or momentary) on the mode LED,
* the Fine and Nipple LEDs following their controls,
* the status signals ``screen_mode``, ``screen_modifier_held`` and
  ``screen_encoder_active``.

With ``[graph] standard_scenarios = "on"`` the built-in implementation does
this and the graph below is only checked (names, LED notes) and shown.  With
``"off"`` the built-in parts stand still and a copy of this graph (taken over
into ``[graphs.<id>]``) does the same, after which it can be rewired freely.

Resolution by click and the executor buttons stay in the mapping: they read the
effective mode from the ``screen_encoder_active`` signal while the standard
scenarios are off.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ..config import limits as lim
from ..config.bindings import FINE, MOMENTARY, NIPPLE, resolved_controls
from ..config.graphs import GraphConfig, NodeConfig

if TYPE_CHECKING:  # pragma: no cover
    from ..config import AppConfig

STANDARD_TITLE = "Standard-Szenarien"
BANKS_ID = "standard_banks"
SIGNAL_MODE = "screen_mode"
SIGNAL_MODIFIER = "screen_modifier_held"
SIGNAL_ACTIVE = "screen_encoder_active"

#: Catalog paths whose values become parameters of a compiled LED node.
#: Only listed when that node is present (LED output on); deprecated bindings stay out.
STANDARD_SETTINGS: dict[str, tuple[str, ...]] = {
    "led_mode": (
        "led.note",
        "led.attribute_color",
        "led.screen_color",
        "led.brightness",
    ),
    "led_fine": (
        "led.fine_note",
        "led.fine_color",
        "led.fine_idle_brightness",
        "led.fine_pressed_brightness",
    ),
    "led_nipple": (
        "led.nipple_note",
        "led.nipple_idle_color",
        "led.nipple_idle_brightness",
        "led.nipple_pressed_color",
        "led.nipple_pressed_brightness",
    ),
}

_COLUMN = 220.0
_ROW = 90.0


def settings_for_nodes(node_ids: set[str] | dict[str, Any]) -> dict[str, list[str]]:
    """Filter ``STANDARD_SETTINGS`` to nodes that exist in a compiled graph."""

    return {
        nid: list(paths)
        for nid, paths in STANDARD_SETTINGS.items()
        if nid in node_ids
    }


class _Builder:
    def __init__(self) -> None:
        self.nodes: dict[str, NodeConfig] = {}
        self.wires: dict[str, str] = {}
        self._rows: dict[int, int] = {}

    def add(self, nid: str, type_: str, column: int, **params: Any) -> str:
        row = self._rows.get(column, 0)
        self._rows[column] = row + 1
        self.nodes[nid] = NodeConfig(nid, type_, params, column * _COLUMN, row * _ROW)
        return nid

    def wire(self, target: str, source: str) -> None:
        self.wires[target] = source

    def any_of(self, sources: list[str], prefix: str, column: int, signal: str = "bool") -> str:
        """One output that is true when any of ``sources`` is (chained ``logic.or``)."""

        group = list(sources)
        index = 0
        while len(group) > 1:
            chunk, group = group[: lim.LOGIC_INPUTS_MAX], group[lim.LOGIC_INPUTS_MAX :]
            index += 1
            nid = self.add(f"{prefix}_or{index}", "logic.or", column, inputs=len(chunk), signal=signal)
            for number, source in enumerate(chunk, 1):
                self.wire(f"{nid}.in{number}", source)
            group.insert(0, f"{nid}.out")
        return group[0]


def led_device(config: "AppConfig") -> str | None:
    """The MIDI device ``[led]`` drives (same choice as the LED output)."""

    if not config.led.enabled:
        return None
    if config.led.device is not None:
        device = config.devices.get(config.led.device)
        return config.led.device if device is not None and device.backend == "midi" else None
    for name, device in config.devices.items():
        if device.backend == "midi":
            return name
    return None


def toggle_sources(config: "AppConfig") -> list[tuple[str, str, int]]:
    """``(control, device, bank)`` of every key assigned ``screen_mode`` (``""``/``0`` = any)."""

    found: list[tuple[str, str, int]] = []
    for control, key in config.mapping.keys.items():
        if key.screen_mode:
            found.append((control, "", 0))
    for device, settings in config.mapping.device_banks.items():
        for number, layer in settings.banks.items():
            for control, key in layer.keys.items():
                if key.screen_mode:
                    found.append((control, device, number))
    return found


def standard_notes(config: "AppConfig") -> list[str]:
    """What the graph does not reproduce exactly (shown with the standard graph)."""

    notes: list[str] = []
    for control, key in config.mapping.keys.items():
        if not key.screen_mode:
            continue
        for device, settings in config.mapping.device_banks.items():
            for number, layer in settings.banks.items():
                other = layer.keys.get(control)
                if other is not None and not other.screen_mode:
                    notes.append(
                        f"{control} ist nur in Bank {number} von {device} keine Toggle-Taste; "
                        "der Graph schaltet dort trotzdem um"
                    )
    return notes


def _led(b: _Builder, config: "AppConfig", device: str, kind: str, note: int, color_on: int,
         color_off: int, level_on: int, level_off: int, controls: tuple[str, ...]) -> None:
    sources = []
    for number, control in enumerate(controls, 1):
        nid = b.add(f"{kind}_key{number}", "input.control", 0, control=control)
        sources.append(f"{nid}.held")
    if sources:
        held = b.any_of(sources, kind, 1)
    else:
        held = f"{b.add(f'{kind}_off', 'input.constant', 0, kind='bool', flag=False)}.out"
    led = b.add(
        f"led_{kind}", "led.set", 3, device=device, note=note, color_on=color_on, color_off=color_off,
        level_on=level_on, level_off=level_off,
    )
    b.wire(f"{led}.on", held)


def add_bank_select(b: _Builder, config: "AppConfig") -> None:
    """``[mapping.bank_select]`` as nodes.

    Per assigned control the key is taken (``consume``); a ``route.switch``
    keyed by the modifier decides: modifier held -> a rising edge selects the
    banks, otherwise the key goes on to the standard assignment.  Without a
    modifier every press selects.  With a modifier a ``bank.indicator`` per
    device shows the active bank for as long as it is held.
    """

    select = config.mapping.bank_select
    rows: dict[str, list[tuple[str, int]]] = {}
    for row in select.assign:
        rows.setdefault(row.control, []).append((row.device, row.bank))
    if not rows:
        return
    if select.modifier:
        entry = config.mapping.modifiers.get(select.modifier)
        if entry is not None and entry.hardkey:
            # Every control that sends this hardkey is the modifier (ASL Nipple and the Cherry key alike).
            b.add("bank_modifier", "input.hardkey", 0, hardkey=entry.hardkey)
        else:
            b.add("bank_modifier", "input.control", 0, control=select.modifier)
        devices = dict.fromkeys(device for targets in rows.values() for device, _ in targets)
        for index, device in enumerate(devices, 1):
            shown = b.add(f"bank_indicator{index}", "bank.indicator", 3, device=device)
            b.wire(f"{shown}.in", "bank_modifier.held")
    for number, (control, targets) in enumerate(rows.items(), 1):
        key = b.add(f"bank_key{number}", "input.control", 0, control=control, consume=True)
        if select.modifier:
            switch = b.add(f"bank_switch{number}", "route.switch", 1, signal="bool", outputs=2, selector="bool")
            b.wire(f"{switch}.in", f"{key}.held")
            b.wire(f"{switch}.select", "bank_modifier.held")
            default = b.add(f"bank_default{number}", "mapping.default", 2, signal="bool")
            b.wire(f"{default}.in", f"{switch}.out0")
            edge = b.add(f"bank_edge{number}", "logic.edge", 2)
            b.wire(f"{edge}.in", f"{switch}.out1")
            trigger = f"{edge}.rising"
        else:
            trigger = f"{key}.pressed"
        for index, (device, bank) in enumerate(targets, 1):
            node = b.add(f"bank_select{number}_{index}", "bank.select", 3, device=device, bank=bank)
            b.wire(f"{node}.in", trigger)


def compile_bank_select(config: "AppConfig") -> GraphConfig | None:
    """The bank part alone: the graph the runtime executes while the standard scenarios are on."""

    b = _Builder()
    add_bank_select(b, config)
    if not b.nodes:
        return None
    return GraphConfig(BANKS_ID, "Bank-Umschaltung", True, b.nodes, b.wires)


def compile_standard(config: "AppConfig") -> GraphConfig:
    b = _Builder()
    sources = []
    for number, (control, device, bank) in enumerate(toggle_sources(config), 1):
        params: dict[str, Any] = {"control": control, "consume": True}
        if device:
            params.update(device=device, bank=bank)
        nid = b.add(f"toggle_key{number}", "input.control", 0, **params)
        sources.append(f"{nid}.pressed")
    mode = b.add("mode", "state.toggle", 2, initial=False)
    if sources:
        b.wire(f"{mode}.toggle", b.any_of(sources, "toggle", 1, "pulse"))

    held = [
        f"{b.add(f'modifier_key{n}', 'input.control', 0, control=control)}.held"
        for n, control in enumerate(resolved_controls(config, MOMENTARY), 1)
    ]
    if held:
        modifier = b.any_of(held, "modifier", 1)
    else:
        modifier = f"{b.add('modifier_off', 'input.constant', 0, kind='bool', flag=False)}.out"
    active = b.add("active", "logic.or", 3, inputs=2, signal="bool")
    b.wire(f"{active}.in1", f"{mode}.out")
    b.wire(f"{active}.in2", modifier)
    for name, source in (
        (SIGNAL_MODE, f"{mode}.out"),
        (SIGNAL_MODIFIER, modifier),
        (SIGNAL_ACTIVE, f"{active}.out"),
    ):
        nid = b.add(f"status_{name}", "status.signal", 4, name=name, signal="bool")
        b.wire(f"{nid}.in", source)

    device = led_device(config)
    if device is not None:
        led = config.led
        led_mode = b.add(
            "led_mode", "led.set", 4, device=device, note=led.note, color_on=led.screen_color,
            color_off=led.attribute_color, level_on=led.brightness, level_off=led.brightness,
        )
        b.wire(f"{led_mode}.on", f"{active}.out")
        _led(b, config, device, "fine", led.fine_note, led.fine_color, led.fine_color,
             led.fine_pressed_brightness, led.fine_idle_brightness, resolved_controls(config, FINE))
        _led(b, config, device, "nipple", led.nipple_note, led.nipple_pressed_color,
             led.nipple_idle_color, led.nipple_pressed_brightness, led.nipple_idle_brightness,
             resolved_controls(config, NIPPLE))
    add_bank_select(b, config)
    return GraphConfig("standard", STANDARD_TITLE, True, b.nodes, b.wires)
