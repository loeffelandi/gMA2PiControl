"""Turn a parsed grandMA2 MSC event into OSC addresses."""

from __future__ import annotations

from ..config.osc import OscOutMessage, OscOutSettings
from .msc import MscEvent, format_cue

_QLAB = {"go": "start", "stop": "stop", "resume": "resume"}
_CUE = {"go": "go", "stop": "stop", "go_off": "off"}


def osc_addresses(event: MscEvent, settings: OscOutSettings) -> tuple[str, ...]:
    """Addresses for one MSC event.  A mapped executor Go replaces the dialect."""

    return tuple(address for address, _args in osc_payloads(event, settings))


def osc_payloads(
    event: MscEvent, settings: OscOutSettings
) -> tuple[tuple[str, tuple[object, ...]], ...]:
    """OSC messages for one MSC event.  A fader carries one float, 0..1.

    ``addresses`` sends only Go on an executor that has a stored address.
    """

    if settings.mode == "addresses":
        if event.command != "go":
            return ()
        address = _mapped_go(event, settings.messages)
        return ((address, ()),) if address else ()
    if event.command == "set":
        if event.value is None or not event.exec or event.page is None:
            return ()
        return ((f"/exec/{event.exec}.{event.page}/fader", (float(event.value),)),)
    if event.command == "go":
        address = _mapped_go(event, settings.messages)
        if address:
            return ((address, ()),)
    return tuple((address, ()) for address in _dialect(event, settings))


def cue_token(cue: str) -> str:
    """``12.000`` becomes ``12``, ``37.200`` becomes ``37.2``."""

    text = format_cue(cue or "0")
    if "." not in text:
        return text
    return text.rstrip("0").rstrip(".")


def _mapped_go(event: MscEvent, messages: tuple[OscOutMessage, ...]) -> str:
    """OSC address for Go on a mapped executor, or empty when none matches."""

    if not event.exec or not event.page:
        return ""
    for message in messages:
        if message.exec == event.exec and message.page == event.page:
            return message.address
    return ""


def _dialect(event: MscEvent, settings: OscOutSettings) -> tuple[str, ...]:
    prefix = ""
    if settings.mode == "exec_page" and event.exec and event.page:
        prefix = f"/exec/{event.exec}.{event.page}"
    token = cue_token(event.cue)
    found: list[str] = []
    for name in settings.protocols:
        verb = _verb(name, event.command)
        if verb:
            found.append(f"{prefix}/cue/{token}/{verb}")
    return tuple(found)


def _verb(protocol: str, command: str) -> str:
    table = _QLAB if protocol == "qlab" else _CUE
    return table.get(command, "")
