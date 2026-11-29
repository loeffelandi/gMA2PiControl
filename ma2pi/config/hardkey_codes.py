from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from .. import hardkeys
from .errors import ConfigError
from .fields import bool_, int_, reject_unknown, require, table
from .mapping.model import MappingSettings


@dataclass(frozen=True, slots=True)
class HardkeyCode:
    """Canbus keycode for one hardkey and its verification state."""

    code: int
    verified: bool = False


def parse_hardkeys(raw: Any) -> Mapping[str, HardkeyCode]:
    path = "hardkeys"
    if raw is None:
        return {}
    data = table(raw, path)
    codes: dict[str, HardkeyCode] = {}
    for name, entry in data.items():
        item_path = f"{path}.{name}"
        try:
            canonical = hardkeys.resolve(name)
        except hardkeys.UnknownHardkey as exc:
            raise ConfigError(item_path, f"unbekannter Hardkey {name!r}") from exc
        if canonical != name:
            raise ConfigError(
                item_path,
                f"Keycode muss unter dem kanonischen Namen {canonical!r} stehen",
            )
        item = table(entry, item_path)
        reject_unknown(item, {"code", "verified"}, item_path)
        code = int_(require(item, "code", item_path), f"{item_path}.code")
        if not 1 <= code <= 255:
            raise ConfigError(f"{item_path}.code", "muss zwischen 1 und 255 liegen")
        verified = bool_(require(item, "verified", item_path), f"{item_path}.verified")
        codes[name] = HardkeyCode(code, verified)
    return codes


def require_hardkey_codes(
    mapping: MappingSettings, codes: Mapping[str, HardkeyCode]
) -> None:
    used: dict[str, str] = {}
    for control, entry in mapping.keys.items():
        if entry.hardkey is not None:
            used[control] = entry.hardkey
    for control, entry in mapping.modifiers.items():
        if entry.hardkey is not None:
            used[control] = entry.hardkey
    for dev_name, dev_banks in mapping.device_banks.items():
        for bank_num, layer in dev_banks.banks.items():
            for control, entry in layer.keys.items():
                if entry.hardkey is not None:
                    used[f"{dev_name}.{bank_num}.{control}"] = entry.hardkey

    for control, value in sorted(used.items()):
        canonical = hardkeys.resolve(value)
        if canonical not in codes:
            raise ConfigError(
                f"hardkeys.{canonical}",
                f"fehlender Keycode für Hardkey {canonical!r} (verwendet von {control})",
            )
