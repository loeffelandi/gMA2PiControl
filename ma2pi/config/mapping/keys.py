"""``[mapping.keys]``: what a key press does."""

from __future__ import annotations

from typing import Any, Mapping

from ... import hardkeys
from ..errors import ConfigError
from ..fields import bool_, int_, reject_unknown, string, table
from .model import KeyMapping

_KINDS = ("hardkey", "command", "screen_mode", "encoder_press", "screen")


def validate_hardkey(value: Any, path: str) -> None:
    if not isinstance(value, str):
        raise ConfigError(path, "muss ein Hardkey-Name sein")
    try:
        hardkeys.resolve(value)
    except hardkeys.UnknownHardkey as exc:
        raise ConfigError(path, f"unbekannter Hardkey {value!r}") from exc


def parse_key_mapping(
    item: Mapping[str, Any],
    item_path: str,
    control: str,
    controls: set[str],
) -> KeyMapping:
    reject_unknown(item, set(_KINDS), item_path)
    if control not in controls:
        raise ConfigError(item_path, f"Control {control!r} kommt in keinem Profil vor")
    kinds = [name for name in _KINDS if name in item]
    if len(kinds) != 1:
        raise ConfigError(
            item_path,
            "genau eines von hardkey, command, screen_mode, encoder_press oder screen angeben",
        )
    kind = kinds[0]
    if kind == "hardkey":
        validate_hardkey(item["hardkey"], f"{item_path}.hardkey")
        return KeyMapping(hardkey=item["hardkey"])
    if kind == "command":
        return KeyMapping(command=string(item["command"], f"{item_path}.command"))
    if kind == "screen_mode":
        return KeyMapping(
            screen_mode=bool_(item["screen_mode"], f"{item_path}.screen_mode")
        )
    if kind == "screen":
        screen = int_(item["screen"], f"{item_path}.screen")
        if not 1 <= screen <= 6:
            raise ConfigError(f"{item_path}.screen", "muss zwischen 1 und 6 liegen")
        return KeyMapping(screen=screen)
    slot = int_(item["encoder_press"], f"{item_path}.encoder_press")
    if not 1 <= slot <= 8:
        raise ConfigError(f"{item_path}.encoder_press", "muss zwischen 1 und 8 liegen")
    return KeyMapping(encoder_press=slot)


def parse_keys(
    raw: Any, path: str, controls: set[str]
) -> dict[str, KeyMapping]:
    """``raw`` is the ``keys`` table at ``path`` (global or one device bank)."""

    keys_raw = table(raw, path)
    keys: dict[str, KeyMapping] = {}
    for control, entry in keys_raw.items():
        item_path = f"{path}.{control}"
        keys[control] = parse_key_mapping(
            table(entry, item_path), item_path, control, controls
        )
    return keys
