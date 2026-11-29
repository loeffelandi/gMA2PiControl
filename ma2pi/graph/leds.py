"""Which LED protocol a device speaks, as far as graph LED nodes are concerned."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from ..config import AppConfig


def led_device(config: "AppConfig") -> str | None:
    """The device the fixed ``[led]`` functions drive (``None`` if ambiguous)."""

    led = config.led
    if led.device is not None:
        return led.device
    midi = [name for name, item in config.devices.items() if item.backend == "midi"]
    return midi[0] if len(midi) == 1 else None


def led_protocol(config: "AppConfig", device: str) -> str | None:
    """``midicraft-v2``, ``asl-mk2`` or ``None`` (no LED protocol known)."""

    entry = config.devices.get(device)
    if entry is None:
        return None
    declared = config.profiles[entry.profile].led_feedback
    if declared is not None:
        return declared.protocol
    if device == led_device(config):
        return "asl-mk2"
    return None
