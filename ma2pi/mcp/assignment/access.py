"""Types and config accessors of the assignment model.

Python counterpart of the first half of ``web/src/lib/assignment.ts``.  The
model is shared with the web UI through ``tests/fixtures/assignment_patches.json``,
so names and field spellings (``screenMode``, ``encoderPress``, ``screenEncoder``)
follow the TypeScript side.  An assignment is a plain ``dict`` with a ``kind`` of
``none``, ``key``, ``playback``, ``encoder`` or ``modifier``.

The config argument is the canonical config dict (``redacted_config`` shape).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

Assignment = dict[str, Any]
Patch = dict[str, Any]
Config = dict[str, Any]

VALUE_KINDS = frozenset({"fader", "poti", "encoder", "relative-encoder"})


class AssignmentError(Exception):
    """An assignment value is invalid; ``field`` names the offending field."""

    def __init__(self, field: str, message: str) -> None:
        super().__init__(message)
        self.field = field
        self.message = message


@dataclass(frozen=True)
class Scope:
    """Where an assignment lives: the global layer or one bank of one device."""

    kind: str  # "global" | "bank"
    device: str = ""
    bank: int = 0

    @classmethod
    def global_(cls) -> Scope:
        return cls("global")

    @classmethod
    def in_bank(cls, device: str, bank: int) -> Scope:
        return cls("bank", device, int(bank))

    @property
    def is_bank(self) -> bool:
        return self.kind == "bank"


@dataclass(frozen=True)
class ControlRef:
    """The control an assignment applies to, with the device facts the resolver needs."""

    device: str
    control: str
    kind: str | None = None
    encoder_id: int | None = None
    bank_size: int = 1

    @property
    def is_encoder(self) -> bool:
        return self.encoder_id is not None


def scope_from(raw: dict[str, Any]) -> Scope:
    if raw.get("kind") == "bank":
        return Scope.in_bank(str(raw["device"]), int(raw["bank"]))
    return Scope.global_()


def ref_from(raw: dict[str, Any]) -> ControlRef:
    encoder_id = raw.get("encoderId")
    return ControlRef(
        device=str(raw["device"]),
        control=str(raw["control"]),
        kind=raw.get("kind"),
        encoder_id=None if encoder_id is None else int(encoder_id),
        bank_size=int(raw.get("bankSize", 1)),
    )


# ---------------------------------------------------------------------------
# JavaScript-compatible value helpers


def number(value: Any) -> int | float | None:
    """``Number(value)`` of the TypeScript side; ``None`` stands for NaN."""

    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        if isinstance(value, float) and value.is_integer():
            return int(value)
        return value
    if isinstance(value, str):
        text = value.strip()
        try:
            parsed = float(text)
        except ValueError:
            return None
        return int(parsed) if parsed.is_integer() else parsed
    return None


def is_integer(value: Any) -> bool:
    """``Number.isInteger`` (no coercion)."""

    if isinstance(value, bool):
        return False
    return isinstance(value, int) or (isinstance(value, float) and value.is_integer())


def text(value: Any) -> str:
    """``String(value ?? '').trim()``."""

    return "" if value is None else str(value).strip()


def obj(value: Any) -> dict[str, Any] | None:
    return value if isinstance(value, dict) else None


def dig(value: Any, *path: str) -> Any:
    """Optional chaining over nested dicts: ``None`` as soon as a step is missing."""

    for step in path:
        if not isinstance(value, dict):
            return None
        value = value.get(step)
    return value


# ---------------------------------------------------------------------------
# Config accessors


def mapping_of(config: Config | None) -> dict[str, Any]:
    return obj(dig(config, "mapping")) or {}


def device_bank_settings(config: Config | None, device: str) -> dict[str, Any] | None:
    return obj(dig(mapping_of(config), "device_banks", device))


def layer_of(config: Config | None, device: str, bank: int) -> dict[str, Any] | None:
    settings = device_bank_settings(config, device)
    if settings is None:
        return None
    for source in (settings, obj(settings.get("banks")) or {}):
        for key in (str(bank), bank):
            hit = source.get(key)
            if hit is not None:
                return obj(hit)
    return None


def bank_numbers(config: Config | None, device: str) -> list[int]:
    """Banks of ``device`` that have a layer in the config, ascending."""

    settings = device_bank_settings(config, device)
    if settings is None:
        return []
    found: set[int] = set()
    for source in (settings, obj(settings.get("banks")) or {}):
        for key, layer in source.items():
            if isinstance(layer, dict) and str(key).isdigit():
                found.add(int(key))
    return sorted(found)


def _normalize_encoder(entry: Any, fallback_id: int | None = None) -> dict[str, Any] | None:
    raw = obj(entry)
    if raw is None:
        return None
    raw_id = number(raw["id"]) if "id" in raw else fallback_id
    if raw_id is None or not is_integer(raw_id):
        return None
    encoder_id = int(raw_id)
    attribute = raw.get("attribute")
    if attribute is not None and attribute != "":
        return {"id": encoder_id, "attribute": str(attribute)}
    slot = number(raw.get("slot"))
    if raw.get("slot") is not None and slot is not None:
        return {"id": encoder_id, "slot": slot}
    return None


def _normalize_encoder_list(raw: Any) -> list[dict[str, Any]]:
    if not raw:
        return []
    if isinstance(raw, list):
        entries = (_normalize_encoder(item) for item in raw)
    elif isinstance(raw, dict):
        entries = (
            _normalize_encoder(item, _int_or_none(key)) for key, item in raw.items()
        )
    else:
        return []
    return [entry for entry in entries if entry is not None]


def _int_or_none(value: Any) -> int | None:
    parsed = number(value)
    return int(parsed) if parsed is not None and is_integer(parsed) else None


def global_encoders(config: Config | None) -> list[dict[str, Any]]:
    return _normalize_encoder_list(mapping_of(config).get("encoders"))


def layer_encoders(config: Config | None, device: str, bank: int) -> list[dict[str, Any]]:
    return _normalize_encoder_list(dig(layer_of(config, device, bank), "encoders"))


def screen_encoder_for(config: Config | None, slot: int | float) -> int | None:
    screens = obj(mapping_of(config).get("screen_encoders")) or {}
    value = screens.get(str(slot))
    if value is None:
        value = screens.get(slot)
    parsed = number(value)
    return None if value is None or parsed is None else int(parsed)


def encoder_id_for_control(
    control: str,
    inventory: list[dict[str, Any]] | None = None,
    profile_controls: list[dict[str, Any]] | None = None,
) -> int | None:
    """Encoder id of a relative encoder: inventory first, then profile, then ``encoder.N``."""

    def valid(value: Any) -> bool:
        return is_integer(value) and value >= 1

    for item in inventory or []:
        if item.get("id") == control:
            if item.get("kind") == "relative-encoder" and valid(item.get("encoder_id")):
                return int(item["encoder_id"])
            break
    for item in profile_controls or []:
        if item.get("id") == control:
            if item.get("kind") == "relative-encoder" and valid(item.get("encoder_id")):
                return int(item["encoder_id"])
            break
    if control.startswith("encoder."):
        parsed = number(control[len("encoder.") :])
        if parsed is not None and is_integer(parsed) and parsed >= 1:
            return int(parsed)
    return None


# ---------------------------------------------------------------------------
# Bank offset


def bank_offset(config: Config | None, device: str, bank: int, bank_size: int) -> int:
    """Executor offset of ``bank``, mirroring ``playback_targets.resolve_target``."""

    if bank <= 1:
        return 0
    if device_bank_settings(config, device) is None:
        return 0
    if dig(layer_of(config, device, bank), "ma_page") is not None:
        return 0
    return (bank - 1) * bank_size


def raw_global_executor(effective: int, offset: int) -> int:
    """Executor to store in the global layer for ``effective`` shown in a bank with ``offset``."""

    raw = effective - offset
    if not is_integer(raw) or raw < 1:
        raise AssignmentError(
            "executor",
            f"Für globale Speicherung muss Executor mindestens {offset + 1} sein.",
        )
    return int(raw)
