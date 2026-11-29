"""``[mapping.encoder_resolution]``: step sizes for wheel and attribute encoders."""

from __future__ import annotations

from typing import Any, Mapping

from ..errors import ConfigError
from ..fields import float_, reject_unknown, string, table
from .model import ModifierMapping, ResolutionSet, ResolutionSettings


def _parse_set(value: Any, sub_path: str, default: ResolutionSet) -> ResolutionSet:
    if value is None:
        return default
    item = table(value, sub_path)
    reject_unknown(item, {"normal", "fine", "ultra"}, sub_path)
    values = {}
    for key, fallback in (
        ("normal", default.normal),
        ("fine", default.fine),
        ("ultra", default.ultra),
    ):
        number = float_(item.get(key, fallback), f"{sub_path}.{key}")
        if number <= 0:
            raise ConfigError(f"{sub_path}.{key}", "muss größer 0 sein")
        values[key] = number
    return ResolutionSet(**values)


def parse_resolution(
    raw: Any, modifiers: Mapping[str, ModifierMapping]
) -> ResolutionSettings:
    if raw is None:
        return ResolutionSettings()
    path = "mapping.encoder_resolution"
    data = table(raw, path)
    reject_unknown(data, {"wheel", "attribute", "modifiers"}, path)
    wheel = _parse_set(data.get("wheel"), f"{path}.wheel", ResolutionSet(1.0, 0.25, 0.1))
    attribute = _parse_set(
        data.get("attribute"), f"{path}.attribute", ResolutionSet(1.0, 0.1, 0.01)
    )
    mods = table(data.get("modifiers", {}), f"{path}.modifiers")
    reject_unknown(mods, {"fine", "ultra", "cycle"}, f"{path}.modifiers")
    fine = string(mods["fine"], f"{path}.modifiers.fine") if "fine" in mods else ""
    ultra = string(mods["ultra"], f"{path}.modifiers.ultra") if "ultra" in mods else ""
    cycle = string(mods["cycle"], f"{path}.modifiers.cycle") if "cycle" in mods else ""
    for key, name in (("fine", fine), ("ultra", ultra), ("cycle", cycle)):
        if not name:
            continue
        if name not in modifiers:
            raise ConfigError(
                f"{path}.modifiers.{key}", f"Modifier {name!r} ist nicht definiert"
            )
        if not modifiers[name].local:
            raise ConfigError(
                f"{path}.modifiers.{key}", f"Modifier {name!r} muss local sein"
            )
    return ResolutionSettings(
        wheel=wheel,
        attribute=attribute,
        fine_modifier=fine,
        ultra_modifier=ultra,
        cycle_modifier=cycle,
    )
