"""Control bindings: ``auto | <control> | none`` (ADR-0029).

Three settings name a control instead of hard-coding a hardkey:

* ``mapping.screen_mode.momentary`` -- held to address the screen encoders,
* ``led.fine_control`` -- the Fine LED follows this control,
* ``led.nipple_control`` -- the Nipple LED follows this control.

``auto`` reproduces the behaviour from before the bindings existed.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Mapping

from .. import hardkeys
from .errors import ConfigError

if TYPE_CHECKING:
    from .app import AppConfig

AUTO = "auto"
NONE = "none"
SYMBOLS = (AUTO, NONE)

MOMENTARY = "momentary"
FINE = "fine"
NIPPLE = "nipple"
KINDS = (MOMENTARY, FINE, NIPPLE)

#: Hardkey that ``auto`` looks for, per kind (``fine`` uses the cycle modifier).
_AUTO_HARDKEY = {MOMENTARY: "MA", NIPPLE: "NIPPLE"}

#: Field path of each binding, used for validation errors and the status.
BINDING_PATHS = {
    MOMENTARY: "mapping.screen_mode.momentary",
    FINE: "led.fine_control",
    NIPPLE: "led.nipple_control",
}


def configured_ref(config: "AppConfig", kind: str) -> str:
    """The value of the binding setting for ``kind``."""

    if kind == MOMENTARY:
        return config.mapping.screen_mode.momentary
    if kind == FINE:
        return config.led.fine_control
    if kind == NIPPLE:
        return config.led.nipple_control
    raise ValueError(f"unbekannte Bindung {kind!r}")


def known_controls(config: "AppConfig") -> set[str]:
    """Every control name any profile defines."""

    controls: set[str] = set()
    for profile in config.profiles.values():
        controls.update(profile.control_names)
    return controls


def _controls_with_hardkey(config: "AppConfig", keyname: str) -> tuple[str, ...]:
    """Controls (modifiers, keys, bank overrides, in that order) that send ``keyname``."""

    found: list[str] = []

    def consider(control: str, hardkey: str | None) -> None:
        if hardkey is None or control in found:
            return
        try:
            resolved = hardkeys.resolve(hardkey)
        except hardkeys.UnknownHardkey:
            return
        if resolved == keyname:
            found.append(control)

    mapping = config.mapping
    for control, modifier in mapping.modifiers.items():
        consider(control, modifier.hardkey)
    for control, key in mapping.keys.items():
        consider(control, key.hardkey)
    for device in mapping.device_banks.values():
        for bank in device.banks.values():
            for control, key in bank.keys.items():
                consider(control, key.hardkey)
    return tuple(found)


def controls_sending(config: "AppConfig", hardkey: str) -> tuple[str, ...]:
    """Every control whose mapping sends ``hardkey`` (alias or keyname)."""

    return _controls_with_hardkey(config, hardkeys.resolve(hardkey))


def resolve_control_refs(config: "AppConfig", ref: str, kind: str) -> tuple[str, ...]:
    """All controls a binding stands for: none, one named, or every ``auto`` match.

    ``auto`` keeps the former behaviour exactly, so it includes every control
    that sends the hardkey, not only the first one.
    """

    if ref == NONE:
        return ()
    if ref != AUTO:
        return (ref,)
    if kind == FINE:
        cycle = config.mapping.resolution.cycle_modifier
        return (cycle,) if cycle else ()
    return _controls_with_hardkey(config, hardkeys.resolve(_AUTO_HARDKEY[kind]))


def resolve_control_ref(config: "AppConfig", ref: str, kind: str) -> str | None:
    """The control a binding shows to the user, or ``None`` when it is off."""

    controls = resolve_control_refs(config, ref, kind)
    return controls[0] if controls else None


def resolved_controls(config: "AppConfig", kind: str) -> tuple[str, ...]:
    return resolve_control_refs(config, configured_ref(config, kind), kind)


def resolved_bindings(config: "AppConfig") -> Mapping[str, str | None]:
    """Resolved control per kind, for status and catalog."""

    return {
        kind: resolve_control_ref(config, configured_ref(config, kind), kind)
        for kind in KINDS
    }


def check_bindings(config: "AppConfig") -> None:
    """A named control has to exist in some profile."""

    controls = known_controls(config)
    for kind in KINDS:
        ref = configured_ref(config, kind)
        if ref in SYMBOLS:
            continue
        if ref not in controls:
            raise ConfigError(
                BINDING_PATHS[kind], f"unbekanntes Control {ref!r} (auto und none sind reserviert)"
            )
