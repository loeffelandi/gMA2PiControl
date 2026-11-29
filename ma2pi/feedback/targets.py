"""Which executors drive which LEDs, and the request blocks to poll."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Mapping

from ..banks import hardware_bank, uses_software
from .snapshot import PlaybackSnapshot

if TYPE_CHECKING:  # pragma: no cover - typing only
    from ..config import AppConfig


@dataclass(frozen=True, slots=True)
class LedTarget:
    control: str
    device: str
    note: int
    page: int | str
    executor: int
    channel: int = 1


@dataclass(frozen=True, slots=True)
class RequestBlock:
    page: int | str
    start: int
    count: int
    items_type: int
    view: int


def _block_key(page: int | str, executor: int) -> tuple[int | str, int]:
    return (page, 100 if executor > 100 else 0)


def response_page(page: int | str) -> int:
    """Return the ``iPage`` the console answers a request for ``page`` with.

    Measured on onPC 3.9: ``pageIndex N - 1`` (page ``N``) is answered with
    ``iPage = N``; ``pageIndex = -1`` ("current") returns the data of the active
    master page with the placeholder ``iPage = 0``.  The two ranges are disjoint,
    so one comparison separates the answers of "current" and fixed pages.
    """

    return 0 if page == "current" else int(page)


def _belongs_to_block(snapshot: PlaybackSnapshot, block: RequestBlock) -> bool:
    """Check that a response answers the given request block."""

    if snapshot.page != response_page(block.page):
        return False
    if snapshot.items_type and snapshot.items_type != block.items_type:
        return False
    expected = range(block.start + 1, block.start + block.count + 1)
    present = snapshot.executors or snapshot.seen_executors
    return any(executor in present for executor in expected)


def _default_bank_size(config: "AppConfig", device_name: str) -> int:
    settings = config.mapping.device_banks.get(device_name)
    if settings is not None and settings.bank_size is not None:
        return settings.bank_size
    device = config.devices.get(device_name)
    if device is None:
        return 1
    profile = config.profiles[device.profile]
    kinds = profile.control_kinds
    faders = sum(1 for kind in kinds.values() if kind == "fader")
    if faders:
        return faders
    buttons = sum(1 for kind in kinds.values() if kind == "button")
    return max(1, buttons)


def resolve_playback_target(
    config: "AppConfig", device_name: str, bank_num: int, control: str
) -> tuple[int | str, int, str] | None:
    """Return ``(page, executor, kind)`` of a control in one bank, if it has one."""

    settings = config.mapping.device_banks.get(device_name)
    layer = settings.banks.get(bank_num) if settings is not None else None
    if layer is not None and control in layer.keys:
        return None
    base = config.mapping.playbacks.get(control)
    override = layer.playbacks.get(control) if layer is not None else None
    if base is None and override is None:
        return None
    kind = (
        override.kind
        if override is not None and override.kind is not None
        else (base.kind if base is not None else "button")
    )
    page = (
        override.page
        if override is not None and override.page is not None
        else (base.page if base is not None else None)
    )
    executor = (
        override.executor
        if override is not None and override.executor is not None
        else (base.executor if base is not None else None)
    )
    if page is None or executor is None:
        return None
    if (
        settings is not None
        and bank_num > 1
        and (override is None or override.executor is None)
        and (layer is None or layer.ma_page is None)
    ):
        executor += (bank_num - 1) * _default_bank_size(config, device_name)
    return page, executor, kind


def _resolve_playback_for_bank(
    config: "AppConfig", device_name: str, bank_num: int, control: str
) -> tuple[int | str, int] | None:
    resolved = resolve_playback_target(config, device_name, bank_num, control)
    if resolved is None or resolved[2] != "button":
        return None
    return resolved[0], resolved[1]


def led_notes_by_bank(profile: Any) -> dict[int, frozenset[int] | None]:
    """LED notes per bank channel, or ``None`` per channel when unrestricted.

    ``led_notes`` names the notes of the first bank.  A device that switches
    bank also switches the note layout, so the same physical buttons carry other
    notes in other banks; the LED-capable *controls* are therefore taken from
    the first bank and each bank lists the notes of those controls.
    """

    feedback = profile.led_feedback
    banks = list(profile.banks)
    if not banks:
        if feedback is None or feedback.notes is None:
            return {1: None}
        return {1: frozenset(feedback.notes) & frozenset(profile.notes)}
    if feedback is None or feedback.notes is None:
        return {bank.channel: None for bank in banks}
    reference = banks[0].notes
    controls = {
        reference[note] for note in feedback.notes if note in reference
    }
    return {
        bank.channel: frozenset(
            note for note, control in bank.notes.items() if control in controls
        )
        for bank in banks
    }


def software_bank_pair(config: "AppConfig", banks: Any, device: str) -> tuple[int, int] | None:
    """``(shown, active)`` of a device with software banks, else ``None``.

    Without a ``BankState`` (config checks) both are the ``hardware_bank``.
    """

    if not uses_software(device, config):
        return None
    if banks is not None and banks.software(device):
        return banks.shown(device), banks.active(device)
    start = hardware_bank(device, config)
    return None if start is None else (start, start)


def build_feedback_targets(
    config: "AppConfig", banks: Any = None
) -> tuple[list[LedTarget], dict[tuple[int | str, int], RequestBlock]]:
    """Collect LED-capable button targets (including banked channels/offsets).

    A device with software banks only gets the LEDs of the bank it shows: the
    notes and channel of the shown bank, the executors of the active one.
    ``banks`` is the ``BankState`` (``None`` = both at ``hardware_bank``).
    """

    targets: list[LedTarget] = []
    seen_leds: set[tuple[str, int, int]] = set()
    ranges: dict[tuple[int | str, int], list[int]] = {}

    for name, device in config.devices.items():
        if device.backend != "midi":
            continue
        profile = config.profiles[device.profile]
        feedback = profile.led_feedback
        if feedback is None or not feedback.enabled:
            continue
        by_bank = led_notes_by_bank(profile)

        pair = software_bank_pair(config, banks, name)
        if profile.banks:
            for bank in profile.banks:
                if pair is not None and bank.number != pair[0]:
                    continue
                allowed = by_bank[bank.channel]
                for note, control in bank.notes.items():
                    if allowed is not None and note not in allowed:
                        continue
                    led_id = (name, bank.channel, note)
                    if led_id in seen_leds:
                        continue
                    resolved = _resolve_playback_for_bank(
                        config, name, pair[1] if pair is not None else bank.number, control
                    )
                    if resolved is None:
                        continue
                    seen_leds.add(led_id)
                    page, executor = resolved
                    targets.append(
                        LedTarget(
                            control,
                            name,
                            note,
                            page,
                            executor,
                            channel=bank.channel,
                        )
                    )
                    ranges.setdefault(_block_key(page, executor), []).append(
                        executor
                    )
        else:
            allowed = by_bank[1]
            for note, control in profile.notes.items():
                if allowed is not None and note not in allowed:
                    continue
                led_id = (name, 1, note)
                if led_id in seen_leds:
                    continue
                resolved = _resolve_playback_for_bank(config, name, 1, control)
                if resolved is None:
                    continue
                seen_leds.add(led_id)
                page, executor = resolved
                targets.append(
                    LedTarget(control, name, note, page, executor, channel=1)
                )
                ranges.setdefault(_block_key(page, executor), []).append(
                    executor
                )

    return targets, blocks_from_ranges(ranges)


@dataclass(frozen=True, slots=True)
class DarkLed:
    """An LED-capable note without a playback target; it is kept off."""

    device: str
    note: int
    channel: int = 1


def led_owned_notes(config: "AppConfig") -> set[tuple[str, int]]:
    """``(device, note)`` pairs whose LED a fixed ``[led]`` function drives."""

    led = config.led
    if not led.enabled:
        return set()
    device = led.device
    if device is None:
        midi_devices = [
            name for name, item in config.devices.items() if item.backend == "midi"
        ]
        if len(midi_devices) != 1:
            return set()
        device = midi_devices[0]
    return {(device, led.note), (device, led.fine_note), (device, led.nipple_note)}


def build_dark_leds(
    config: "AppConfig", targets: list[LedTarget], banks: Any = None
) -> list[DarkLed]:
    """LED notes (from ``led_notes``) of a bank that resolve to no button target.

    Without ``led_notes`` only notes with a target count as LED-capable, so
    such profiles have no dark LEDs.
    """

    lit = {(target.device, target.channel, target.note) for target in targets}
    owned = led_owned_notes(config)
    result: list[DarkLed] = []
    for name, device in config.devices.items():
        if device.backend != "midi":
            continue
        profile = config.profiles[device.profile]
        feedback = profile.led_feedback
        if feedback is None or not feedback.enabled or feedback.notes is None:
            continue
        by_bank = led_notes_by_bank(profile)
        pair = software_bank_pair(config, banks, name)
        channels = [
            (bank.channel, bank.notes)
            for bank in profile.banks
            if pair is None or bank.number == pair[0]
        ] or [(1, profile.notes)]
        seen: set[tuple[int, int]] = set()
        for channel, notes in channels:
            for note in sorted(by_bank[channel] or ()):
                if (
                    note not in notes
                    or (channel, note) in seen
                    or (name, channel, note) in lit
                    or (name, note) in owned
                ):
                    continue
                seen.add((channel, note))
                result.append(DarkLed(name, note, channel))
    return result


def blocks_from_ranges(
    ranges: Mapping[tuple[int | str, int], list[int]],
) -> dict[tuple[int | str, int], RequestBlock]:
    """Cut executor numbers per ``(page, region)`` into 5-aligned request blocks."""

    blocks: dict[tuple[int | str, int], RequestBlock] = {}
    for key, executors in ranges.items():
        page, boundary = key
        lowest = min(executors) - 1
        highest = max(executors) - 1
        start = (lowest // 5) * 5
        count = (highest // 5) * 5 - start + 5
        items_type = 3 if boundary else 2
        blocks[key] = RequestBlock(page, start, count, items_type, items_type)
    return blocks
