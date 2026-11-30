"""grandMA2 Ethernet MSC packet builder (UDP Unicast payload)."""

from __future__ import annotations

import struct
from dataclasses import dataclass

HEADER = b"GMA\x00MSC\x00"
DEVICE_ALL = 0x7F
FORMAT_ALL = 0x7F

COMMAND_GO = 0x01
COMMAND_STOP = 0x02
COMMAND_RESUME = 0x03
COMMAND_TIMED_GO = 0x04
COMMAND_SET = 0x06
COMMAND_FIRE = 0x07
COMMAND_GO_OFF = 0x0B

_COMMAND_BYTES = {
    "go": COMMAND_GO,
    "stop": COMMAND_STOP,
    "resume": COMMAND_RESUME,
    "timed_go": COMMAND_TIMED_GO,
    "set": COMMAND_SET,
    "fire": COMMAND_FIRE,
    "go_off": COMMAND_GO_OFF,
}


@dataclass(frozen=True, slots=True)
class MscTarget:
    """Optional executor/page for Exec.Page mode."""

    cue: str = ""
    page: str | None = None
    exec: str | None = None


def format_cue(cue: str | float | int) -> str:
    """Cue number with three decimal places (``21.5`` → ``21.500``)."""

    text = str(cue).strip()
    if not text:
        text = "0"
    try:
        value = float(text)
    except ValueError:
        return text
    return f"{value:.3f}"


def cue_bytes(cue: str | float | int) -> bytes:
    text = format_cue(cue)
    try:
        return text.encode("ascii")
    except UnicodeEncodeError as exc:
        raise ValueError(f"Cue enthält kein ASCII: {cue!r}") from exc


def exec_page_bytes(*, exec: str | int, page: str | int) -> bytes:
    """``<exec>.<page>`` as ASCII (period separator, hex 2E)."""

    return f"{int(exec)}.{int(page)}".encode("ascii")


def device_byte(send: str = "all", device: int = 0, group: int = 1) -> int:
    """Device ID for ``send``: All ``7F``, device ``n``, or group ``0x6F + n``."""

    if send == "device":
        return device
    if send == "group":
        return 0x6F + group
    return DEVICE_ALL


def accepts_device(actual: int, *, device: int, group: int) -> bool:
    """True for All, this device, or this group.  Same bytes as :func:`device_byte`."""

    return actual in {
        DEVICE_ALL,
        device_byte("device", device, group),
        device_byte("group", device, group),
    }


def build_sysex(command: str, *, data: bytes = b"", device: int = DEVICE_ALL) -> bytes:
    """Raw MSC SysEx ``F0 7F <device> 02 7F <cmd> <data> F7``."""

    if command not in _COMMAND_BYTES:
        raise ValueError(f"unbekanntes MSC-Kommando {command!r}")
    return bytes(
        (
            0xF0,
            0x7F,
            device & 0xFF,
            0x02,
            FORMAT_ALL,
            _COMMAND_BYTES[command],
        )
    ) + data + bytes((0xF7,))


def wrap_ethernet(sysex: bytes) -> bytes:
    """``GMA\\0MSC\\0`` + little-endian total length + SysEx."""

    total = 12 + len(sysex)
    return HEADER + struct.pack("<I", total) + sysex


def build_packet(command: str, *, data: bytes = b"", device: int = DEVICE_ALL) -> bytes:
    return wrap_ethernet(build_sysex(command, data=data, device=device))


def go_packet(
    cue: str | float | int,
    *,
    exec: str | int | None = None,
    page: str | int | None = None,
    device: int = DEVICE_ALL,
) -> bytes:
    data = cue_bytes(cue)
    if exec is not None and page is not None:
        data = data + b"\x00" + exec_page_bytes(exec=exec, page=page)
    return build_packet("go", data=data, device=device)


def stop_packet(
    *,
    exec: str | int | None = None,
    page: str | int | None = None,
    cue: str | float | int = "0",
    device: int = DEVICE_ALL,
) -> bytes:
    if exec is None or page is None:
        return build_packet("stop", device=device)
    data = cue_bytes(cue) + b"\x00" + exec_page_bytes(exec=exec, page=page)
    return build_packet("stop", data=data, device=device)


def resume_packet(
    *,
    exec: str | int | None = None,
    page: str | int | None = None,
    cue: str | float | int = "0",
    device: int = DEVICE_ALL,
) -> bytes:
    if exec is None or page is None:
        return build_packet("resume", device=device)
    data = cue_bytes(cue) + b"\x00" + exec_page_bytes(exec=exec, page=page)
    return build_packet("resume", data=data, device=device)


def timed_go_packet(
    cue: str | float | int,
    *,
    hours: int = 0,
    minutes: int = 0,
    seconds: int = 0,
    frames: int = 0,
    fraction: int = 0,
    exec: str | int | None = None,
    page: str | int | None = None,
    device: int = DEVICE_ALL,
) -> bytes:
    time = bytes((hours & 0xFF, minutes & 0xFF, seconds & 0xFF, frames & 0xFF, fraction & 0xFF))
    data = time + cue_bytes(cue)
    if exec is not None and page is not None:
        data = data + b"\x00" + exec_page_bytes(exec=exec, page=page)
    return build_packet("timed_go", data=data, device=device)


def set_packet(
    *,
    fader: int,
    page: int,
    value: float,
    hours: int = 0,
    minutes: int = 0,
    seconds: int = 0,
    frames: int = 0,
    fraction: int = 0,
    with_time: bool = False,
    device: int = DEVICE_ALL,
) -> bytes:
    """Fader position 0..100 percent → fine/coarse as in the MA manual."""

    scaled = max(0.0, min(100.0, float(value))) * 1.28
    coarse = int(scaled)
    fine = int(round((scaled - coarse) * 128))
    fine = max(0, min(127, fine))
    coarse = max(0, min(127, coarse))
    data = bytes((max(0, fader - 1) & 0x7F, page & 0x7F, fine, coarse))
    if with_time:
        data = data + bytes(
            (hours & 0xFF, minutes & 0xFF, seconds & 0xFF, frames & 0xFF, fraction & 0xFF)
        )
    return build_packet("set", data=data, device=device)


def fire_packet(macro: int, *, device: int = DEVICE_ALL) -> bytes:
    return build_packet("fire", data=bytes((macro & 0xFF,)), device=device)


def go_off_packet(
    *,
    exec: str | int | None = None,
    page: str | int | None = None,
    cue: str | float | int = "0",
    device: int = DEVICE_ALL,
) -> bytes:
    data = cue_bytes(cue)
    if exec is not None and page is not None:
        data = data + b"\x00" + exec_page_bytes(exec=exec, page=page)
    return build_packet("go_off", data=data, device=device)


def packet_for(
    command: str,
    *,
    cue: str = "",
    page: str = "",
    exec: str = "",
    time: str = "",
    fader: str = "",
    value: str = "",
    macro: str = "",
    send: str = "all",
    device: int = 0,
    group: int = 1,
) -> bytes:
    """Build from resolved route field strings.

    ``exec`` may be ``5.1`` when the address carried Exec.Page as one segment
    and ``page`` is empty.  That becomes executor 5, page 1.
    """

    exec_i, page_i = _resolve_exec_page(exec, page)
    target = device_byte(send, device, group)
    if command == "go":
        return go_packet(cue or "0", exec=exec_i, page=page_i, device=target)
    if command == "stop":
        return stop_packet(exec=exec_i, page=page_i, cue=cue or "0", device=target)
    if command == "resume":
        return resume_packet(exec=exec_i, page=page_i, cue=cue or "0", device=target)
    if command == "timed_go":
        h, m, s = _parse_time(time)
        return timed_go_packet(
            cue or "0", hours=h, minutes=m, seconds=s, exec=exec_i, page=page_i, device=target
        )
    if command == "set":
        return set_packet(
            fader=int(fader or "1"),
            page=page_i or 1,
            value=float(value or "0"),
            device=target,
        )
    if command == "fire":
        return fire_packet(int(macro or "1"), device=target)
    if command == "go_off":
        return go_off_packet(exec=exec_i, page=page_i, cue=cue or "0", device=target)
    raise ValueError(f"unbekanntes MSC-Kommando {command!r}")


def _resolve_exec_page(exec: str, page: str) -> tuple[int | None, int | None]:
    exec = exec.strip()
    page = page.strip()
    if not page and exec.count(".") == 1:
        exec, page = (part.strip() for part in exec.split(".", 1))
    if not exec and not page:
        return None, None
    if not exec or not page:
        raise ValueError("Exec.Page braucht Executor und Seite")
    return int(exec), int(page)


@dataclass(frozen=True, slots=True)
class MscEvent:
    """One MSC command the output can turn into OSC.  Timed Go and Fire are absent."""

    command: str
    cue: str
    exec: str | None = None
    page: str | None = None
    device: int = DEVICE_ALL
    value: float | None = None


_COMMAND_NAMES = {value: name for name, value in _COMMAND_BYTES.items()}
_TRANSLATED = frozenset({"go", "stop", "resume", "go_off"})


def parse_ethernet(packet: bytes) -> MscEvent | None:
    """Read one grandMA2 Ethernet MSC datagram.

    Returns None for a damaged datagram and for Timed Go and Fire.  Set becomes
    a fader event: executor and page, plus ``value`` in the range 0..1.
    """

    sysex = _sysex(packet)
    if sysex is None or len(sysex) < 7:
        return None
    command = _COMMAND_NAMES.get(sysex[5])
    if command == "set":
        return _set_event(sysex)
    if command not in _TRANSLATED:
        return None
    try:
        cue, exec_, page = _cue_and_exec(sysex[6:-1])
    except UnicodeDecodeError:
        return None
    return MscEvent(command=command, cue=cue, exec=exec_, page=page, device=sysex[2])


def _set_event(sysex: bytes) -> MscEvent | None:
    """Fader index is 0-based in the packet; the page byte is already 1-based."""

    data = sysex[6:-1]
    if len(data) < 4:
        return None
    return MscEvent(
        command="set",
        cue="",
        exec=str(int(data[0]) + 1),
        page=str(int(data[1])),
        device=sysex[2],
        value=_fader_unit(data[2] & 0x7F, data[3] & 0x7F),
    )


def _fader_unit(fine: int, coarse: int) -> float:
    """Inverse of the grandMA2 1.28 scale.  ``7F 7F`` is 100 %."""

    span = 127 + (127 / 128)
    return max(0.0, min(1.0, (coarse + fine / 128) / span))


def _sysex(packet: bytes) -> bytes | None:
    if len(packet) < 19 or not packet.startswith(HEADER):
        return None
    (total,) = struct.unpack("<I", packet[8:12])
    if total != len(packet):
        return None
    sysex = packet[12:]
    if sysex[0] != 0xF0 or sysex[-1] != 0xF7 or sysex[1] != 0x7F or sysex[3] != 0x02:
        return None
    return sysex


def _cue_and_exec(data: bytes) -> tuple[str, str | None, str | None]:
    if b"\x00" in data:
        cue_raw, rest = data.split(b"\x00", 1)
    else:
        cue_raw, rest = data, b""
    cue = cue_raw.decode("ascii")
    text = rest.decode("ascii").strip()
    if text.count(".") != 1:
        return cue, None, None
    exec_, page = text.split(".", 1)
    if not exec_.isdigit() or not page.isdigit():
        return cue, None, None
    return cue, str(int(exec_)), str(int(page))


def _parse_time(text: str) -> tuple[int, int, int]:
    """Accept ``SS``, ``MM:SS`` or ``HH:MM:SS``; empty is zero."""

    text = text.strip()
    if not text:
        return 0, 0, 0
    parts = [int(p) for p in text.split(":")]
    if len(parts) == 1:
        return 0, 0, parts[0]
    if len(parts) == 2:
        return 0, parts[0], parts[1]
    if len(parts) == 3:
        return parts[0], parts[1], parts[2]
    raise ValueError(f"ungültige Zeit {text!r}")
