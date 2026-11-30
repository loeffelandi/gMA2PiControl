"""``[mapping.encoder_acceleration]`` and ``[mapping.value_acceleration]``."""

from __future__ import annotations

from typing import Any

from ..errors import ConfigError
from .. import limits as lim
from ..fields import choice, float_, int_, reject_unknown, table
from .model import AccelerationSettings, ValueAccelerationSettings

_CURVES = {"none", "linear", "exponential", "exponentiell"}


def parse_acceleration(raw: Any) -> AccelerationSettings:
    if raw is None:
        return AccelerationSettings()
    path = "mapping.encoder_acceleration"
    data = table(raw, path)
    reject_unknown(data, {"curve", "window", "max_multiplier"}, path)
    curve = choice(data.get("curve", "none"), f"{path}.curve", _CURVES)
    window = float_(data.get("window", 0.10), f"{path}.window")
    if window <= 0:
        raise ConfigError(f"{path}.window", "muss größer 0 sein")
    maximum = float_(data.get("max_multiplier", 4.0), f"{path}.max_multiplier")
    if maximum < lim.ACCELERATION_MULTIPLIER_MIN:
        raise ConfigError(f"{path}.max_multiplier", "muss mindestens 1 sein")
    return AccelerationSettings(curve, window, maximum)


def parse_value_acceleration(raw: Any) -> ValueAccelerationSettings:
    defaults = ValueAccelerationSettings()
    if raw is None:
        return defaults
    path = "mapping.value_acceleration"
    data = table(raw, path)
    reject_unknown(
        data,
        {"curve", "window", "slow_rate", "fast_rate", "max_multiplier", "max_speed"},
        path,
    )
    curve = choice(data.get("curve", defaults.curve), f"{path}.curve", _CURVES)
    if curve == "exponentiell":
        curve = "exponential"
    window = float_(data.get("window", defaults.window), f"{path}.window")
    if window <= 0:
        raise ConfigError(f"{path}.window", "muss größer 0 sein")
    slow_rate = int_(data.get("slow_rate", defaults.slow_rate), f"{path}.slow_rate")
    if slow_rate < lim.VALUE_SLOW_RATE_MIN:
        raise ConfigError(f"{path}.slow_rate", "muss mindestens 1 sein")
    fast_rate = int_(data.get("fast_rate", defaults.fast_rate), f"{path}.fast_rate")
    if fast_rate <= slow_rate:
        raise ConfigError(f"{path}.fast_rate", "muss größer als slow_rate sein")
    maximum = float_(
        data.get("max_multiplier", defaults.max_multiplier), f"{path}.max_multiplier"
    )
    if maximum < lim.ACCELERATION_MULTIPLIER_MIN:
        raise ConfigError(f"{path}.max_multiplier", "muss mindestens 1 sein")
    speed = float_(data.get("max_speed", defaults.max_speed), f"{path}.max_speed")
    if speed <= 0:
        raise ConfigError(f"{path}.max_speed", "muss größer 0 sein")
    return ValueAccelerationSettings(
        curve, window, slow_rate, fast_rate, maximum, speed
    )
