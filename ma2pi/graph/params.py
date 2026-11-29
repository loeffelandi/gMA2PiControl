"""Parameter descriptions of node types and their checks.

A parameter is a ``FieldSpec`` of scope ``graph``; the bounds are the ones
the parsers of the other sections use, so the UI shows what is enforced.
"""

from __future__ import annotations

import math
from typing import Any, Mapping

from ..config.catalog.spec import FieldSpec
from ..config.errors import ConfigError


def param(
    name: str,
    type: str,
    default: Any,
    label: str,
    help: str,
    **extra: Any,
) -> FieldSpec:
    """A node parameter; ``default=None`` means it is required."""

    return FieldSpec(
        path=name,
        group="graph",
        scope="graph",
        type=type,
        default=default,
        label=label,
        help=help,
        **extra,
    )


def _number(spec: FieldSpec, value: Any, path: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ConfigError(path, "muss eine Zahl sein")
    number = float(value)
    if not math.isfinite(number):
        raise ConfigError(path, "muss eine endliche Zahl sein")
    low, high = spec.min, spec.max
    if low is not None and (number <= low if spec.min_exclusive else number < low):
        text = f"größer als {low:g}" if spec.min_exclusive else f"mindestens {low:g}"
        raise ConfigError(path, f"muss {text} sein")
    if high is not None and number > high:
        raise ConfigError(path, f"darf höchstens {high:g} sein")
    return number


def check_param(spec: FieldSpec, value: Any, path: str) -> None:
    """Raise ``ConfigError(path, ...)`` unless ``value`` fits ``spec``."""

    kind = spec.type
    if kind in ("integer", "color-index", "led-level"):
        if isinstance(value, bool) or not isinstance(value, int):
            raise ConfigError(path, "muss eine ganze Zahl sein")
        _number(spec, value, path)
    elif kind == "number":
        _number(spec, value, path)
    elif kind == "boolean":
        if not isinstance(value, bool):
            raise ConfigError(path, "muss true oder false sein")
    elif kind == "enum":
        if value not in (spec.enum or ()):
            raise ConfigError(path, f"muss einer von {', '.join(spec.enum or ())} sein")
    elif kind == "page-ref":
        valid = value == "current" or (
            isinstance(value, int) and not isinstance(value, bool) and value >= 1
        )
        if not valid:
            raise ConfigError(path, 'muss eine Page-Nummer ab 1 oder "current" sein')
    elif kind == "number-list":
        if not isinstance(value, list) or not value:
            raise ConfigError(path, "muss eine nicht leere Liste von Zahlen sein")
        for index, item in enumerate(value):
            _number(spec, item, f"{path}[{index}]")
    elif kind in ("text", "control-ref", "device-ref"):
        if not isinstance(value, str) or (not value.strip() and spec.default != ""):
            raise ConfigError(path, "muss eine nicht leere Zeichenkette sein")
    elif kind == "note":
        if isinstance(value, bool) or not isinstance(value, int):
            raise ConfigError(path, "muss eine MIDI-Notennummer sein")
        _number(spec, value, path)


def resolve_params(
    specs: tuple[FieldSpec, ...], raw: Mapping[str, Any], path: str
) -> dict[str, Any]:
    """Defaults filled in; unknown keys, missing required and bad values raise."""

    known = {spec.path: spec for spec in specs}
    for key in raw:
        if key not in known:
            allowed = ", ".join(sorted(known)) or "keine"
            raise ConfigError(f"{path}.{key}", f"unbekannter Parameter (erlaubt: {allowed})")
    result: dict[str, Any] = {}
    for name, spec in known.items():
        if name in raw:
            check_param(spec, raw[name], f"{path}.{name}")
            result[name] = raw[name]
        elif spec.default is None:
            raise ConfigError(f"{path}.{name}", "fehlt")
        else:
            result[name] = spec.default
    return result
