"""``[led]``: mode, fine and nipple LEDs of the ASL MK2."""

from __future__ import annotations

from .. import limits as lim
from ..services import LedSettings
from .spec import FieldSpec

_D = LedSettings()
_DEVICE = "device"


_LED = "@led"


def _note(name: str, default: int, owner: str, label: str, help_: str, group: str) -> FieldSpec:
    return FieldSpec(
        f"led.{name}", group, _DEVICE, "note", default, label, help_,
        min=lim.LED_NOTE_MIN, max=lim.LED_NOTE_MAX, owner=owner, led_device=_LED,
    )


def _color(name: str, default: int, label: str, help_: str, group: str) -> FieldSpec:
    return FieldSpec(
        f"led.{name}", group, _DEVICE, "color-index", default, label, help_,
        min=lim.LED_COLOR_MIN, max=lim.LED_COLOR_MAX, led_device=_LED,
    )


def _level(name: str, default: int, label: str, help_: str, group: str) -> FieldSpec:
    return FieldSpec(
        f"led.{name}", group, _DEVICE, "led-level", default, label, help_,
        min=lim.LED_LEVEL_MIN, max=lim.LED_LEVEL_MAX, step=1, led_device=_LED,
    )


def _channel(name: str, default: int, label: str, help_: str) -> FieldSpec:
    return FieldSpec(
        f"led.{name}", "led.channels", _DEVICE, "integer", default, label, help_,
        min=lim.MIDI_CHANNEL_MIN, max=lim.MIDI_CHANNEL_MAX, step=1, advanced=True,
    )


OUTPUT = "led.output"
MODE = "led.mode"
NIPPLE = "led.nipple"
FINE = "led.fine"

LED_FIELDS: tuple[FieldSpec, ...] = (
    FieldSpec(
        "led.enabled", OUTPUT, _DEVICE, "boolean", _D.enabled, "LEDs am ASL schalten",
        "Schaltet die Modus-, Fine- und Nipple-LED. Ausgeschaltet bleiben alle Einstellungen "
        "dieser LEDs ohne Wirkung.",
    ),
    FieldSpec(
        "led.device", OUTPUT, _DEVICE, "device-ref", _D.device, "LED-Gerät",
        "MIDI-Gerät, an das die LED-Noten gehen. Bei mehreren MIDI-Geräten Pflicht.",
        nullable=True, ref_kind="led",
    ),
    _note("note", _D.note, MODE, "Modus-LED: Note", "MIDI-Note der Modus-LED (Encoder- und Screen-Modus).", MODE),
    _color("attribute_color", _D.attribute_color, "Farbe im Attribut-Modus", "Farbindex der Modus-LED, solange die Encoder Attribute steuern.", MODE),
    _color("screen_color", _D.screen_color, "Farbe im Screen-Modus", "Farbindex der Modus-LED, solange die Encoder Screens steuern.", MODE),
    _level("brightness", _D.brightness, "Helligkeit der Modus-LED", "Helligkeit (Velocity) der Modus-LED.", MODE),
    _channel("brightness_channel", _D.brightness_channel, "MIDI-Kanal Helligkeit", "MIDI-Kanal für Helligkeitsnoten; muss sich vom Farbkanal unterscheiden."),
    _channel("color_channel", _D.color_channel, "MIDI-Kanal Farbe", "MIDI-Kanal für Farbnoten; muss sich vom Helligkeitskanal unterscheiden."),
    _note("nipple_note", _D.nipple_note, NIPPLE, "Nipple-LED: Note", "MIDI-Note der Nipple-LED.", NIPPLE),
    _color("nipple_idle_color", _D.nipple_idle_color, "Nipple: Farbe in Ruhe", "Farbindex der Nipple-LED ohne Druck.", NIPPLE),
    _level("nipple_idle_brightness", _D.nipple_idle_brightness, "Nipple: Helligkeit in Ruhe", "Helligkeit der Nipple-LED ohne Druck.", NIPPLE),
    _color("nipple_pressed_color", _D.nipple_pressed_color, "Nipple: Farbe gedrückt", "Farbindex der Nipple-LED bei Druck.", NIPPLE),
    _level("nipple_pressed_brightness", _D.nipple_pressed_brightness, "Nipple: Helligkeit gedrückt", "Helligkeit der Nipple-LED bei Druck.", NIPPLE),
    FieldSpec(
        "led.nipple_control", NIPPLE, _DEVICE, "control-ref", _D.nipple_control, "Nipple-LED folgt",
        "Control, dessen Druck die Nipple-LED hell schaltet. `auto` bindet den Control mit Hardkey "
        "NIPPLE, `none` schaltet die Funktion ab.",
        symbols=("auto", "none"), ref_kind="control", binding="nipple", deprecated=True,
    ),
    _note("fine_note", _D.fine_note, FINE, "Fine-LED: Note", "MIDI-Note der Fine-LED.", FINE),
    _color("fine_color", _D.fine_color, "Fine: Farbe", "Farbindex der Fine-LED.", FINE),
    _level("fine_idle_brightness", _D.fine_idle_brightness, "Fine: Helligkeit in Ruhe", "Helligkeit der Fine-LED, solange der Fine-Modifier nicht gehalten wird.", FINE),
    _level("fine_pressed_brightness", _D.fine_pressed_brightness, "Fine: Helligkeit gehalten", "Helligkeit der Fine-LED, solange der Fine-Modifier gehalten wird.", FINE),
    FieldSpec(
        "led.fine_control", FINE, _DEVICE, "control-ref", _D.fine_control, "Fine-LED folgt",
        "Control, dessen Halten die Fine-LED hell schaltet. `auto` bindet den Cycle-Modifier der "
        "Auflösung, `none` schaltet die Funktion ab.",
        symbols=("auto", "none"), ref_kind="control", binding="fine", deprecated=True,
    ),
)
