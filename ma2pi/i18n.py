"""Language of user-facing API text.

The catalogs and error details stay German when the request does not ask for
a supported language. ``label`` and ``help`` remain strings.
"""

from __future__ import annotations

import re
from contextvars import ContextVar
from typing import Any

from .i18n_en import ENGLISH, ERROR_EXACT_EN

SUPPORTED = ("de", "en")

#: Language of the request currently being handled. German outside a request.
request_language: ContextVar[str] = ContextVar("ma2pi_ui_language", default="de")


def negotiate(header: str | None) -> str:
    """First supported language in header order, else German.

    Quality values are ignored. ``en-GB`` counts as English, ``de-AT`` as German.
    """

    if not header:
        return "de"
    for part in header.split(","):
        tag = part.split(";", 1)[0].strip().lower()
        if not tag or tag == "*":
            continue
        primary = tag.split("-", 1)[0]
        if primary in SUPPORTED:
            return primary
    return "de"


def language_of(headers) -> str:
    """Language selected by a request's ``Accept-Language`` header."""

    return negotiate(headers.get("Accept-Language") if headers is not None else None)


def translate(text: str, language: str) -> str:
    """English wording of a German product sentence. Unknown text stays German."""

    if language != "en" or not text:
        return text
    found = ENGLISH.get(text)
    if found is not None:
        return found
    for german, english in ENGLISH.items():
        if "{n}" not in german:
            continue
        prefix, _, suffix = german.partition("{n}")
        if text.startswith(prefix) and text.endswith(suffix):
            middle = text[len(prefix) : len(text) - len(suffix) if suffix else None]
            if middle.isdigit():
                return english.replace("{n}", middle)
    return text


def localize(value: Any, language: str) -> Any:
    """Copy of a catalog payload with ``label`` and ``help`` in ``language``."""

    if language != "en":
        return value
    if isinstance(value, dict):
        return {
            key: translate(item, language) if key in ("label", "help") and isinstance(item, str) else localize(item, language)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [localize(item, language) for item in value]
    return value


def localize_detail(detail: str, language: str, code: str) -> str:
    """Error ``detail`` in the requested language. The error code is unchanged."""

    if language != "en" or not detail:
        return detail
    exact = ERROR_EXACT_EN.get(detail)
    if exact:
        return exact
    templated = _translate_template(detail)
    if templated is not None:
        return templated
    # A specific sentence with no English entry stays as written. Replacing it
    # with a generic line for the error code would drop the actual reason.
    return detail


def _translate_template(detail: str) -> str | None:
    """English form of a sentence that only differs by interpolated values."""

    prefix = "Zu viele Fehlversuche – bitte "
    suffix = " s warten"
    if detail.startswith(prefix) and detail.endswith(suffix):
        seconds = detail[len(prefix) : -len(suffix)]
        if seconds.isdigit():
            return f"Too many failed attempts – please wait {seconds} s"
    stale = re.fullmatch(
        r"Konfiguration wurde inzwischen geändert \(Generation (\d+), Entwurf basiert auf (\d+)\)",
        detail,
    )
    if stale:
        return (
            f"The configuration has changed in the meantime (generation {stale.group(1)}, "
            f"the draft is based on {stale.group(2)})"
        )
    inactive = re.fullmatch(r"Graph ('.*') ist nicht aktiv", detail)
    if inactive:
        return f"Graph {inactive.group(1)} is not active"
    unknown = re.fullmatch(r"Graph ('.*') ist unbekannt", detail)
    if unknown:
        return f"Graph {unknown.group(1)} is unknown"
    missing = re.fullmatch(r"(.+): 1 fehlt", detail)
    if missing:
        return f"{missing.group(1)}: 1 is missing"
    return None
