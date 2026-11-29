"""``[led]`` output over the MIDI manager: target lookup and hot reload."""

from __future__ import annotations

import asyncio
import logging
from typing import Callable

from .config import AppConfig
from .hid_input import device_matches
from .led_output import LedOutput
from .ma2_client import Ma2Client
from .mapping import MappingEngine
from .midi_input import MidiManager, list_midi_devices

LOGGER = logging.getLogger("ma2pi")


def find_led_target(config: AppConfig) -> tuple[str, str] | None:
    """Return ``(midi node, device name)`` for a configured MIDI LED device."""

    try:
        infos = list_midi_devices()
    except Exception as exc:  # pragma: no cover - hardware dependent
        LOGGER.warning("MIDI-Enumeration für LED fehlgeschlagen: %s", exc)
        return None
    for name, device in config.devices.items():
        if device.backend != "midi":
            continue
        for info in infos:
            if device_matches(device, info):
                return info.path, name
    return None


def resolve_led_device_name(config: AppConfig) -> str | None:
    """Return the configured MIDI device name owned by ``[led]``."""

    if config.led.device is not None:
        device = config.devices.get(config.led.device)
        if device is None or device.backend != "midi":
            return None
        return config.led.device
    for name, device in config.devices.items():
        if device.backend == "midi":
            return name
    return None


def led_step(
    config: AppConfig,
    client: Ma2Client,
    midi: MidiManager,
    holder: dict,
    on_release: Callable[[str], None] | None = None,
    on_open: Callable[[str], None] | None = None,
) -> None:
    """Reconcile ASL LED output over ``MidiManager`` without opening a second fd.

    ``on_open`` is told the device name once its LED output is (re)opened, so
    the graph can show its wanted LED states again.

    ``on_release`` is told the device name whenever ``[led]`` hands the
    buttons back to the device (``9F 7F 7E``), which can blank LEDs that the
    executor feedback drives on the same device.
    """

    current: LedOutput | None = holder.get("led")
    if not config.led.enabled:
        if current is not None:
            current.close()
            holder.clear()
            client.set_led(None)
            LOGGER.info("LED-Ausgabe deaktiviert")
            if on_release is not None:
                on_release(current.device_name)
        return

    name = resolve_led_device_name(config)
    open_gens = getattr(midi, "open_generations", {}) or {}
    open_paths = getattr(midi, "open_devices", {}) or {}
    if name is None or name not in open_gens:
        if current is not None:
            current.close()
            holder.clear()
            client.set_led(None)
        return

    gen = open_gens[name]
    path = open_paths.get(name, name)
    if (
        current is not None
        and holder.get("device") == name
        and holder.get("generation") == gen
        and holder.get("settings") == config.led
    ):
        return

    if current is not None:
        current.close()
    led = LedOutput(
        path,
        config.led,
        sender=lambda payload, dev=name: midi.send(dev, payload),
    )
    led.device_name = name
    led.open()
    led.enable()
    if config.graph.standard_scenarios == "on":
        led.apply_mode(client.screen_encoder_active)
    if current is not None and on_release is not None:
        on_release(current.device_name)
    holder.clear()
    holder.update(
        {
            "led": led,
            "device": name,
            "generation": gen,
            "settings": config.led,
        }
    )
    client.set_led(led)
    LOGGER.info("LED-Ausgabe aktiv auf %s (Note %d)", path, config.led.note)
    if on_open is not None:
        on_open(name)


async def led_loop(
    engine: MappingEngine,
    client: Ma2Client,
    midi: MidiManager,
    holder: dict,
    on_release: Callable[[str], None] | None = None,
    on_open: Callable[[str], None] | None = None,
) -> None:
    """Keep ``[led]`` synchronised with hot-reloads and MIDI replugs."""

    while True:
        led_step(engine.config, client, midi, holder, on_release, on_open)
        await asyncio.sleep(1.0)
