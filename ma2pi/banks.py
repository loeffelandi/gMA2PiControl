"""``BankState``: software banks of devices (ADR 0032).

A device that uses ``[mapping.device_banks.<device>] software_banks = true``
keeps two bank numbers:

* ``shown``: the bank the device itself is on (MIDI channel and notes it sends
  and the LED notes it accepts);
* ``active``: the bank the mapping layer works with (executor offset, overlays,
  ``event.bank``).

The daemon switches ``active`` itself (graph node ``bank.select``); the device
stays on ``shown``.  An input on another bank's channel with a note that bank
knows is a switch on the device itself and moves both numbers there.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Callable

from .events import InputEvent

if TYPE_CHECKING:  # pragma: no cover
    from .config import AppConfig

LOGGER = logging.getLogger("ma2pi.banks")

#: Where a change came from (shown in the activity log and the status snapshot).
SOURCE_GRAPH = "graph"
SOURCE_HARDWARE = "hardware"
SOURCE_RELOAD = "reload"
SOURCE_DEVICE = "device"


@dataclass(frozen=True, slots=True)
class BankChange:
    """One change of ``active`` and/or ``shown`` of a device."""

    device: str
    active: int
    shown: int
    previous_active: int
    previous_shown: int
    source: str

    @property
    def active_changed(self) -> bool:
        return self.active != self.previous_active

    @property
    def shown_changed(self) -> bool:
        return self.shown != self.previous_shown


Listener = Callable[[BankChange], None]


def bank_numbers(device: str, config: "AppConfig") -> tuple[int, ...]:
    """Numbers of the banks the profile of ``device`` defines (sorted)."""

    entry = config.devices.get(device)
    profile = config.profiles.get(entry.profile) if entry is not None else None
    if profile is None:
        return ()
    return tuple(sorted(bank.number for bank in profile.banks))


def uses_software(device: str, config: "AppConfig") -> bool:
    settings = config.mapping.device_banks.get(device)
    return settings is not None and settings.software_banks


def hardware_bank(device: str, config: "AppConfig") -> int | None:
    """The bank the device shows at start (``None`` without banks)."""

    banks = bank_numbers(device, config)
    if not banks:
        return None
    settings = config.mapping.device_banks.get(device)
    wanted = settings.hardware_bank if settings is not None else None
    return wanted if wanted in banks else banks[0]


class BankState:
    """Active and shown bank of every device with software banks."""

    def __init__(self, config: "AppConfig | None" = None) -> None:
        self._config: "AppConfig | None" = None
        self._state: dict[str, list[int]] = {}  # device -> [active, shown]
        self._listeners: list[Listener] = []
        if config is not None:
            self.set_config(config)

    # -- configuration ------------------------------------------------------

    def hardware_bank(self, device: str, config: "AppConfig | None" = None) -> int | None:
        config = config or self._config
        return hardware_bank(device, config) if config is not None else None

    @staticmethod
    def bank_numbers(device: str, config: "AppConfig") -> tuple[int, ...]:
        return bank_numbers(device, config)

    @staticmethod
    def uses_software(device: str, config: "AppConfig") -> bool:
        return uses_software(device, config)

    def set_config(self, config: "AppConfig") -> None:
        """Adopt ``config``: keep valid numbers, drop devices that left, notify changes."""

        self._config = config
        changes: list[BankChange] = []
        state: dict[str, list[int]] = {}
        for device in config.devices:
            if not self.uses_software(device, config):
                continue
            numbers = self.bank_numbers(device, config)
            hardware = self.hardware_bank(device, config)
            if hardware is None:
                continue
            old = self._state.get(device)
            if old is None:
                state[device] = [hardware, hardware]
                continue
            active = old[0] if old[0] in numbers else hardware
            shown = old[1] if old[1] in numbers else hardware
            state[device] = [active, shown]
            if (active, shown) != (old[0], old[1]):
                changes.append(
                    BankChange(device, active, shown, old[0], old[1], SOURCE_RELOAD)
                )
        self._state = state
        for change in changes:
            self._notify(change)

    # -- queries ------------------------------------------------------------

    def software(self, device: str) -> bool:
        return device in self._state

    def active(self, device: str) -> int | None:
        entry = self._state.get(device)
        return entry[0] if entry is not None else None

    def shown(self, device: str) -> int | None:
        entry = self._state.get(device)
        return entry[1] if entry is not None else None

    def devices(self) -> list[str]:
        return sorted(self._state)

    def snapshot(self) -> dict[str, dict[str, int]]:
        return {
            device: {"active": entry[0], "shown": entry[1]}
            for device, entry in sorted(self._state.items())
        }

    # -- listeners ----------------------------------------------------------

    def add_listener(self, listener: Listener) -> None:
        self._listeners.append(listener)

    def _notify(self, change: BankChange) -> None:
        LOGGER.info(
            "Bank %s: aktiv %d (angezeigt %d, %s)",
            change.device,
            change.active,
            change.shown,
            change.source,
        )
        for listener in list(self._listeners):
            try:
                listener(change)
            except Exception:  # a listener must not break the input path
                LOGGER.exception("Bank-Listener fehlgeschlagen")

    # -- changes ------------------------------------------------------------

    def set(self, device: str, bank: int, source: str = SOURCE_GRAPH) -> bool:
        """Make ``bank`` the active bank; ``False`` if nothing changed or it is invalid."""

        entry = self._state.get(device)
        if entry is None or self._config is None:
            return False
        if bank not in self.bank_numbers(device, self._config) or bank == entry[0]:
            return False
        previous = (entry[0], entry[1])
        entry[0] = bank
        self._notify(BankChange(device, bank, entry[1], previous[0], previous[1], source))
        return True

    def device_reopened(self, device: str) -> None:
        """The device was lost or reopened: it shows ``hardware_bank`` again, ``active`` stays."""

        entry = self._state.get(device)
        if entry is None:
            return
        hardware = self.hardware_bank(device)
        if hardware is None or entry[1] == hardware:
            return
        previous = (entry[0], entry[1])
        entry[1] = hardware
        self._notify(
            BankChange(device, entry[0], hardware, previous[0], previous[1], SOURCE_DEVICE)
        )

    def retag(self, event: InputEvent) -> InputEvent:
        """The event as the mapping layer sees it.

        ``event.bank`` arrives as the bank of the channel the device sent on.
        On the shown bank it becomes the active bank; on another bank (whose
        note the input already resolved) the device was switched by hand, so
        both numbers move there.
        """

        entry = self._state.get(event.device)
        if entry is None:
            return event
        if event.bank != entry[1]:
            previous = (entry[0], entry[1])
            entry[0] = entry[1] = event.bank
            self._notify(
                BankChange(
                    event.device, event.bank, event.bank, previous[0], previous[1], SOURCE_HARDWARE
                )
            )
        if event.bank == entry[0]:
            return event
        return replace(event, bank=entry[0])
