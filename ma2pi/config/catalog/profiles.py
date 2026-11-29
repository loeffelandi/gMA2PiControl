"""``[profiles.*.led_feedback]``: LED protocol and timing of one device profile."""

from __future__ import annotations

from ...palette import PALETTE
from .. import limits as lim
from ..profiles.model import LedFeedbackProfile
from .spec import FieldSpec

_D = LedFeedbackProfile()
_GROUP = "profile.led_feedback"
_PREFIX = "profiles.*.led_feedback"
_ASL = ("protocol", "asl-mk2")

PROFILE_FIELDS: tuple[FieldSpec, ...] = (
    FieldSpec(
        f"{_PREFIX}.protocol", _GROUP, "device", "enum", _D.protocol, "LED-Protokoll",
        "Kodierung der LED-Frames: MIDICRAFT v2 oder ASL MK2.",
        enum=("midicraft-v2", "asl-mk2"),
    ),
    FieldSpec(
        f"{_PREFIX}.enabled", _GROUP, "device", "boolean", _D.enabled, "LED-Ausgabe für dieses Profil",
        "Schaltet die LED-Ausgabe nur für dieses Profil ab.",
    ),
    FieldSpec(
        f"{_PREFIX}.led_notes", _GROUP, "device", "note-list", None, "Noten mit LED",
        "Noten dieses Profils, die eine LED haben. Leer: jede Tastennote des Profils.",
        nullable=True, owner="profile.led_notes",
    ),
    FieldSpec(
        f"{_PREFIX}.frame_interval_ms", _GROUP, "device", "integer", _D.frame_interval_ms, "Mindestabstand der Frames",
        "Mindestabstand zwischen zwei LED-Frames an dieses Gerät.",
        min=lim.FRAME_INTERVAL_MS_MIN, max=lim.FRAME_INTERVAL_MS_MAX, step=1, unit="ms",
    ),
    FieldSpec(
        f"{_PREFIX}.refresh_interval_ms", _GROUP, "device", "integer", _D.refresh_interval_ms, "Auffrischen",
        "Sendet jede LED in diesem Abstand neu; 0 schaltet das aus. Nötig für Geräte, "
        "die LED-Noten nicht gezeigter Bänke verwerfen.",
        min=lim.REFRESH_INTERVAL_MS_MIN, max=lim.REFRESH_INTERVAL_MS_MAX, off_value=0, step=100,
        unit="ms", advanced=True,
    ),
    FieldSpec(
        f"{_PREFIX}.bright_level", _GROUP, "device", "led-level", _D.bright_level, "Helligkeit hell",
        "Helligkeit einer leuchtenden LED (nur ASL MK2).",
        min=lim.LED_LEVEL_MIN, max=lim.LED_LEVEL_MAX, step=1, visible_when=_ASL, led_device="@profile",
    ),
    FieldSpec(
        f"{_PREFIX}.dark_level", _GROUP, "device", "led-level", _D.dark_level, "Helligkeit gedimmt",
        "Helligkeit einer gedimmten LED (nur ASL MK2).",
        min=lim.LED_LEVEL_MIN, max=lim.LED_LEVEL_MAX, step=1, visible_when=_ASL, led_device="@profile",
    ),
    FieldSpec(
        f"{_PREFIX}.colors.*", _GROUP, "device", "color-index", None, "Farbindex je Palettenfarbe",
        "Überschreibt den Farbindex einer Palettenfarbe (nur ASL MK2).",
        min=lim.LED_COLOR_MIN, max=lim.LED_COLOR_MAX, visible_when=_ASL, nullable=True,
        key_enum=tuple(PALETTE), advanced=True, led_device="@profile",
    ),
)
