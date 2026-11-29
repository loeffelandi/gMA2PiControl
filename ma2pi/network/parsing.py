"""Parsing helpers for terse ``nmcli`` output and IPv4 values."""

from __future__ import annotations

import ipaddress
from datetime import datetime, timezone

from .errors import NetworkValidationError


def iso(timestamp: float | None) -> str | None:
    if timestamp is None:
        return None
    return datetime.fromtimestamp(timestamp, tz=timezone.utc).isoformat().replace(
        "+00:00", "Z"
    )


def split_lines(text: str) -> list[str]:
    return [line for line in text.splitlines() if line.strip()]


def first_line(text: str) -> str | None:
    for line in split_lines(text):
        return line.strip()
    return None


def split_values(text: str) -> tuple[str, ...]:
    values: list[str] = []
    for line in split_lines(text):
        for item in line.replace(",", " ").split():
            if item:
                values.append(item)
    return tuple(values)


def split_terse(line: str) -> list[str]:
    """Split one ``nmcli -t`` line, honouring backslash escapes."""
    fields: list[str] = []
    current: list[str] = []
    escaped = False
    for char in line:
        if escaped:
            current.append(char)
            escaped = False
        elif char == "\\":
            escaped = True
        elif char == ":":
            fields.append("".join(current))
            current = []
        else:
            current.append(char)
    fields.append("".join(current))
    return fields


def mask_to_prefix(mask: str) -> int:
    """Convert a dotted IPv4 netmask to its prefix length."""
    try:
        network = ipaddress.IPv4Network(f"0.0.0.0/{mask.strip()}")
    except (ipaddress.NetmaskValueError, ValueError) as exc:
        raise NetworkValidationError("subnet_mask", "keine gültige zusammenhängende Maske") from exc
    return network.prefixlen


def prefix_to_mask(prefix: int) -> str:
    return str(ipaddress.IPv4Network(f"0.0.0.0/{prefix}").netmask)


def parse_interface(value: str) -> tuple[str, int] | None:
    value = value.strip()
    if not value:
        return None
    try:
        interface = ipaddress.IPv4Interface(value)
    except ValueError:
        try:
            address = ipaddress.IPv4Address(value)
        except ValueError:
            return None
        return str(address), 32
    return str(interface.ip), interface.network.prefixlen


def target_url(address: str | None, port: int) -> str | None:
    if not address:
        return None
    return f"http://{address}:{port}/"
