"""Scenario fileset operations: copy, title, delete, restore, list, convert.

These functions prepare a ``PreparedConfig`` and, when given a store, apply it
through the same write path as ``ConfigStore.apply`` (backup, generation,
``config`` event).  HTTP routes live in group 3.
"""

from __future__ import annotations

import tomllib
from typing import Any, Callable, Mapping

from ..config import AppConfig, ConfigError, parse_config
from ..config.scenarios.files import check_scenario_id
from .compose import overlay
from .convert import ScenarioConflict, prepare_convert
from .fileset import read_current
from .patch import PreparedConfig, _dumps, _parse
from .paths import ConfigPaths

Validate = Callable[[dict[str, Any]], Any]


def scenario_state(config: AppConfig, generation: int = 0) -> dict[str, Any]:
    """Body of ``GET /api/scenarios``."""

    return {
        "managed": config.scenarios_dir is not None,
        "active": config.scenario.active,
        "generation": generation,
        "scenarios": [
            {"id": item.id, "title": item.title} for item in config.scenarios
        ],
    }


def _require_managed(current) -> str:
    if current.scenarios_dir is None:
        raise ConfigError(
            "scenarios_dir", "die Konfiguration ist nicht in Szenarien aufgeteilt"
        )
    return current.scenarios_dir


def _parse_id(value: str, path: str) -> str:
    try:
        return check_scenario_id(value, path)
    except ConfigError:
        raise ConfigError(path, "ungültige Kennung") from None


def _validate_set(
    paths: ConfigPaths,
    current,
    main_text: str,
    scenario_texts: Mapping[str, str],
    *,
    validate: Validate | None,
) -> AppConfig:
    tables = {name: tomllib.loads(text) for name, text in scenario_texts.items()}
    raw = tomllib.loads(main_text)
    candidate = parse_config(
        raw,
        source_path=str(paths.config),
        read_profile_files=lambda _d: {
            n: tomllib.loads(t) for n, t in current.files.items()
        },
        read_scenario_files=lambda _d: tables,
    )
    if validate is not None:
        merged, _, _ = overlay(
            raw,
            current,
            {n: tomllib.loads(t) for n, t in current.files.items()},
            tables,
        )
        validate(merged)
    return candidate


def prepare_create_scenario(
    paths: ConfigPaths,
    scenario_id: str,
    title: str,
    copy_from: str | None = None,
    *,
    validate: Validate | None = None,
) -> PreparedConfig:
    """Copy an existing scenario file under a new id."""

    current = read_current(paths)
    directory = _require_managed(current)
    new_id = _parse_id(scenario_id, "id")
    if not title or not str(title).strip():
        raise ConfigError("title", "darf nicht leer sein")
    name = f"{new_id}.toml"
    if name in current.scenario_files:
        raise ScenarioConflict(
            "scenario_exists", "Ein Szenario mit dieser Kennung gibt es schon."
        )
    source_id = copy_from or tomllib.loads(current.main)["scenario"]["active"]
    source_name = f"{source_id}.toml"
    if source_name not in current.scenario_files:
        raise ConfigError("copy_from", "dieses Szenario gibt es nicht")
    doc = _parse(current.scenario_files[source_name], f"{directory}/{source_name}")
    scenario = doc.setdefault("scenario", {})
    scenario["title"] = str(title).strip()
    text = _dumps(doc)
    texts = {**current.scenario_files, name: text}
    candidate = _validate_set(paths, current, current.main, texts, validate=validate)
    target = paths.config.parent / directory / name
    return PreparedConfig(
        candidate=candidate, files={paths.config: current.main, target: text}
    )


def prepare_set_title(
    paths: ConfigPaths,
    scenario_id: str,
    title: str,
    *,
    validate: Validate | None = None,
) -> PreparedConfig:
    current = read_current(paths)
    directory = _require_managed(current)
    name = f"{_parse_id(scenario_id, 'id')}.toml"
    if name not in current.scenario_files:
        raise ConfigError("id", "dieses Szenario gibt es nicht")
    if not title or not str(title).strip():
        raise ConfigError("title", "darf nicht leer sein")
    doc = _parse(current.scenario_files[name], f"{directory}/{name}")
    scenario = doc.setdefault("scenario", {})
    scenario["title"] = str(title).strip()
    text = _dumps(doc)
    texts = {**current.scenario_files, name: text}
    candidate = _validate_set(paths, current, current.main, texts, validate=validate)
    target = paths.config.parent / directory / name
    return PreparedConfig(
        candidate=candidate, files={paths.config: current.main, target: text}
    )


def prepare_delete_scenario(
    paths: ConfigPaths,
    scenario_id: str,
    *,
    validate: Validate | None = None,
) -> PreparedConfig:
    current = read_current(paths)
    directory = _require_managed(current)
    delete_id = _parse_id(scenario_id, "id")
    name = f"{delete_id}.toml"
    if name not in current.scenario_files:
        raise ConfigError("id", "dieses Szenario gibt es nicht")
    if len(current.scenario_files) <= 1:
        raise ScenarioConflict(
            "scenario_last", "Das letzte Szenario kann nicht gelöscht werden."
        )
    active = tomllib.loads(current.main)["scenario"]["active"]
    if delete_id == active:
        raise ScenarioConflict(
            "scenario_active", "Das aktive Szenario kann nicht gelöscht werden."
        )
    texts = {n: t for n, t in current.scenario_files.items() if n != name}
    candidate = _validate_set(paths, current, current.main, texts, validate=validate)
    target = paths.config.parent / directory / name
    return PreparedConfig(
        candidate=candidate, files={paths.config: current.main}, remove=(target,)
    )


def packaged_standard() -> str:
    """Shipped default ``standard.toml`` (package data)."""

    from importlib.resources import files

    return files("ma2pi.defaults").joinpath("standard.toml").read_text(encoding="utf-8")


def prepare_restore_standard(
    paths: ConfigPaths, *, validate: Validate | None = None, source: str | None = None
) -> PreparedConfig:
    """Replace ``standard.toml`` with the packaged default after validation."""

    current = read_current(paths)
    directory = _require_managed(current)
    text = source if source is not None else packaged_standard()
    tomllib.loads(text)
    texts = {**current.scenario_files, "standard.toml": text}
    candidate = _validate_set(paths, current, current.main, texts, validate=validate)
    target = paths.config.parent / directory / "standard.toml"
    return PreparedConfig(
        candidate=candidate, files={paths.config: current.main, target: text}
    )


async def _apply(store: Any, prepared: PreparedConfig) -> dict[str, Any]:
    await store.apply_prepared(prepared)
    return scenario_state(store.config, store.generation)


async def convert_to_scenarios(store: Any) -> dict[str, Any]:
    return await _apply(store, prepare_convert(store._paths, validate=store._validate))


async def create_scenario(
    store: Any, scenario_id: str, title: str, copy_from: str | None = None
) -> dict[str, Any]:
    prepared = prepare_create_scenario(
        store._paths, scenario_id, title, copy_from, validate=store._validate
    )
    return await _apply(store, prepared)


async def set_scenario_title(
    store: Any, scenario_id: str, title: str
) -> dict[str, Any]:
    return await _apply(
        store,
        prepare_set_title(store._paths, scenario_id, title, validate=store._validate),
    )


async def delete_scenario(store: Any, scenario_id: str) -> dict[str, Any]:
    return await _apply(
        store,
        prepare_delete_scenario(store._paths, scenario_id, validate=store._validate),
    )


async def restore_standard(store: Any) -> dict[str, Any]:
    return await _apply(
        store, prepare_restore_standard(store._paths, validate=store._validate)
    )
