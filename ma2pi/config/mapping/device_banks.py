"""``[mapping.device_banks.<device>]``: per-bank overrides of one device."""

from __future__ import annotations

from typing import Any, Mapping

from ..devices import DeviceConfig
from ..errors import ConfigError
from ..fields import bool_, int_, reject_unknown, table
from ..profiles.model import ProfileConfig
from .context import MappingContext
from .encoders import parse_encoders
from .keys import parse_keys
from .model import DeviceBankMapping, DeviceBankSettings, PlaybackMapping
from .playbacks import parse_playback_overrides


_SCALAR_KEYS = {"bank_size", "software_banks", "hardware_bank"}


def _check_layer_keys(device_item: Mapping[str, Any], device_path: str) -> None:
    for key in device_item:
        if key not in _SCALAR_KEYS:
            try:
                int(key)
            except (TypeError, ValueError) as exc:
                raise ConfigError(device_path, f"unbekannter Schlüssel: {key}") from exc


def _parse_bank_size(device_item: Mapping[str, Any], device_path: str) -> int | None:
    if "bank_size" not in device_item:
        return None
    bank_size = int_(device_item["bank_size"], f"{device_path}.bank_size")
    if bank_size < 1:
        raise ConfigError(f"{device_path}.bank_size", "muss mindestens 1 sein")
    return bank_size


def _parse_software_banks(
    device_item: Mapping[str, Any],
    device_path: str,
    profile: ProfileConfig,
) -> tuple[bool, int | None]:
    software = False
    if "software_banks" in device_item:
        software = bool_(device_item["software_banks"], f"{device_path}.software_banks")
    hardware: int | None = None
    if "hardware_bank" in device_item:
        hardware = int_(device_item["hardware_bank"], f"{device_path}.hardware_bank")
        if profile.bank(hardware) is None:
            raise ConfigError(
                f"{device_path}.hardware_bank",
                f"Bank {hardware} ist im Profil nicht definiert",
            )
    if software and len(profile.banks) < 2:
        raise ConfigError(
            f"{device_path}.software_banks",
            "verlangt ein Profil mit mindestens zwei Bänken",
        )
    return software, hardware


def _parse_layer(
    key: str,
    raw_layer: Any,
    layer_path: str,
    device_name: str,
    profile: ProfileConfig,
    valid_banks: set[int],
    context: MappingContext,
    playbacks: Mapping[str, PlaybackMapping],
) -> DeviceBankMapping:
    number = int(key)
    if not 1 <= number <= 16:
        raise ConfigError(layer_path, "Bank muss zwischen 1 und 16 liegen")
    if number not in valid_banks:
        raise ConfigError(layer_path, f"Bank {number} ist im Profil nicht definiert")
    layer_item = table(raw_layer, layer_path)
    reject_unknown(layer_item, {"ma_page", "keys", "encoders", "playbacks"}, layer_path)
    ma_page: int | None = None
    if "ma_page" in layer_item:
        ma_page = int_(layer_item["ma_page"], f"{layer_path}.ma_page")
        if ma_page < 1:
            raise ConfigError(f"{layer_path}.ma_page", "muss mindestens 1 sein")
    profile_context = context.for_profile(profile)
    layer_keys = parse_keys(
        layer_item.get("keys", {}), f"{layer_path}.keys", profile_context.controls
    )
    layer_encoders = parse_encoders(
        layer_item.get("encoders", []),
        f"{layer_path}.encoders",
        profile_context.encoder_ids,
    )
    layer_playbacks = parse_playback_overrides(
        layer_item.get("playbacks", {}),
        f"{layer_path}.playbacks",
        device_name,
        profile_context,
        playbacks,
    )
    return DeviceBankMapping(ma_page, layer_keys, layer_encoders, layer_playbacks)


def parse_device_banks(
    data: Mapping[str, Any],
    path: str,
    profiles: Mapping[str, ProfileConfig],
    devices: Mapping[str, DeviceConfig] | None,
    context: MappingContext,
    playbacks: Mapping[str, PlaybackMapping],
) -> dict[str, DeviceBankSettings]:
    device_banks: dict[str, DeviceBankSettings] = {}
    banks_raw = table(data.get("device_banks", {}), f"{path}.device_banks")
    for device_name, raw_device in banks_raw.items():
        device_path = f"{path}.device_banks.{device_name}"
        device_item = table(raw_device, device_path)
        if not devices or device_name not in devices:
            raise ConfigError(device_path, f"unbekanntes Gerät {device_name!r}")
        profile = profiles[devices[device_name].profile]
        valid_banks = {bank.number for bank in profile.banks} or {1}
        _check_layer_keys(device_item, device_path)
        bank_size = _parse_bank_size(device_item, device_path)
        software_banks, hardware_bank = _parse_software_banks(
            device_item, device_path, profile
        )
        layers = {
            int(key): _parse_layer(
                key,
                raw_layer,
                f"{device_path}.{key}",
                device_name,
                profile,
                valid_banks,
                context,
                playbacks,
            )
            for key, raw_layer in device_item.items()
            if key not in _SCALAR_KEYS
        }
        device_banks[device_name] = DeviceBankSettings(
            bank_size, layers, software_banks, hardware_bank
        )
    return device_banks
