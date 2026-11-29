"""``[feedback]``: executor state as LED output."""

from __future__ import annotations

from ...palette import PALETTE
from .. import limits as lim
from ..services import FeedbackSettings
from .spec import FieldSpec

_D = FeedbackSettings()
_GROUP = "feedback"

FEEDBACK_FIELDS: tuple[FieldSpec, ...] = (
    FieldSpec(
        "feedback.enabled", _GROUP, "device", "boolean", _D.enabled, "Executor-Feedback",
        "Zeigt den Zustand der Executoren an den LEDs der Geräte.",
    ),
    FieldSpec(
        "feedback.interval_ms", _GROUP, "device", "integer", _D.interval_ms, "Abfrageintervall",
        "Abstand zwischen zwei Abfragen der Executor-Zustände.",
        min=lim.FEEDBACK_INTERVAL_MS_MIN, max=lim.FEEDBACK_INTERVAL_MS_MAX, step=50, unit="ms",
    ),
    FieldSpec(
        "feedback.off_state", _GROUP, "device", "enum", _D.off_state, "Aus-Zustand",
        "Wie ein ausgeschalteter Executor angezeigt wird: dunkel gedimmt oder ganz aus.",
        enum=("off", "dark"),
    ),
    FieldSpec(
        "feedback.fallback_color", _GROUP, "device", "enum", _D.fallback_color, "Ersatzfarbe",
        "Farbe für Executoren ohne Erscheinungsfarbe.", enum=tuple(PALETTE),
    ),
    FieldSpec(
        "feedback.bank_indicator_ms", _GROUP, "device", "integer", _D.bank_indicator_ms, "Bank-Anzeige",
        "Wie lange nach einem Bankwechsel die Spalte der aktiven Bank auf den Tasten leuchtet; 0 schaltet das aus.",
        min=lim.BANK_INDICATOR_MS_MIN, max=lim.BANK_INDICATOR_MS_MAX, step=100, unit="ms",
    ),
    FieldSpec(
        "feedback.bank_indicator_color", _GROUP, "device", "enum", _D.bank_indicator_color,
        "Farbe der Bank-Anzeige", "Farbe, in der die Spalte der aktiven Bank leuchtet.",
        enum=tuple(PALETTE),
    ),
)
