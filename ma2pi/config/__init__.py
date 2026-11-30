"""Configuration schema, parsing and validation (facade).

The implementation is split by section; this module keeps every public name
importable from ``ma2pi.config``.  The package is a leaf in the import graph:
module level imports stay inside ``ma2pi.config``, ``ma2pi.hardkeys`` and
``ma2pi.palette`` (see ``tests/test_module_structure.py``).
"""

from __future__ import annotations

from .. import hardkeys
from ..palette import PALETTE, parse_color
from .app import AppConfig
from .connection import Ma2Settings, RateLimitSettings, ReconnectSettings
from .devices import DeviceConfig
from .errors import ConfigError
from .hardkey_codes import HardkeyCode
from .layouts import DeviceLayout, LayoutCell, LayoutRow
from .loader import DEFAULT_CONFIG_PATHS, find_config, load_config, parse_config
from .mapping import (
    AccelerationSettings,
    DeviceBankMapping,
    DeviceBankSettings,
    EncoderMapping,
    KeyMapping,
    MappingSettings,
    ModifierMapping,
    PlaybackMapping,
    PlaybackOverride,
    ResolutionSet,
    ResolutionSettings,
    ScreenModeSettings,
    ValueAccelerationSettings,
    effective_transport,
)
from .profiles import (
    BankProfile,
    ControlProfile,
    EncoderProfile,
    LedFeedbackProfile,
    MidiEncoderProfile,
    MidiValueProfile,
    ProfileConfig,
)
from .osc import OscMscSettings, OscRoute, OscSettings
from .services import (
    FeedbackSettings,
    LedSettings,
    LoggingSettings,
    McpSettings,
    MidiRemoteSettings,
    PowerSettings,
    ScreenHelperSettings,
    WebSettings,
)

__all__ = [
    "AccelerationSettings",
    "AppConfig",
    "BankProfile",
    "ConfigError",
    "ControlProfile",
    "DEFAULT_CONFIG_PATHS",
    "DeviceBankMapping",
    "DeviceBankSettings",
    "DeviceConfig",
    "DeviceLayout",
    "EncoderMapping",
    "EncoderProfile",
    "FeedbackSettings",
    "HardkeyCode",
    "KeyMapping",
    "LayoutCell",
    "LayoutRow",
    "LedFeedbackProfile",
    "LedSettings",
    "LoggingSettings",
    "Ma2Settings",
    "MappingSettings",
    "McpSettings",
    "MidiEncoderProfile",
    "MidiRemoteSettings",
    "MidiValueProfile",
    "ModifierMapping",
    "OscMscSettings",
    "OscRoute",
    "OscSettings",
    "PALETTE",
    "PlaybackMapping",
    "PlaybackOverride",
    "PowerSettings",
    "ProfileConfig",
    "RateLimitSettings",
    "ReconnectSettings",
    "ResolutionSet",
    "ResolutionSettings",
    "ScreenModeSettings",
    "ScreenHelperSettings",
    "ValueAccelerationSettings",
    "WebSettings",
    "effective_transport",
    "find_config",
    "hardkeys",
    "load_config",
    "parse_color",
    "parse_config",
]
