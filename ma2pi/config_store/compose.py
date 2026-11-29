"""Build the merged raw view of a configuration made of several files."""

from __future__ import annotations

import dataclasses
from typing import Any, Callable, Mapping

from ..config.errors import ConfigError
from ..config.profiles.files import locate_error, merge_profile_files
from ..config.scenarios.files import (
    ScenarioMerge,
    locate_error as locate_scenario_error,
    merge_scenario_files,
)
from ..config.scenarios.model import ScenarioSettings
from .fileset import FileSet

_STRIP = frozenset({"profiles_dir", "scenarios_dir", "scenario", "scenarios"})


def overlay(
    main: Mapping[str, Any],
    snapshot: FileSet,
    profile_tables: Mapping[str, Mapping[str, Any]],
    scenario_tables: Mapping[str, Mapping[str, Any]],
    *,
    active_override: Any = None,
) -> tuple[dict[str, Any], dict[str, str], ScenarioMerge | None]:
    """Inline profile files and the active scenario; strip directory keys."""

    data = dict(main)
    sources: dict[str, str] = {}
    if snapshot.profiles_dir is not None:
        data, sources = merge_profile_files(data, snapshot.profiles_dir, profile_tables)
        data.pop("profiles_dir", None)
    scenarios = None
    if snapshot.scenarios_dir is not None:
        scenarios = merge_scenario_files(
            data,
            snapshot.scenarios_dir,
            scenario_tables,
            active_override=active_override,
        )
        data = scenarios.data
    else:
        data.pop("scenario", None)
    return data, sources, scenarios


def stripped(raw: Mapping[str, Any]) -> dict[str, Any]:
    """Drop origin keys so ``parse_config`` sees a classic monolith."""

    return {key: value for key, value in raw.items() if key not in _STRIP}


def validated(
    validate: Callable[[dict[str, Any]], Any] | None,
    raw: dict[str, Any],
    *,
    profiles_dir: str | None,
    sources: Mapping[str, str],
    scenarios_dir: str | None,
    scenarios: ScenarioMerge | None,
) -> Any:
    """Run ``validate`` on the stripped table and restore origin metadata."""

    if validate is None:
        return raw
    try:
        result = validate(stripped(raw))
    except ConfigError as exc:
        located = locate_error(exc, sources)
        if scenarios is not None:
            located = locate_scenario_error(
                located, scenarios.sources, scenarios.active
            )
        if located is exc:
            raise
        raise located from exc
    if not hasattr(result, "profile_files"):
        return result
    updates: dict[str, Any] = {}
    if profiles_dir is not None:
        updates["profiles_dir"] = profiles_dir
        updates["profile_files"] = dict(sources)
    if scenarios_dir is not None and scenarios is not None:
        updates["scenarios_dir"] = scenarios_dir
        updates["scenario_files"] = dict(scenarios.sources)
        updates["scenarios"] = scenarios.infos
        updates["scenario"] = ScenarioSettings(active=scenarios.active)
    return dataclasses.replace(result, **updates) if updates else result
