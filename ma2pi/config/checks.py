"""Cross checks that need runtime modules (feedback, MIDI remote).

These are the only function level imports of the package; they point outwards
on purpose so ``ma2pi.config`` stays a leaf at module level.
"""

from __future__ import annotations

from .app import AppConfig
from .errors import ConfigError


def check_led_note_owner(config: AppConfig) -> None:
    """A button LED belongs either to a fixed ``[led]`` function or to feedback."""

    led = config.led
    if not led.enabled:
        return
    device = led.device
    if device is None:
        midi_devices = [
            name for name, item in config.devices.items() if item.backend == "midi"
        ]
        if len(midi_devices) != 1:
            return
        device = midi_devices[0]
    owners = {
        led.note: "led.note",
        led.fine_note: "led.fine_note",
        led.nipple_note: "led.nipple_note",
    }
    from ..feedback.targets import build_feedback_targets

    targets, _ = build_feedback_targets(config)
    for target in targets:
        owner = owners.get(target.note) if target.device == device else None
        if owner is not None:
            raise ConfigError(
                owner,
                f"Note {target.note} an {device} ist zugleich LED-Feedback-Ziel "
                f"mapping.playbacks.{target.control}",
            )


def check_midi_address_space(config: AppConfig) -> None:
    if not config.midi_remote.enabled:
        return
    from ..midi_remote import AddressSpaceExhausted, assign_addresses
    from ..playback_targets import midi_button_targets

    try:
        assign_addresses(midi_button_targets(config), config.midi_remote.channels)
    except AddressSpaceExhausted as exc:
        raise ConfigError("midi_remote.channels", str(exc)) from exc


def check_graphs(config: AppConfig) -> None:
    """Validate every stored graph; names and LED notes only of the active one."""

    from . import limits as lim

    active = config.graph.active
    if active != lim.GRAPH_STANDARD_ID and active not in config.graphs:
        raise ConfigError("graph.active", f"unbekannter Graph {active!r}")
    from ..graph.validate import validate_config

    validate_config(config)
