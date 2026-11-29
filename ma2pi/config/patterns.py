"""The one placeholder of the compact declarations: ``{n}``.

Control groups, layout cell patterns and label patterns count with ``n``.  It
is a plain text replacement, not ``str.format``: any other brace is an error,
so a typo cannot reach a format string.
"""

from __future__ import annotations

from .errors import ConfigError

PLACEHOLDER = "{n}"
#: Upper bound of a group or pattern; far above any real device.
MAX_COUNT = 256


def check_pattern(text: str, path: str, *, required: bool = False) -> None:
    """Reject braces other than ``{n}``; with ``required`` ``{n}`` must occur."""

    rest = text.replace(PLACEHOLDER, "")
    if "{" in rest or "}" in rest:
        raise ConfigError(path, f"nur der Platzhalter {PLACEHOLDER} ist erlaubt")
    if required and PLACEHOLDER not in text:
        raise ConfigError(path, f"muss den Platzhalter {PLACEHOLDER} enthalten")


def fill(text: str, n: int) -> str:
    return text.replace(PLACEHOLDER, str(n))
