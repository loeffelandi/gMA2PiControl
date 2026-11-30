"""Mapping tools: read, check, assign and clear what a control does.

The resolution and the patches come from ``ma2pi.mcp.assignment``, the Python
counterpart of the device tab's model, so a control ends up with exactly the
same configuration whether the UI or an agent set it.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from ...config import ConfigError
from ...web.serialize import redacted_config
from ..assignment import (
    ACTIONS,
    SOURCE_LABELS,
    AssignmentError,
    ControlRef,
    Scope,
    assignment_from_arguments,
    assignment_view,
    bank_numbers,
    build_assign_patch,
    build_delete_patch,
    conflict_view,
    encoder_id_for_control,
    has_entry_in,
    resolve_assignment,
    tool_field,
)
from ..boundary import new_commands
from ..context import ToolContext
from ..protocol import Tool, ToolError
from ..writing import check_generation, check_write_allowed, commit, expected_generation_of
from .common import device_summaries, with_scenario

_KINDS = frozenset({"button", "fader", "poti", "encoder", "relative-encoder"})

_TARGET_PROPERTIES: dict[str, Any] = {
    "device": {"type": "string", "description": "Gerätename aus ma2pi_controls."},
    "control": {"type": "string", "description": "Control-Name des Geräts aus ma2pi_controls."},
    "scope": {
        "type": "string",
        "enum": ["global", "bank"],
        "description": (
            "global: der Eintrag gilt in allen Bänken, die keinen eigenen haben. "
            "bank: nur in der Bank, die mit bank angegeben wird."
        ),
    },
    "bank": {"type": "integer", "minimum": 1, "description": "Banknummer ab 1 (bei scope=bank)."},
}

_ACTION_PROPERTIES: dict[str, Any] = {
    "action": {
        "type": "string",
        "enum": list(ACTIONS),
        "description": (
            "hardkey: sendet einen Hardkey (hardkey). command: sendet eine freie MA-Befehlszeile "
            "(command, braucht mcp.allow_commands zum Speichern). screen_mode: Screen-Modus "
            "umschalten. screen: Screen wählen (screen). encoder_press: Encoder-Klick "
            "(encoder_press 1-4). executor: Playback-Ziel (page, executor, target, button, "
            "accelerated, transport). encoder: Attribut-Encoder (slot oder attribute, "
            "screen_encoder). modifier: Modifier-Taste (hardkey oder local), nur global."
        ),
    },
    "hardkey": {"type": "string", "description": "Hardkey-Name aus ma2pi_hardkeys."},
    "command": {"type": "string", "description": "Freie MA-Befehlszeile."},
    "screen": {"type": "integer", "minimum": 1},
    "encoder_press": {"type": "integer", "minimum": 1, "maximum": 4},
    "page": {
        "type": ["integer", "string"],
        "description": 'Page ab 1 oder "current". Wird so gespeichert, wie angegeben.',
    },
    "executor": {
        "type": "integer",
        "minimum": 1,
        "description": (
            "Executor ab 1. Wird so gespeichert, wie angegeben; der Bank-Offset gilt nur für "
            "geerbte globale Ziele und wird bei einem eigenen Bank-Eintrag nicht addiert."
        ),
    },
    "target": {"type": "string", "enum": ["button", "fader"], "description": "Standard: button."},
    "button": {"type": "integer", "enum": [1, 2, 3], "description": "Nur bei target=button, Standard 1."},
    "accelerated": {"type": "boolean", "description": "Nur für absolute Encoder mit target=fader."},
    "transport": {"type": "string", "enum": ["midi", "web"], "description": "Nur bei Tasten sinnvoll."},
    "slot": {"type": "integer", "minimum": 1, "description": "Attribut-Slot (action=encoder)."},
    "attribute": {"type": "string", "description": "Attributname statt slot (action=encoder)."},
    "screen_encoder": {
        "type": "integer",
        "description": "Screen-Encoder 5-10 zum Slot; 0 entfernt ihn (action=encoder, nur global).",
    },
    "local": {"type": "boolean", "description": "Lokaler Modifier (action=modifier)."},
    "replace_override_in": {
        "type": "integer",
        "minimum": 1,
        "description": (
            "Nur bei scope=global: ersetzt zugleich den eigenen Eintrag dieser Bank, damit die "
            "Änderung nicht hinter ihm verborgen bleibt."
        ),
    },
}


def mapping_tools(ctx: ToolContext) -> list[Tool]:
    """``mapping_get``, ``mapping_validate``, ``mapping_assign`` and ``mapping_clear``."""

    return [
        Tool(
            name="mapping_get",
            title="Belegung lesen",
            description=(
                "Liefert für ein Gerät und eine Bank, was jedes Control tut: Aktion und Ziel, "
                "Herkunft (Bank-Eintrag, global, geerbt, geerbt mit Bank-Offset, Default), den "
                "Bank-Offset und einen Vorrang-Konflikt zwischen Ebenen. Dieselbe Auflösung wie "
                "im Geräte-Tab. Optional auf ein Control beschränken. Liefert auch die "
                "Konfigurationsgeneration für die Schreibwerkzeuge."
            ),
            input_schema={
                "type": "object",
                "properties": {
                    "device": _TARGET_PROPERTIES["device"],
                    "bank": {
                        "type": "integer",
                        "minimum": 1,
                        "description": "Banknummer ab 1, Standard 1.",
                    },
                    "control": {
                        "type": "string",
                        "description": "Nur dieses Control liefern (Standard: alle).",
                    },
                },
                "required": ["device"],
                "additionalProperties": False,
            },
            handler=_get(ctx),
            read_only=True,
        ),
        Tool(
            name="mapping_validate",
            title="Belegung prüfen",
            description=(
                "Prüft eine Belegung, ohne zu schreiben (auch bei mcp.write = false). Gleiche "
                "Argumente wie mapping_assign, ohne expected_generation. Die Antwort nennt die "
                "bisherige und die künftige Belegung, ob ein eigener Eintrag ersetzt würde, "
                "welche Bänke die Änderung mit einem eigenen Eintrag verdecken und den Patch. "
                "Ein Command wird als gültig gemeldet; Speichern braucht dann mcp.allow_commands."
            ),
            input_schema=_assign_schema(with_generation=False),
            handler=_validate(ctx),
            read_only=True,
        ),
        Tool(
            name="mapping_assign",
            title="Belegung setzen",
            description=(
                "Weist einem Control im Scope global oder in einer Bank eine Aktion zu und "
                "speichert sie (braucht mcp.write). Erzeugt denselben Patch wie der Geräte-Tab; "
                "nicht benutzte Felder werden geleert, ein Wechsel der Aktion lässt keine "
                "Altfelder stehen. Erst mapping_validate aufrufen und expected_generation aus "
                "mapping_get oder ma2pi_status übergeben."
            ),
            input_schema=_assign_schema(with_generation=True),
            handler=_assign(ctx),
        ),
        Tool(
            name="mapping_clear",
            title="Belegung entfernen",
            description=(
                "Entfernt den eigenen Eintrag eines Controls im Scope global oder in einer Bank "
                "und speichert das (braucht mcp.write). Bei einem Bank-Eintrag gilt danach "
                "wieder das Geerbte. Gibt es keinen eigenen Eintrag, wird nichts geschrieben."
            ),
            input_schema={
                "type": "object",
                "properties": {
                    **{name: _TARGET_PROPERTIES[name] for name in ("device", "control", "scope", "bank")},
                    "expected_generation": _GENERATION,
                },
                "required": ["device", "control", "scope", "expected_generation"],
                "additionalProperties": False,
            },
            handler=_clear(ctx),
        ),
    ]


_GENERATION = {
    "type": "integer",
    "minimum": 0,
    "description": "Generation aus dem letzten Lesen; bei veraltetem Stand lehnt das Werkzeug ab.",
}


def _assign_schema(*, with_generation: bool) -> dict[str, Any]:
    properties = {**_TARGET_PROPERTIES, **_ACTION_PROPERTIES}
    required = ["device", "control", "scope", "action"]
    if with_generation:
        properties["expected_generation"] = _GENERATION
        required.append("expected_generation")
    return {
        "type": "object",
        "properties": properties,
        "required": required,
        "additionalProperties": False,
    }


# ---------------------------------------------------------------------------
# Devices and controls


@dataclass(frozen=True)
class _Device:
    name: str
    bank_size: int
    controls: dict[str, tuple[str, int | None]]


def _kind(value: Any, fallback: str) -> str:
    return value if value in _KINDS else fallback


def _control_table(controls: dict[str, Any]) -> dict[str, tuple[str, int | None]]:
    """Kind and encoder id of every control of a device, as the device tab lists them."""

    table: dict[str, tuple[str, int | None]] = {}
    inventory = controls.get("inventory") or []

    def add(control: Any, kind: str, hint: Any = None) -> None:
        if not isinstance(control, str) or not control or control in table:
            return
        encoder_id: int | None = None
        if kind == "relative-encoder":
            encoder_id = encoder_id_for_control(control, inventory, [])
            if encoder_id is None and isinstance(hint, int) and not isinstance(hint, bool) and hint >= 1:
                encoder_id = hint
        table[control] = (kind, encoder_id)

    for item in inventory:
        add(item.get("id"), _kind(item.get("kind"), "button"), item.get("encoder_id"))
    for entry in controls.get("values") or []:
        add(entry.get("control"), _kind(entry.get("kind"), "fader"))
    for group in ("keys", "notes"):
        for entry in controls.get(group) or []:
            add(entry.get("control"), "button")
    for entry in [*(controls.get("encoders") or []), *(controls.get("midi_encoders") or [])]:
        ident = entry.get("id")
        add(entry.get("control") or (f"encoder.{ident}" if ident is not None else ""), "relative-encoder", ident)
    for bank in controls.get("banks") or []:
        for control in (bank.get("notes") or {}).values():
            add(control, "button")
    return table


def _device(ctx: ToolContext, arguments: dict[str, Any]) -> _Device:
    name = arguments.get("device")
    summaries = {summary["name"]: summary for summary in device_summaries(ctx)}
    if not isinstance(name, str) or name not in summaries:
        known = ", ".join(summaries) or "keine"
        raise ToolError(f"device: unbekanntes Gerät {name!r}. Bekannt: {known}.")
    summary = summaries[name]
    return _Device(
        name=name,
        bank_size=int(summary.get("bank_size") or 1),
        controls=_control_table(summary.get("controls") or {}),
    )


def _ref(device: _Device, arguments: dict[str, Any]) -> ControlRef:
    control = arguments.get("control")
    if not isinstance(control, str) or control not in device.controls:
        known = ", ".join(device.controls)
        raise ToolError(f"control: unbekanntes Control {control!r} am Gerät {device.name}. Bekannt: {known}.")
    kind, encoder_id = device.controls[control]
    return ControlRef(device.name, control, kind, encoder_id, device.bank_size)


def _bank(arguments: dict[str, Any], *, default: int | None = None) -> int:
    value = arguments.get("bank", default)
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ToolError("bank: eine ganze Zahl ab 1 angeben.")
    return value


def _scope(device: _Device, arguments: dict[str, Any]) -> Scope:
    scope = arguments.get("scope")
    if scope == "global":
        if arguments.get("bank") is not None:
            raise ToolError("bank: bei scope=global nicht angeben.")
        return Scope.global_()
    if scope == "bank":
        return Scope.in_bank(device.name, _bank(arguments))
    raise ToolError("scope: global oder bank angeben.")


def _scope_view(scope: Scope) -> dict[str, Any]:
    return {"type": "bank", "bank": scope.bank} if scope.is_bank else {"type": "global"}


def _scope_text(scope: Scope) -> str:
    return f"Bank {scope.bank}" if scope.is_bank else "global"


# ---------------------------------------------------------------------------
# Views


def _effective(data: dict[str, Any], scope: Scope, ref: ControlRef) -> dict[str, Any]:
    resolved = resolve_assignment(data, scope, ref)
    return {
        "assignment": assignment_view(resolved["assignment"]),
        "source": resolved["source"],
        "source_label": SOURCE_LABELS[resolved["source"]],
        "offset": resolved["offset"],
        "conflict": conflict_view(resolved["conflict"]),
    }


def _row(data: dict[str, Any], scope: Scope, device: _Device, control: str) -> dict[str, Any]:
    kind, encoder_id = device.controls[control]
    ref = ControlRef(device.name, control, kind, encoder_id, device.bank_size)
    row: dict[str, Any] = {"control": control, "kind": kind}
    if encoder_id is not None:
        row["encoder_id"] = encoder_id
    row.update(_effective(data, scope, ref))
    row["bank_entry"] = scope.is_bank and has_entry_in(data, scope, ref)
    row["global_entry"] = has_entry_in(data, Scope.global_(), ref)
    return row


def _get(ctx: ToolContext) -> Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]:
    async def handle(arguments: dict[str, Any]) -> dict[str, Any]:
        device = _device(ctx, arguments)
        bank = _bank(arguments, default=1)
        scope = Scope.in_bank(device.name, bank)
        wanted = arguments.get("control")
        if wanted is not None:
            _ref(device, arguments)  # unknown control: error with the known names
        data = redacted_config(ctx.config)
        controls = [wanted] if wanted is not None else list(device.controls)
        return with_scenario(
            ctx,
            {
                "device": device.name,
                "bank": bank,
                "bank_size": device.bank_size,
                "generation": ctx.generation,
                "controls": [_row(data, scope, device, control) for control in controls],
            },
        )

    return handle


# ---------------------------------------------------------------------------
# Plans


@dataclass(frozen=True)
class _Plan:
    data: dict[str, Any]
    device: _Device
    ref: ControlRef
    scope: Scope
    patch: dict[str, Any]
    action: str
    replace_bank: int | None

    @property
    def target(self) -> str:
        return f"{self.device.name} {self.ref.control} {_scope_text(self.scope)}"


def _fail(action: str, error: AssignmentError) -> ToolError:
    return ToolError(f"{tool_field(action, error.field)}: {error.message}")


def _plan_assign(ctx: ToolContext, arguments: dict[str, Any]) -> _Plan:
    device = _device(ctx, arguments)
    ref = _ref(device, arguments)
    scope = _scope(device, arguments)
    action = str(arguments.get("action"))
    try:
        assignment = assignment_from_arguments(arguments)
    except AssignmentError as error:
        raise _fail(action, error) from error
    if action == "modifier" and scope.is_bank:
        raise ToolError("scope: Ein Modifier gilt nur global, nicht in einer Bank.")
    replace_bank = arguments.get("replace_override_in")
    replace: Scope | None = None
    if replace_bank is not None:
        if scope.is_bank:
            raise ToolError("replace_override_in: nur bei scope=global.")
        if isinstance(replace_bank, bool) or not isinstance(replace_bank, int) or replace_bank < 1:
            raise ToolError("replace_override_in: eine ganze Zahl ab 1 angeben.")
        replace = Scope.in_bank(device.name, replace_bank)
    data = redacted_config(ctx.config)
    try:
        patch = build_assign_patch(data, scope, ref, assignment, replace)
    except AssignmentError as error:
        raise _fail(action, error) from error
    return _Plan(data, device, ref, scope, patch, action, replace.bank if replace else None)


def _hidden_by_banks(plan: _Plan) -> list[int]:
    """Banks whose own entry keeps a global write from showing up in them."""

    if plan.scope.is_bank or plan.action == "modifier":
        return []
    return [
        bank
        for bank in bank_numbers(plan.data, plan.device.name)
        if bank != plan.replace_bank
        and has_entry_in(plan.data, Scope.in_bank(plan.device.name, bank), plan.ref)
    ]


def _validate_patch(ctx: ToolContext, patch: dict[str, Any]) -> Any:
    try:
        return ctx.store.validate(patch)
    except (ConfigError, ValueError) as exc:
        raise ToolError(f"Ungültig: {exc}") from exc


def _validate(ctx: ToolContext) -> Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]:
    async def handle(arguments: dict[str, Any]) -> dict[str, Any]:
        plan = _plan_assign(ctx, arguments)
        candidate = _validate_patch(ctx, plan.patch)
        notes: list[str] = []
        added = new_commands(ctx.config, candidate)
        if added and not ctx.config.mcp.allow_commands:
            notes.append(
                "Gültig. Speichern braucht mcp.allow_commands, denn das ist eine freie MA-Befehlszeile."
            )
        if not ctx.config.mcp.write:
            notes.append("mcp.write ist aus: gespeichert wird erst nach dem Einschalten.")
        hidden = _hidden_by_banks(plan)
        if hidden:
            banks = ", ".join(str(bank) for bank in hidden)
            notes.append(
                f"Bank {banks} hat für dieses Control einen eigenen Eintrag und verdeckt die "
                "globale Belegung. replace_override_in ersetzt den Eintrag einer Bank."
            )
        return with_scenario(
            ctx,
            {
                "valid": True,
                "generation": ctx.generation,
                "device": plan.device.name,
                "control": plan.ref.control,
                "scope": _scope_view(plan.scope),
                "before": _effective(plan.data, plan.scope, plan.ref),
                "replaces_entry": has_entry_in(plan.data, plan.scope, plan.ref),
                "after": _effective(redacted_config(candidate), plan.scope, plan.ref),
                "hidden_by_banks": hidden,
                "notes": notes,
                "patch": plan.patch,
            },
        )

    return handle


def _assign(ctx: ToolContext) -> Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]:
    async def handle(arguments: dict[str, Any]) -> dict[str, Any]:
        check_write_allowed(ctx)
        generation = expected_generation_of(arguments)
        plan = _plan_assign(ctx, arguments)
        result = await commit(
            ctx,
            tool="mapping_assign",
            target=plan.target,
            patch=plan.patch,
            expected_generation=generation,
        )
        return _saved(ctx, plan, result["generation"], hidden=_hidden_by_banks(plan))

    return handle


def _clear(ctx: ToolContext) -> Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]:
    async def handle(arguments: dict[str, Any]) -> dict[str, Any]:
        check_write_allowed(ctx)
        generation = expected_generation_of(arguments)
        device = _device(ctx, arguments)
        ref = _ref(device, arguments)
        scope = _scope(device, arguments)
        data = redacted_config(ctx.config)
        plan = _Plan(data, device, ref, scope, build_delete_patch(data, scope, ref), "clear", None)
        if not has_entry_in(data, scope, ref):
            check_generation(ctx, generation)
            return with_scenario(
                ctx,
                {
                    "saved": False,
                    "generation": ctx.generation,
                    "device": device.name,
                    "control": ref.control,
                    "scope": _scope_view(scope),
                    "note": (
                        f"Kein eigener Eintrag für {ref.control} ({_scope_text(scope)}): "
                        "nichts entfernt."
                    ),
                },
            )
        result = await commit(
            ctx,
            tool="mapping_clear",
            target=plan.target,
            patch=plan.patch,
            expected_generation=generation,
        )
        return _saved(ctx, plan, result["generation"], hidden=[])

    return handle


def _saved(ctx: ToolContext, plan: _Plan, generation: int, *, hidden: list[int]) -> dict[str, Any]:
    return with_scenario(
        ctx,
        {
            "saved": True,
            "generation": generation,
            "device": plan.device.name,
            "control": plan.ref.control,
            "scope": _scope_view(plan.scope),
            "now": _effective(redacted_config(ctx.config), plan.scope, plan.ref),
            "hidden_by_banks": hidden,
            "patch": plan.patch,
        },
    )
