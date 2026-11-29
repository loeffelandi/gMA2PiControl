"""``[mapping.modifiers]``: keys that change what an encoder does."""

from __future__ import annotations

from typing import Any, Mapping

from ..errors import ConfigError
from ..fields import bool_, reject_unknown, require, table
from .keys import validate_hardkey
from .model import ModifierMapping


def parse_modifiers(
    data: Mapping[str, Any], path: str, controls: set[str]
) -> dict[str, ModifierMapping]:
    modifiers_raw = table(data.get("modifiers", {}), f"{path}.modifiers")
    modifiers: dict[str, ModifierMapping] = {}
    for control, entry in modifiers_raw.items():
        item_path = f"{path}.modifiers.{control}"
        item = table(entry, item_path)
        reject_unknown(item, {"hardkey", "local"}, item_path)
        if control not in controls:
            raise ConfigError(item_path, f"Control {control!r} kommt in keinem Profil vor")
        if "hardkey" in item and "local" in item:
            raise ConfigError(item_path, "hardkey und local schließen sich aus")
        if "local" in item:
            modifiers[control] = ModifierMapping(
                local=bool_(item["local"], f"{item_path}.local")
            )
            continue
        hardkey = require(item, "hardkey", item_path)
        validate_hardkey(hardkey, f"{item_path}.hardkey")
        modifiers[control] = ModifierMapping(hardkey=hardkey)
    return modifiers
