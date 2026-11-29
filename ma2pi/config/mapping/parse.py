"""``[mapping]``: orchestrates the section parsers in their validation order."""

from __future__ import annotations

from typing import Any, Mapping

from ..devices import DeviceConfig
from ..errors import ConfigError
from ..fields import choice, int_, reject_unknown, table
from ..profiles.model import ProfileConfig
from .bank_select import parse_bank_select
from .acceleration import parse_acceleration, parse_value_acceleration
from .context import MappingContext
from .device_banks import parse_device_banks
from .encoders import parse_encoders, parse_screen_encoders
from .keys import parse_keys
from .model import MappingSettings
from .modifiers import parse_modifiers
from .playbacks import parse_playbacks
from .resolution import parse_resolution
from .screen_mode import parse_screen_mode

_MAPPING_KEYS = {
    "modifiers",
    "keys",
    "encoders",
    "screen_encoders",
    "playbacks",
    "device_banks",
    "bank_select",
    "encoder_acceleration",
    "value_acceleration",
    "encoder_resolution",
    "screen_mode",
    "combined_executors",
    "topology_interval_ms",
}


def parse_mapping(
    raw: Any,
    profiles: Mapping[str, ProfileConfig],
    devices: Mapping[str, DeviceConfig] | None = None,
) -> MappingSettings:
    path = "mapping"
    data = table(raw, path)
    reject_unknown(data, _MAPPING_KEYS, path)
    context = MappingContext.from_profiles(profiles)

    modifiers = parse_modifiers(data, path, context.controls)
    keys = parse_keys(data.get("keys", {}), f"{path}.keys", context.controls)
    encoders = parse_encoders(
        data.get("encoders", []), f"{path}.encoders", context.encoder_ids
    )
    screen_encoders = parse_screen_encoders(data, path)
    acceleration = parse_acceleration(data.get("encoder_acceleration"))
    value_acceleration = parse_value_acceleration(data.get("value_acceleration"))
    resolution = parse_resolution(data.get("encoder_resolution"), modifiers)
    screen_mode = parse_screen_mode(data.get("screen_mode"))
    combined_executors = choice(
        data.get("combined_executors", "auto"),
        f"{path}.combined_executors",
        {"auto", "off"},
    )
    topology_interval_ms = int_(
        data.get("topology_interval_ms", 2000), f"{path}.topology_interval_ms"
    )
    if not 500 <= topology_interval_ms <= 10000:
        raise ConfigError(
            f"{path}.topology_interval_ms", "muss zwischen 500 und 10000 liegen"
        )
    playbacks = parse_playbacks(data, path, context)
    device_banks = parse_device_banks(
        data, path, profiles, devices, context, playbacks
    )

    bank_select = parse_bank_select(
        data, path, context.controls, modifiers, profiles, devices, device_banks
    )

    return MappingSettings(
        modifiers=modifiers,
        keys=keys,
        encoders=tuple(encoders.values()),
        screen_encoders=screen_encoders,
        playbacks=playbacks,
        device_banks=device_banks,
        bank_select=bank_select,
        acceleration=acceleration,
        value_acceleration=value_acceleration,
        resolution=resolution,
        screen_mode=screen_mode,
        combined_executors=combined_executors,
        topology_interval_ms=topology_interval_ms,
    )
