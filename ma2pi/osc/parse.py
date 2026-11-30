"""OSC 1.0 datagram parsing without network I/O."""

from __future__ import annotations

import struct
from dataclasses import dataclass
from typing import Any


class OscParseError(ValueError):
    """Datagram is not a valid OSC 1.0 packet."""


@dataclass(frozen=True, slots=True)
class OscMessage:
    address: str
    args: tuple[Any, ...] = ()


def parse_packet(data: bytes) -> list[OscMessage]:
    """Parse one datagram into messages.  Bundles expand in order."""

    if not data:
        raise OscParseError("leeres Datagramm")
    if data.startswith(b"#bundle\x00"):
        return _parse_bundle(data)
    return [_parse_message(data)]


def _parse_bundle(data: bytes) -> list[OscMessage]:
    if len(data) < 16:
        raise OscParseError("Bundle zu kurz")
    offset = 16  # "#bundle\0" + 8-byte timetag
    messages: list[OscMessage] = []
    while offset < len(data):
        if offset + 4 > len(data):
            raise OscParseError("Bundle-Elementlänge unvollständig")
        (size,) = struct.unpack(">i", data[offset : offset + 4])
        offset += 4
        if size < 0 or offset + size > len(data):
            raise OscParseError("Bundle-Elementlänge ungültig")
        element = data[offset : offset + size]
        offset += size
        if element.startswith(b"#bundle\x00"):
            messages.extend(_parse_bundle(element))
        else:
            messages.append(_parse_message(element))
    return messages


def _parse_message(data: bytes) -> OscMessage:
    address, offset = _read_string(data, 0)
    if not address.startswith("/"):
        raise OscParseError(f"Adresse muss mit / beginnen: {address!r}")
    if offset >= len(data):
        return OscMessage(address)
    tags, offset = _read_string(data, offset)
    if not tags.startswith(","):
        raise OscParseError("Typ-Tags fehlen")
    args: list[Any] = []
    for tag in tags[1:]:
        value, offset = _read_arg(tag, data, offset)
        args.append(value)
    return OscMessage(address, tuple(args))


def _read_arg(tag: str, data: bytes, offset: int) -> tuple[Any, int]:
    if tag == "i":
        if offset + 4 > len(data):
            raise OscParseError("int32 unvollständig")
        (value,) = struct.unpack(">i", data[offset : offset + 4])
        return value, offset + 4
    if tag == "f":
        if offset + 4 > len(data):
            raise OscParseError("float32 unvollständig")
        (value,) = struct.unpack(">f", data[offset : offset + 4])
        return value, offset + 4
    if tag == "s":
        return _read_string(data, offset)
    if tag == "b":
        return _read_blob(data, offset)
    if tag == "T":
        return True, offset
    if tag == "F":
        return False, offset
    if tag == "N":
        return None, offset
    raise OscParseError(f"unbekannter Typ-Tag {tag!r}")


def _align4(offset: int) -> int:
    return offset + ((4 - (offset % 4)) % 4)


def _read_string(data: bytes, offset: int) -> tuple[str, int]:
    end = data.find(b"\x00", offset)
    if end < 0:
        raise OscParseError("String nicht nullterminiert")
    try:
        text = data[offset:end].decode("ascii")
    except UnicodeDecodeError as exc:
        raise OscParseError("String nicht ASCII") from exc
    return text, _align4(end + 1)


def _read_blob(data: bytes, offset: int) -> tuple[bytes, int]:
    if offset + 4 > len(data):
        raise OscParseError("Blob-Länge unvollständig")
    (size,) = struct.unpack(">i", data[offset : offset + 4])
    offset += 4
    if size < 0 or offset + size > len(data):
        raise OscParseError("Blob-Länge ungültig")
    blob = data[offset : offset + size]
    return blob, _align4(offset + size)


def encode_string(text: str) -> bytes:
    """OSC-padded null-terminated string (for tests and builders)."""

    raw = text.encode("ascii") + b"\x00"
    return raw + (b"\x00" * ((4 - (len(raw) % 4)) % 4))


def encode_message(address: str, *args: Any) -> bytes:
    """Build a simple OSC 1.0 message (i/f/s only)."""

    tags = [","]
    body = bytearray()
    for arg in args:
        if isinstance(arg, bool):
            tags.append("T" if arg else "F")
        elif isinstance(arg, int):
            tags.append("i")
            body.extend(struct.pack(">i", arg))
        elif isinstance(arg, float):
            tags.append("f")
            body.extend(struct.pack(">f", arg))
        elif isinstance(arg, str):
            tags.append("s")
            body.extend(encode_string(arg))
        else:
            raise TypeError(f"unsupported OSC arg {type(arg)!r}")
    return encode_string(address) + encode_string("".join(tags)) + bytes(body)


def encode_bundle(*messages: bytes, timetag: int = 1) -> bytes:
    """Build a bundle with immediate-or-given timetag (default immediate)."""

    out = bytearray(encode_string("#bundle"))
    out.extend(struct.pack(">Q", timetag))
    for message in messages:
        out.extend(struct.pack(">i", len(message)))
        out.extend(message)
    return bytes(out)
