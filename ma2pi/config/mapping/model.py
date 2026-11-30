from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping


@dataclass(frozen=True, slots=True)
class ValueAccelerationSettings:
    curve: str = "linear"
    window: float = 0.12
    slow_rate: int = 2
    fast_rate: int = 10
    max_multiplier: float = 8.0
    max_speed: float = 2.0


@dataclass(frozen=True, slots=True)
class ModifierMapping:
    hardkey: str | None = None
    local: bool = False


@dataclass(frozen=True, slots=True)
class KeyMapping:
    hardkey: str | None = None
    command: str | None = None
    screen_mode: bool = False
    encoder_press: int | None = None
    screen: int | None = None


@dataclass(frozen=True, slots=True)
class EncoderMapping:
    id: int
    slot: int | None = None
    attribute: str | None = None


@dataclass(frozen=True, slots=True)
class PlaybackMapping:
    page: int | str
    executor: int
    kind: str = "button"
    button: int = 1
    accelerated: bool = False
    #: ``None`` picks the default: ``midi`` for buttons with an enabled
    #: ``[midi_remote]``, otherwise ``web``.
    transport: str | None = None


@dataclass(frozen=True, slots=True)
class PlaybackOverride:
    """Partial playback target used by a bank layer."""

    page: int | str | None = None
    executor: int | None = None
    kind: str | None = None
    button: int | None = None
    accelerated: bool | None = None
    transport: str | None = None


@dataclass(frozen=True, slots=True)
class AccelerationSettings:
    curve: str = "none"
    window: float = 0.10
    max_multiplier: float = 4.0


@dataclass(frozen=True, slots=True)
class ResolutionSet:
    normal: float = 1.0
    fine: float = 0.1
    ultra: float = 0.01


@dataclass(frozen=True, slots=True)
class ResolutionSettings:
    wheel: ResolutionSet = field(default_factory=ResolutionSet)
    attribute: ResolutionSet = field(default_factory=ResolutionSet)
    fine_modifier: str = "fine"
    ultra_modifier: str = "ultra"
    cycle_modifier: str = ""


@dataclass(frozen=True, slots=True)
class DeviceBankMapping:
    """Bank specific overrides for keys, encoders and playbacks."""

    ma_page: int | None = None
    keys: Mapping[str, KeyMapping] = field(default_factory=dict)
    encoders: Mapping[int, EncoderMapping] = field(default_factory=dict)
    playbacks: Mapping[str, PlaybackOverride] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class DeviceBankSettings:
    bank_size: int | None = None
    banks: Mapping[int, DeviceBankMapping] = field(default_factory=dict)
    #: ``True``: the daemon switches banks itself (``BankState``); the
    #: device stays on ``hardware_bank``.
    software_banks: bool = False
    #: Bank the device itself shows at start; ``None`` = first profile bank.
    hardware_bank: int | None = None


@dataclass(frozen=True, slots=True)
class BankSelectAssign:
    """One ``[[mapping.bank_select.assign]]`` row."""

    control: str
    device: str
    bank: int


@dataclass(frozen=True, slots=True)
class BankSelectSettings:
    """``[mapping.bank_select]``: keys that switch a device's software bank."""

    #: Control from ``[mapping.modifiers]`` that must be held, or ``""``.
    modifier: str = ""
    assign: tuple[BankSelectAssign, ...] = ()


@dataclass(frozen=True, slots=True)
class ScreenModeSettings:
    """``[mapping.screen_mode]``: how the screen encoders are reached."""

    #: ``auto`` | control name | ``none``: held to address the screen encoders.
    momentary: str = "auto"


@dataclass(frozen=True, slots=True)
class MappingSettings:
    modifiers: Mapping[str, ModifierMapping] = field(default_factory=dict)
    keys: Mapping[str, KeyMapping] = field(default_factory=dict)
    encoders: tuple[EncoderMapping, ...] = ()
    screen_encoders: Mapping[int, int] = field(default_factory=dict)
    playbacks: Mapping[str, PlaybackMapping] = field(default_factory=dict)
    device_banks: Mapping[str, DeviceBankSettings] = field(default_factory=dict)
    bank_select: BankSelectSettings = field(default_factory=BankSelectSettings)
    acceleration: AccelerationSettings = field(default_factory=AccelerationSettings)
    value_acceleration: ValueAccelerationSettings = field(
        default_factory=ValueAccelerationSettings
    )
    resolution: ResolutionSettings = field(default_factory=ResolutionSettings)
    screen_mode: ScreenModeSettings = field(default_factory=ScreenModeSettings)
    #: ``auto`` reads wide (combined) executors from the console and resolves
    #: covered slots; ``off`` sends every target unchanged.
    combined_executors: str = "auto"
    #: Poll gap for the executor topology while LED feedback is off.
    topology_interval_ms: int = 2000
