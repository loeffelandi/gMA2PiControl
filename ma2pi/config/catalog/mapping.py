"""``[mapping]`` settings: screen encoders, resolution and acceleration."""

from __future__ import annotations

from .. import limits as lim
from ..mapping.model import AccelerationSettings, ScreenModeSettings, ValueAccelerationSettings
from .spec import FieldSpec

_S = ScreenModeSettings()
_A = AccelerationSettings()
_V = ValueAccelerationSettings()
_MAP = "mapping"
_CURVES = ("none", "linear", "exponential")
_RES = "mapping.resolution"


def _factor(kind: str, key: str, default: float, label: str, help_: str) -> FieldSpec:
    return FieldSpec(
        f"mapping.encoder_resolution.{kind}.{key}", _RES, _MAP, "number", default, label, help_,
        min=0, min_exclusive=True, step=0.01,
    )


def _modifier(key: str, label: str, help_: str) -> FieldSpec:
    return FieldSpec(
        f"mapping.encoder_resolution.modifiers.{key}", _RES, _MAP, "control-ref", None, label, help_,
        nullable=True, symbols=("none",), ref_kind="modifier", assignment=True,
    )


# The factor defaults are the values in effect once ``[mapping.encoder_resolution]``
# exists: ``parse_resolution`` falls back to these for a missing ``wheel`` table.
RESOLUTION_FIELDS: tuple[FieldSpec, ...] = (
    _factor("wheel", "normal", 1.0, "Wheel normal", "Schrittweite des Wheels ohne Modifier."),
    _factor("wheel", "fine", 0.25, "Wheel fein", "Schrittweite des Wheels mit Fine-Modifier."),
    _factor("wheel", "ultra", 0.1, "Wheel ultra", "Schrittweite des Wheels mit Ultra-Modifier."),
    _factor("attribute", "normal", 1.0, "Attribut normal", "Schrittweite fester Attribut-Encoder."),
    _factor("attribute", "fine", 0.1, "Attribut fein", "Schrittweite mit gehaltenem Fine-Modifier."),
    _factor("attribute", "ultra", 0.01, "Attribut ultra", "Schrittweite mit gehaltenem Ultra-Modifier."),
    _modifier("fine", "Fine-Modifier", "Gehaltene Taste für die feine Auflösung."),
    _modifier("ultra", "Ultra-Modifier", "Gehaltene Taste für die ultrafeine Auflösung."),
    _modifier("cycle", "Cycle-Modifier", "Taste, die mit Encoder-Klick die Auflösung weiterschaltet."),
)

ACCELERATION_FIELDS: tuple[FieldSpec, ...] = (
    FieldSpec(
        "mapping.encoder_acceleration.curve", "mapping.acceleration", _MAP, "enum", _A.curve, "Beschleunigungskurve",
        "Kurve der Encoder-Beschleunigung; `none` schaltet sie ab.", enum=_CURVES,
    ),
    FieldSpec(
        "mapping.encoder_acceleration.window", "mapping.acceleration", _MAP, "number", _A.window, "Zeitfenster",
        "Abstand zwischen zwei Impulsen, ab dem beschleunigt wird.",
        min=0, min_exclusive=True, step=0.01, unit="s",
    ),
    FieldSpec(
        "mapping.encoder_acceleration.max_multiplier", "mapping.acceleration", _MAP, "number", _A.max_multiplier,
        "Maximaler Faktor", "Größter Beschleunigungsfaktor.",
        min=lim.ACCELERATION_MULTIPLIER_MIN, step=0.5,
    ),
    FieldSpec(
        "mapping.value_acceleration.curve", "mapping.value_acceleration", _MAP, "enum", _V.curve, "Kurve (Wertencoder)",
        "Kurve der Beschleunigung bei Wertencodern.", enum=_CURVES,
    ),
    FieldSpec(
        "mapping.value_acceleration.window", "mapping.value_acceleration", _MAP, "number", _V.window, "Zeitfenster (Wertencoder)",
        "Zeitfenster der Beschleunigung bei Wertencodern.",
        min=0, min_exclusive=True, step=0.01, unit="s",
    ),
    FieldSpec(
        "mapping.value_acceleration.slow_rate", "mapping.value_acceleration", _MAP, "integer", _V.slow_rate, "Langsame Rate",
        "Impulse pro Sekunde, unterhalb derer nicht beschleunigt wird.",
        min=lim.VALUE_SLOW_RATE_MIN, step=1,
    ),
    FieldSpec(
        "mapping.value_acceleration.fast_rate", "mapping.value_acceleration", _MAP, "integer", _V.fast_rate, "Schnelle Rate",
        "Impulse pro Sekunde, ab denen der volle Faktor gilt; größer als die langsame Rate.",
        min_ref="mapping.value_acceleration.slow_rate", min_exclusive=True, step=1,
    ),
    FieldSpec(
        "mapping.value_acceleration.max_multiplier", "mapping.value_acceleration", _MAP, "number", _V.max_multiplier,
        "Maximaler Faktor (Wertencoder)", "Größter Beschleunigungsfaktor.",
        min=lim.ACCELERATION_MULTIPLIER_MIN, step=0.5,
    ),
    FieldSpec(
        "mapping.value_acceleration.max_speed", "mapping.value_acceleration", _MAP, "number", _V.max_speed,
        "Höchstgeschwindigkeit",
        "Größter Faderweg pro Sekunde. Darüber hinaus verfällt die Verstärkung; der Knopf selbst bleibt die Untergrenze.",
        min=0, min_exclusive=True, step=0.1, unit="1/s",
    ),
)

SCREEN_ENCODER_FIELDS: tuple[FieldSpec, ...] = (
    FieldSpec(
        "mapping.screen_encoders.*", "mapping.screen_encoders", _MAP, "integer", None, "Screen-Encoder",
        "Encoder-Nummer, die im Screen-Modus den Slot (1–4) bedient. Gehört zum gemeinsamen Zuweisungsmodell.",
        min=lim.SCREEN_ENCODER_MIN, max=lim.SCREEN_ENCODER_MAX, step=1, nullable=True,
        key_min=lim.SCREEN_SLOT_MIN, key_max=lim.SCREEN_SLOT_MAX, assignment=True,
    ),
)

SCREEN_MODE_FIELDS: tuple[FieldSpec, ...] = (
    FieldSpec(
        "mapping.screen_mode.momentary", "mapping.screen_mode", _MAP, "control-ref", _S.momentary,
        "Momentaner Screen-Modifier",
        "Control, dessen Halten die Slot-Encoder auf die Screen-Encoder umschaltet. `auto` bindet den "
        "ersten Control mit Hardkey MA, `none` schaltet den momentanen Modus ab.",
        symbols=("auto", "none"), ref_kind="control", binding="momentary", assignment=True, deprecated=True,
    ),
)

MAPPING_FIELDS: tuple[FieldSpec, ...] = (
    *SCREEN_MODE_FIELDS,
    *SCREEN_ENCODER_FIELDS,
    *RESOLUTION_FIELDS,
    *ACCELERATION_FIELDS,
)
