"""Device and logical-control descriptions for the configuration UI."""

from __future__ import annotations

import logging
from dataclasses import asdict
from typing import Any, Iterable

from ..config import AppConfig, DeviceConfig, ProfileConfig
from ..feedback.encoders import ASL_DEFAULT_COLORS
from ..graph.leds import led_device, led_protocol
from ..hid_input import DeviceInfo, device_matches, list_devices
from ..midi_input import list_midi_devices
from ..palette import PALETTE, PALETTE_RGB

LOGGER = logging.getLogger("ma2pi.web.devices")


def _controls(profile: ProfileConfig) -> dict[str, Any]:
    keys = [
        {"code": code, "control": control}
        for code, control in sorted(profile.keys.items())
    ]
    notes = [
        {"note": note, "control": control}
        for note, control in sorted(profile.notes.items())
    ]
    encoders = [
        {
            "id": encoder.id,
            "control": f"encoder.{encoder.id}",
            "axis": encoder.control,
            "detents_per_revolution": encoder.detents_per_revolution,
            "direction": encoder.direction,
            "threshold": encoder.threshold,
        }
        for encoder in profile.encoders
    ]
    midi_encoders = [
        {
            "id": encoder.id,
            "control": f"encoder.{encoder.id}",
            "note": encoder.note,
            "cw_velocity": encoder.cw_velocity,
            "ccw_velocity": encoder.ccw_velocity,
            "direction": encoder.direction,
        }
        for encoder in profile.midi_encoders
    ]
    values = [
        {"control": value.control, "note": value.note, "kind": value.kind}
        for value in profile.midi_values
    ]
    inventory = [
        {
            "id": control.id,
            "kind": control.kind,
            "label": control.label,
            **(
                {"encoder_id": control.encoder_id}
                if control.encoder_id is not None
                else {}
            ),
        }
        for control in profile.controls
    ]
    declared = {control["id"] for control in inventory}
    for control_id, kind in sorted(profile.control_kinds.items()):
        if control_id not in declared:
            inventory.append({"id": control_id, "kind": kind, "label": None})
    banks = [
        {
            "number": bank.number,
            "channel": bank.channel,
            "notes": {str(note): control for note, control in bank.notes.items()},
        }
        for bank in profile.banks
    ]
    logical = sorted(
        {entry["control"] for entry in keys}
        | {entry["control"] for entry in notes}
        | {entry["control"] for entry in encoders}
        | {entry["control"] for entry in midi_encoders}
        | {entry["control"] for entry in values}
        | {control["id"] for control in inventory}
    )
    return {
        "keys": keys,
        "notes": notes,
        "encoders": encoders,
        "midi_encoders": midi_encoders,
        "values": values,
        "inventory": inventory,
        "banks": banks,
        "logical": logical,
    }


def _bank_size(config: AppConfig, name: str, profile: ProfileConfig) -> int:
    settings = config.mapping.device_banks.get(name)
    if settings is not None and settings.bank_size is not None:
        return settings.bank_size
    kinds = profile.control_kinds
    faders = sum(1 for kind in kinds.values() if kind == "fader")
    if faders:
        return faders
    buttons = sum(1 for kind in kinds.values() if kind == "button")
    return max(1, buttons)


def _layout(config: AppConfig, device: DeviceConfig) -> dict[str, Any] | None:
    layout = config.layouts.get(device.profile)
    if layout is None:
        return None
    return {
        "profile": layout.profile,
        "columns": layout.columns,
        "rows": [
            {"cells": [asdict(cell) for cell in row.cells]} for row in layout.rows
        ],
    }


def _asl_css(index: int) -> str:
    """Display colour of an ASL index (2 bits per channel, like the UI preview)."""

    def channel(shift: int) -> int:
        return ((index >> shift) & 3) * 85

    return f"#{channel(4):02x}{channel(2):02x}{channel(0):02x}"


def _led(config: AppConfig, name: str, profile: ProfileConfig) -> dict[str, Any] | None:
    """LED capabilities of a device as the colour, level and LED fields need them."""

    protocol = led_protocol(config, name)
    if protocol is None:
        return None
    feedback = profile.led_feedback
    if protocol == "asl-mk2":
        table = {**ASL_DEFAULT_COLORS, **dict(feedback.colors if feedback else ())}
        palette = [{"name": color, "index": table[color], "css": _asl_css(table[color])} for color in PALETTE]
        levels = "percent"
    else:
        palette = [
            {"name": color, "index": index, "css": "#{:02x}{:02x}{:02x}".format(*PALETTE_RGB[color])}
            for index, color in enumerate(PALETTE)
        ]
        levels = "steps"
    notes = list(feedback.notes) if feedback is not None and feedback.notes is not None else None
    return {
        "protocol": protocol,
        "palette": palette,
        "notes": notes,
        "levels": levels,
        "output": name == led_device(config),
    }


def _detected(info: DeviceInfo) -> dict[str, Any]:
    return {
        "path": info.path,
        "name": info.name,
        "vendor_id": info.vendor_id,
        "product_id": info.product_id,
        "vendor_product": f"{info.vendor_id:04x}:{info.product_id:04x}",
        "readable": info.readable,
        "backend": info.backend,
        "phys": info.phys,
        "error": info.error,
    }


def _entry(
    name: str,
    device: DeviceConfig,
    profile: ProfileConfig,
    match: DeviceInfo | None,
    *,
    layout: dict[str, Any] | None = None,
    bank_size: int = 1,
    led: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "name": name,
        "backend": device.backend,
        "profile": device.profile,
        "vendor_id": device.vendor_id,
        "product_id": device.product_id,
        "vendor_product": f"{device.vendor_id:04x}:{device.product_id:04x}",
        "name_contains": device.name_contains,
        "detected": _detected(match) if match is not None else None,
        "controls": _controls(profile),
        "layout": layout,
        "bank_size": bank_size,
        "led": led,
    }


def device_summary(
    config: AppConfig,
    detected: Iterable[DeviceInfo] | None = None,
) -> list[dict[str, Any]]:
    """Describe every configured device, optionally matched to live hardware."""

    pool = list(detected or [])
    evdev_pool = sorted(
        (info for info in pool if info.backend == "evdev"),
        key=lambda info: (-info.keyboard_score, -info.input_score, info.path),
    )
    midi_pool = sorted(
        (info for info in pool if info.backend == "midi"),
        key=lambda info: info.path,
    )
    claimed_paths: set[str] = set()
    result: list[dict[str, Any]] = []
    for name, device in config.devices.items():
        candidates = midi_pool if device.backend == "midi" else evdev_pool
        match = next(
            (
                info
                for info in candidates
                if info.path not in claimed_paths and device_matches(device, info)
            ),
            None,
        )
        if match is not None:
            claimed_paths.add(match.path)
        profile = config.profiles[device.profile]
        result.append(
            _entry(
                name,
                device,
                profile,
                match,
                layout=_layout(config, device),
                bank_size=_bank_size(config, name, profile),
                led=_led(config, name, profile),
            )
        )
    return result


def detect_devices(config: AppConfig) -> list[dict[str, Any]]:
    """Enumerate hardware and merge it into the configured device list."""

    pool: list[DeviceInfo] = []
    try:
        pool.extend(list_devices())
    except Exception as exc:  # pragma: no cover - platform dependent
        LOGGER.info("evdev-Enumeration nicht verfügbar: %s", exc)
    try:
        pool.extend(list_midi_devices())
    except Exception as exc:  # pragma: no cover - platform dependent
        LOGGER.info("MIDI-Enumeration nicht verfügbar: %s", exc)
    return device_summary(config, pool)
