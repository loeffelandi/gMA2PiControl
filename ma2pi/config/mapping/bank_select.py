"""``[mapping.bank_select]``: keys that switch the software bank of a device."""

from __future__ import annotations

from typing import Any, Mapping

from ..devices import DeviceConfig
from ..errors import ConfigError
from ..fields import int_, reject_unknown, require, string, table
from ..profiles.model import ProfileConfig
from .model import BankSelectAssign, BankSelectSettings, DeviceBankSettings, ModifierMapping


def _parse_row(
    index: int,
    raw: Any,
    controls: set[str],
    profiles: Mapping[str, ProfileConfig],
    devices: Mapping[str, DeviceConfig] | None,
    device_banks: Mapping[str, DeviceBankSettings],
) -> BankSelectAssign:
    path = f"mapping.bank_select.assign[{index}]"
    item = table(raw, path)
    reject_unknown(item, {"control", "device", "bank"}, path)
    control = string(require(item, "control", path), f"{path}.control")
    device = string(require(item, "device", path), f"{path}.device")
    bank = int_(require(item, "bank", path), f"{path}.bank")
    if control not in controls:
        raise ConfigError(f"{path}.control", f"Control {control!r} kommt in keinem Profil vor")
    if not devices or device not in devices:
        raise ConfigError(f"{path}.device", f"unbekanntes Gerät {device!r}")
    if not device_banks.get(device, DeviceBankSettings()).software_banks:
        raise ConfigError(
            f"{path}.device",
            f"Gerät {device!r} nutzt keine Software-Bänke (software_banks = true)",
        )
    profile = profiles[devices[device].profile]
    if profile.bank(bank) is None:
        raise ConfigError(f"{path}.bank", f"Bank {bank} ist im Profil nicht definiert")
    return BankSelectAssign(control, device, bank)


def parse_bank_select(
    data: Mapping[str, Any],
    path: str,
    controls: set[str],
    modifiers: Mapping[str, ModifierMapping],
    profiles: Mapping[str, ProfileConfig],
    devices: Mapping[str, DeviceConfig] | None,
    device_banks: Mapping[str, DeviceBankSettings],
) -> BankSelectSettings:
    section = f"{path}.bank_select"
    item = table(data.get("bank_select", {}), section)
    reject_unknown(item, {"modifier", "assign"}, section)
    modifier = ""
    if "modifier" in item:
        modifier = string(item["modifier"], f"{section}.modifier", allow_empty=True)
        if modifier and modifier not in modifiers:
            raise ConfigError(
                f"{section}.modifier",
                f"{modifier!r} ist kein Modifier aus mapping.modifiers",
            )
    rows_raw = item.get("assign", [])
    if not isinstance(rows_raw, list):
        raise ConfigError(f"{section}.assign", "muss ein Array sein")
    rows: list[BankSelectAssign] = []
    seen: dict[tuple[str, str], int] = {}
    for index, raw in enumerate(rows_raw):
        row = _parse_row(index, raw, controls, profiles, devices, device_banks)
        if modifier and row.control == modifier:
            raise ConfigError(
                f"{section}.assign[{index}].control",
                "darf nicht der Modifier selbst sein",
            )
        key = (row.control, row.device)
        if key in seen:
            raise ConfigError(
                f"{section}.assign[{index}]",
                f"doppelt zu assign[{seen[key]}] ({row.control} -> {row.device})",
            )
        seen[key] = index
        rows.append(row)
    return BankSelectSettings(modifier, tuple(rows))
