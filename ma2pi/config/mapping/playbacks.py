"""``[mapping.playbacks]``, per-bank overrides and the playback transport."""

from __future__ import annotations

from typing import Any, Mapping

from ..errors import ConfigError
from ..fields import bool_, choice, int_, reject_unknown, require, table
from .context import MappingContext
from .model import PlaybackMapping, PlaybackOverride

_PLAYBACK_KEYS = {"page", "executor", "kind", "button", "accelerated", "transport"}


def parse_transport(item: Mapping[str, Any], item_path: str) -> str | None:
    if "transport" not in item:
        return None
    return choice(item["transport"], f"{item_path}.transport", {"midi", "web"})


def effective_transport(kind: str, transport: str | None, midi_enabled: bool) -> str:
    """Transport of a resolved playback target (``midi`` or ``web``)."""

    if transport is not None:
        return transport
    return "midi" if kind == "button" and midi_enabled else "web"


def _page(value: Any, item_path: str) -> int | str:
    if value == "current":
        return "current"
    page = int_(value, f"{item_path}.page")
    if page < 1:
        raise ConfigError(f"{item_path}.page", 'muss mindestens 1 sein oder "current"')
    return page


def _executor(value: Any, item_path: str) -> int:
    executor = int_(value, f"{item_path}.executor")
    if executor < 1:
        raise ConfigError(f"{item_path}.executor", "muss mindestens 1 sein")
    return executor


def _button(value: Any, item_path: str) -> int:
    button = int_(value, f"{item_path}.button")
    if not 1 <= button <= 3:
        raise ConfigError(f"{item_path}.button", "muss zwischen 1 und 3 liegen")
    return button


def _check_accelerated(
    kind: str, control: str, item_path: str, context: MappingContext
) -> None:
    if kind != "fader":
        raise ConfigError(f"{item_path}.accelerated", 'nur bei kind = "fader" erlaubt')
    if context.value_kinds.get(control) != "encoder":
        raise ConfigError(
            f"{item_path}.accelerated", "nur für absolute Encoder erlaubt"
        )


def _parse_playback(
    control: str, entry: Any, item_path: str, context: MappingContext
) -> PlaybackMapping:
    item = table(entry, item_path)
    reject_unknown(item, _PLAYBACK_KEYS, item_path)
    if control not in context.controls:
        raise ConfigError(item_path, f"Control {control!r} kommt in keinem Profil vor")
    page = _page(require(item, "page", item_path), item_path)
    executor = _executor(require(item, "executor", item_path), item_path)
    kind = choice(item.get("kind", "button"), f"{item_path}.kind", {"button", "fader"})
    if kind == "fader":
        if "button" in item:
            raise ConfigError(
                f"{item_path}.button", 'button ist nur bei kind = "button" erlaubt'
            )
        button = 1
    else:
        button = _button(item.get("button", 1), item_path)
    accelerated = bool_(item.get("accelerated", False), f"{item_path}.accelerated")
    if accelerated:
        _check_accelerated(kind, control, item_path, context)
    transport = parse_transport(item, item_path)
    return PlaybackMapping(page, executor, kind, button, accelerated, transport)


def parse_playbacks(
    data: Mapping[str, Any], path: str, context: MappingContext
) -> dict[str, PlaybackMapping]:
    playbacks_raw = table(data.get("playbacks", {}), f"{path}.playbacks")
    return {
        control: _parse_playback(control, entry, f"{path}.playbacks.{control}", context)
        for control, entry in playbacks_raw.items()
    }


def _parse_override(
    control: str,
    entry: Any,
    item_path: str,
    device_name: str,
    context: MappingContext,
    base: PlaybackMapping | None,
) -> PlaybackOverride:
    item = table(entry, item_path)
    reject_unknown(item, _PLAYBACK_KEYS, item_path)
    if control not in context.controls:
        raise ConfigError(
            item_path,
            f"Control {control!r} kommt im Profil {device_name!r} nicht vor",
        )
    if not item:
        raise ConfigError(item_path, "mindestens ein Feld angeben")
    page = _page(item["page"], item_path) if "page" in item else None
    executor = _executor(item["executor"], item_path) if "executor" in item else None
    kind: str | None = None
    if "kind" in item:
        kind = choice(item["kind"], f"{item_path}.kind", {"button", "fader"})
    button: int | None = None
    if "button" in item:
        button = _button(item["button"], item_path)
        if kind == "fader":
            raise ConfigError(
                f"{item_path}.button", 'button ist nur bei kind = "button" erlaubt'
            )
    effective_kind = kind or (base.kind if base is not None else "button")
    if button is not None and effective_kind == "fader":
        raise ConfigError(
            f"{item_path}.button", 'button ist nur bei kind = "button" erlaubt'
        )
    accelerated: bool | None = None
    if "accelerated" in item:
        accelerated = bool_(item["accelerated"], f"{item_path}.accelerated")
        if accelerated:
            _check_accelerated(effective_kind, control, item_path, context)
    if executor is None and base is None:
        raise ConfigError(item_path, "Executor fehlt und es gibt kein globales Ziel")
    if page is None and base is None:
        raise ConfigError(item_path, "Page fehlt und es gibt kein globales Ziel")
    return PlaybackOverride(
        page, executor, kind, button, accelerated, parse_transport(item, item_path)
    )


def parse_playback_overrides(
    raw: Any,
    path: str,
    device_name: str,
    context: MappingContext,
    playbacks: Mapping[str, PlaybackMapping],
) -> dict[str, PlaybackOverride]:
    """Per-bank playback overrides; ``playbacks`` are the global targets."""

    overrides_raw = table(raw, path)
    return {
        control: _parse_override(
            control,
            entry,
            f"{path}.{control}",
            device_name,
            context,
            playbacks.get(control),
        )
        for control, entry in overrides_raw.items()
    }
