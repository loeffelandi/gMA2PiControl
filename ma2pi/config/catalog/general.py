"""Global settings that need a restart or carry secrets: ``[web]``."""

from __future__ import annotations

from .. import limits as lim
from ..services import WebSettings
from .spec import FieldSpec

_D = WebSettings()

WEB_FIELDS: tuple[FieldSpec, ...] = (
    FieldSpec(
        "web.bind", "web", "global", "text", _D.bind, "Bind-Adresse",
        "Adresse, auf der die Oberfläche lauscht. Wirkt erst nach einem Dienstneustart.",
        restart_required=True, advanced=True,
    ),
    FieldSpec(
        "web.port", "web", "global", "integer", _D.port, "Port",
        "Port der Oberfläche. Wirkt erst nach einem Dienstneustart.",
        min=lim.PORT_MIN, max=lim.PORT_MAX, step=1, restart_required=True, advanced=True,
    ),
    FieldSpec(
        "web.pin_enabled", "web", "global", "boolean", _D.pin_enabled, "PIN-Schutz",
        "Schützt API und Oberfläche mit einer numerischen PIN. Die PIN selbst ist nicht Teil des Katalogs.",
    ),
)
