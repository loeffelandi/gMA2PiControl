from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from .errors import ConfigError
from .fields import choice, int_, reject_unknown, require, string, table
from .profiles.model import ProfileConfig


@dataclass(frozen=True, slots=True)
class DeviceConfig:
    name: str
    profile: str
    vendor_id: int
    product_id: int = 0
    name_contains: str | None = None
    backend: str = "evdev"


def parse_devices(raw: Any, profiles: Mapping[str, ProfileConfig]) -> Mapping[str, DeviceConfig]:
    path = "devices"
    data = table(raw, path)
    if not data:
        raise ConfigError(path, "mindestens ein Gerät konfigurieren")
    devices: dict[str, DeviceConfig] = {}
    for name, entry in data.items():
        item_path = f"{path}.{name}"
        item = table(entry, item_path)
        reject_unknown(
            item,
            {"vendor_id", "product_id", "name_contains", "profile", "backend"},
            item_path,
        )
        backend = choice(
            item.get("backend", "evdev"),
            f"{item_path}.backend",
            {"evdev", "midi"},
        )
        vendor = int_(require(item, "vendor_id", item_path), f"{item_path}.vendor_id")
        product = int_(item.get("product_id", 0), f"{item_path}.product_id")
        name_contains = item.get("name_contains")
        if name_contains is not None:
            name_contains = string(name_contains, f"{item_path}.name_contains")
        if not 0 <= vendor <= 0xFFFF:
            raise ConfigError(f"{item_path}.vendor_id", "muss zwischen 0 und 0xFFFF liegen")
        if not 0 <= product <= 0xFFFF:
            raise ConfigError(f"{item_path}.product_id", "muss zwischen 0 und 0xFFFF liegen")
        if vendor == 0 and not name_contains:
            raise ConfigError(
                f"{item_path}.vendor_id",
                "vendor_id 0 ist nur mit name_contains erlaubt",
            )
        profile = string(require(item, "profile", item_path), f"{item_path}.profile")
        if profile not in profiles:
            raise ConfigError(f"{item_path}.profile", f"unbekanntes Profil {profile!r}")
        devices[name] = DeviceConfig(
            name=name,
            profile=profile,
            vendor_id=vendor,
            product_id=product,
            name_contains=name_contains,
            backend=backend,
        )
    return devices
