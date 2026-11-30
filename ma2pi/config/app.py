from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping

from .. import hardkeys
from . import limits as lim
from .connection import Ma2Settings, RateLimitSettings, ReconnectSettings
from .devices import DeviceConfig
from .errors import ConfigError
from .graphs import GraphConfig, GraphSettings
from .hardkey_codes import HardkeyCode
from .layouts import DeviceLayout
from .mapping.model import MappingSettings
from .profiles.model import ProfileConfig
from .osc import OscSettings
from .services import FeedbackSettings, LedSettings, LoggingSettings, McpSettings, MidiRemoteSettings, PowerSettings, ScreenHelperSettings, WebSettings


@dataclass(frozen=True, slots=True)
class AppConfig:
    schema_version: int
    ma2: Ma2Settings
    devices: Mapping[str, DeviceConfig]
    profiles: Mapping[str, ProfileConfig]
    mapping: MappingSettings
    hardkeys: Mapping[str, HardkeyCode] = field(default_factory=dict)
    layouts: Mapping[str, DeviceLayout] = field(default_factory=dict)
    reconnect: ReconnectSettings = field(default_factory=ReconnectSettings)
    rate_limit: RateLimitSettings = field(default_factory=RateLimitSettings)
    logging: LoggingSettings = field(default_factory=LoggingSettings)
    web: WebSettings = field(default_factory=WebSettings)
    led: LedSettings = field(default_factory=LedSettings)
    feedback: FeedbackSettings = field(default_factory=FeedbackSettings)
    screen_helper: ScreenHelperSettings = field(default_factory=ScreenHelperSettings)
    midi_remote: MidiRemoteSettings = field(default_factory=MidiRemoteSettings)
    power: PowerSettings = field(default_factory=PowerSettings)
    mcp: McpSettings = field(default_factory=McpSettings)
    osc: OscSettings = field(default_factory=OscSettings)
    graph: GraphSettings = field(default_factory=GraphSettings)
    graphs: Mapping[str, GraphConfig] = field(default_factory=dict)
    source_path: str = ""
    # Not serialised: where the profiles come from (``profiles_dir`` and file per profile).
    profiles_dir: str | None = None
    profile_files: Mapping[str, str] = field(default_factory=dict)

    def profile_for_device(self, name: str) -> ProfileConfig:
        return self.profiles[self.devices[name].profile]

    def layout_for_device(self, name: str) -> DeviceLayout | None:
        device = self.devices.get(name)
        if device is None:
            return None
        return self.layouts.get(device.profile)

    @property
    def mapped_controls(self) -> set[str]:
        controls: set[str] = set()
        for profile in self.profiles.values():
            controls.update(profile.control_names)
        return controls

    def logical_to_hardkey(self, control: str) -> str | None:
        entry = self.mapping.keys.get(control)
        if entry is None or entry.hardkey is None:
            return None
        return hardkeys.resolve(entry.hardkey)

    @property
    def uses_builtin_standard(self) -> bool:
        """True while ``standard`` is active and no stored graph replaces it."""

        return (
            self.graph.active == lim.GRAPH_STANDARD_ID
            and lim.GRAPH_STANDARD_ID not in self.graphs
        )


def check_power_controls(config: AppConfig) -> None:
    """An explicit ``[power]`` chord must only use controls some profile has."""

    power = config.power
    if not power.combo:
        return
    known = config.mapped_controls
    for index, control in enumerate(power.hold_controls):
        if control not in known:
            raise ConfigError(
                f"power.hold_controls[{index}]",
                f"unbekanntes Control {control!r} (in keinem Profil vorhanden)",
            )
    if power.confirm_control not in known:
        raise ConfigError(
            "power.confirm_control",
            f"unbekanntes Control {power.confirm_control!r} (in keinem Profil vorhanden)",
        )


def check_playback_transports(config: AppConfig) -> None:
    """``transport = "midi"`` needs an enabled ``[midi_remote]`` and a button."""

    mapping = config.mapping
    enabled = config.midi_remote.enabled
    entries: list[tuple[str, str, str | None]] = []
    for control, base in mapping.playbacks.items():
        entries.append((f"mapping.playbacks.{control}", base.kind, base.transport))
    for device, settings in mapping.device_banks.items():
        for number, layer in settings.banks.items():
            for control, override in layer.playbacks.items():
                base = mapping.playbacks.get(control)
                kind = override.kind or (base.kind if base is not None else "button")
                transport = override.transport
                if transport is None and base is not None:
                    transport = base.transport
                entries.append(
                    (
                        f"mapping.device_banks.{device}.{number}.playbacks.{control}",
                        kind,
                        transport,
                    )
                )
    for item_path, kind, transport in entries:
        if transport != "midi":
            continue
        if not enabled:
            raise ConfigError(
                f"{item_path}.transport",
                'transport = "midi" braucht [midi_remote] enabled = true',
            )
        if kind != "button":
            raise ConfigError(
                f"{item_path}.transport", 'transport = "midi" nur bei kind = "button"'
            )
