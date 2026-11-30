"""OSC address pattern matching and placeholder substitution."""

from __future__ import annotations

import re
from typing import Any, Mapping

_NAMED = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")
_ARG = re.compile(r"\$(\d+)")


def match_pattern(pattern: str, address: str) -> dict[str, str] | None:
    """Match ``pattern`` against ``address``.

    ``{name}`` captures a path segment; ``*`` matches one segment without a name.
    Returns the capture dict on success, otherwise ``None``.
    """

    pattern_parts = [p for p in pattern.split("/") if p != ""]
    address_parts = [p for p in address.split("/") if p != ""]
    if len(pattern_parts) != len(address_parts):
        return None
    captures: dict[str, str] = {}
    for expected, actual in zip(pattern_parts, address_parts, strict=True):
        if expected == "*":
            continue
        named = _NAMED.fullmatch(expected)
        if named is not None:
            captures[named.group(1)] = actual
            continue
        if expected != actual:
            return None
    return captures


def first_match(
    patterns: list[str], address: str
) -> tuple[int, dict[str, str]] | None:
    """Return ``(index, captures)`` for the first matching pattern."""

    for index, pattern in enumerate(patterns):
        captures = match_pattern(pattern, address)
        if captures is not None:
            return index, captures
    return None


def substitute(
    template: str,
    captures: Mapping[str, str],
    args: tuple[Any, ...] = (),
) -> str:
    """Replace ``{name}`` from captures and ``$1``… from OSC args (1-based)."""

    def named(match: re.Match[str]) -> str:
        key = match.group(1)
        if key not in captures:
            return match.group(0)
        return captures[key]

    def arg(match: re.Match[str]) -> str:
        index = int(match.group(1)) - 1
        if index < 0 or index >= len(args):
            return match.group(0)
        return str(args[index])

    text = _NAMED.sub(named, template)
    return _ARG.sub(arg, text)
