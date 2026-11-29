"""Validate and write configuration changes, also across profile files."""

from __future__ import annotations

import copy
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Mapping

from ..config import parse_config
from ..config.profiles.files import fs_reader
from ..config.scenarios.files import fs_reader as scenario_fs_reader, parse_active
from .backups import load_backup
from .banks import compact_banks, drop_deprecated_profile_keys
from .commit import commit_prepared
from .compose import overlay, validated
from .fileset import read_current
from .paths import BackupError, ConfigPaths, ConfigWriteError, ensure_layout
from .routing import route_patch


def _clean_container(value: Any) -> Any:
    """Recursively strip ``None`` keys inside dicts contained in lists."""

    if isinstance(value, dict):
        return {str(k): _clean_container(v) for k, v in value.items() if v is not None}
    if isinstance(value, list):
        return [_clean_container(item) for item in value if item is not None]
    return value


def merge_patch(target: dict, patch: Mapping[str, Any]) -> dict:
    """Apply an RFC 7386 JSON merge patch to ``target`` in place."""

    for raw_key, value in patch.items():
        key = str(raw_key)
        if value is None:
            target.pop(key, None)
        elif isinstance(value, dict):
            existing = target.get(key)
            if not isinstance(existing, dict):
                existing = {}
                target[key] = existing
            merge_patch(existing, value)
        elif isinstance(value, list):
            target[key] = _clean_container(value)
        else:
            target[key] = value
    return target


def _apply_patch_to_table(table: Any, patch: Mapping[str, Any]) -> None:
    """Apply a merge patch to a tomlkit container, preserving comments."""

    import tomlkit

    for raw_key, value in patch.items():
        key = str(raw_key)
        if value is None:
            if key in table:
                del table[key]
        elif isinstance(value, dict):
            child = table.get(key)
            if (
                child is None
                or isinstance(child, (list, tuple))
                or not hasattr(child, "__setitem__")
            ):
                table[key] = tomlkit.table()
                child = table[key]
            _apply_patch_to_table(child, value)
        elif isinstance(value, list):
            table[key] = _clean_container(value)
        else:
            table[key] = value


@dataclass(frozen=True, slots=True)
class PreparedConfig:
    """A validated configuration that has not been written yet.

    ``files`` maps every file to its new text (the main file and the profile
    files that may change); ``remove`` lists profile files to delete afterwards.
    """

    candidate: Any
    files: Mapping[Path, str]
    remove: tuple[Path, ...] = ()


def _parse(text: str, label: str) -> Any:
    import tomlkit

    try:
        return tomlkit.parse(text)
    except Exception as exc:
        raise ConfigWriteError(f"{label}: ungültiges TOML: {exc}") from exc


def _active_override(patch: Mapping[str, Any]) -> Any:
    section = patch.get("scenario")
    if isinstance(section, Mapping) and "active" in section:
        return section["active"]
    return None


def _tables(docs: Mapping[str, Any]) -> dict[str, Any]:
    return {name: doc.unwrap() for name, doc in docs.items()}


def prepare_patch(
    paths: ConfigPaths,
    patch: Mapping[str, Any],
    *,
    owner: str | None = "ma2pi",
    validate: Callable[[dict[str, Any]], Any] | None = None,
) -> PreparedConfig:
    """Merge and validate ``patch`` without touching any file."""

    ensure_layout(paths, owner=owner)
    current = read_current(paths)
    main_doc = _parse(current.main, str(paths.config))
    file_docs = {
        name: _parse(text, f"{current.profiles_dir}/{name}")
        for name, text in current.files.items()
    }
    scenario_docs = {
        name: _parse(text, f"{current.scenarios_dir}/{name}")
        for name, text in current.scenario_files.items()
    }
    merged, sources, scenarios = overlay(
        main_doc.unwrap(),
        current,
        _tables(file_docs),
        _tables(scenario_docs),
        active_override=_active_override(patch),
    )
    patch = drop_deprecated_profile_keys(compact_banks(patch, merged))
    candidate = merge_patch(copy.deepcopy(merged), patch)
    result = validated(
        validate,
        candidate,
        profiles_dir=current.profiles_dir,
        sources=_after(sources, patch),
        scenarios_dir=current.scenarios_dir,
        scenarios=scenarios,
    )

    write_active = None
    if current.scenarios_dir is not None:
        raw_main = main_doc.unwrap()
        write_active = (
            parse_active(raw_main["scenario"]) if "scenario" in raw_main else None
        )
    main_patch, file_patches, occupancy = route_patch(
        patch, sources, active_scenario=write_active
    )
    _apply_patch_to_table(main_doc, main_patch)
    rendered_main = _dumps(main_doc)
    rendered: dict[str, str] = {}
    removed: list[str] = []
    for name, file_patch in file_patches.items():
        file_name = f"{name}.toml"
        if file_patch is None:
            removed.append(file_name)
            continue
        _apply_patch_to_table(file_docs[file_name], file_patch)
        rendered[file_name] = _dumps(file_docs[file_name])
    occupancy_name = None
    occupancy_text = None
    if occupancy is not None and write_active is not None:
        occupancy_name = f"{write_active}.toml"
        _apply_patch_to_table(scenario_docs[occupancy_name], occupancy)
        occupancy_text = _dumps(scenario_docs[occupancy_name])

    reparsed_files = {
        name: tomllib.loads(rendered.get(name, text))
        for name, text in current.files.items()
        if name not in removed
    }
    reparsed_scenarios = {
        name: tomllib.loads(occupancy_text)
        if name == occupancy_name and occupancy_text is not None
        else tomllib.loads(text)
        for name, text in current.scenario_files.items()
    }
    reparsed, new_sources, new_scenarios = overlay(
        tomllib.loads(rendered_main), current, reparsed_files, reparsed_scenarios
    )
    result = validated(
        validate,
        reparsed,
        profiles_dir=current.profiles_dir,
        sources=new_sources,
        scenarios_dir=current.scenarios_dir,
        scenarios=new_scenarios,
    )

    files: dict[Path, str] = {paths.config: rendered_main}
    remove: tuple[Path, ...] = ()
    if current.profiles_dir is not None:
        directory = paths.config.parent / current.profiles_dir
        files.update({directory / name: text for name, text in rendered.items()})
        remove = tuple(directory / name for name in removed)
    if (
        occupancy_name is not None
        and occupancy_text is not None
        and current.scenarios_dir is not None
    ):
        files[paths.config.parent / current.scenarios_dir / occupancy_name] = (
            occupancy_text
        )
    return PreparedConfig(candidate=result, files=files, remove=remove)


def _after(sources: Mapping[str, str], patch: Mapping[str, Any]) -> dict[str, str]:
    """Sources minus profiles the patch deletes (for error locations)."""

    profiles = patch.get("profiles")
    if not isinstance(profiles, Mapping):
        return dict(sources)
    return {
        name: file
        for name, file in sources.items()
        if profiles.get(name, True) is not None
    }


def _dumps(document: Any) -> str:
    import tomlkit

    return tomlkit.dumps(document)


def _surplus(directory: Path, keep: Mapping[str, str]) -> tuple[Path, ...]:
    if not directory.is_dir():
        return ()
    return tuple(
        entry
        for entry in sorted(directory.glob("*.toml"))
        if entry.is_file() and entry.name not in keep
    )


def prepare_restore(paths: ConfigPaths, backup_id: str) -> PreparedConfig:
    """Validate backup ``backup_id`` and plan how it replaces the active files."""

    snapshot, kind = load_backup(paths, backup_id)
    try:
        raw = tomllib.loads(snapshot.main)
        if kind == "set":
            profiles = {
                name: tomllib.loads(text) for name, text in snapshot.files.items()
            }
            scenarios = {
                name: tomllib.loads(text)
                for name, text in snapshot.scenario_files.items()
            }
            reader: Callable[[str], Any] = lambda _directory: profiles
            scenario_reader: Callable[[str], Any] = lambda _directory: scenarios
        else:
            reader = fs_reader(paths.config.parent)
            scenario_reader = scenario_fs_reader(paths.config.parent)
    except tomllib.TOMLDecodeError as exc:
        raise BackupError(
            f"Backup {backup_id!r} ist kein gültiges TOML: {exc}"
        ) from exc
    candidate = parse_config(
        raw,
        source_path=str(paths.config),
        read_profile_files=reader,
        read_scenario_files=scenario_reader,
    )

    files = {paths.config: snapshot.main}
    remove: list[Path] = []
    if kind == "set" and snapshot.profiles_dir is not None:
        directory = paths.config.parent / snapshot.profiles_dir
        files.update({directory / name: text for name, text in snapshot.files.items()})
        remove.extend(_surplus(directory, snapshot.files))
    if kind == "set" and snapshot.scenarios_dir is not None:
        directory = paths.config.parent / snapshot.scenarios_dir
        files.update(
            {directory / name: text for name, text in snapshot.scenario_files.items()}
        )
        remove.extend(_surplus(directory, snapshot.scenario_files))
    return PreparedConfig(candidate=candidate, files=files, remove=tuple(remove))


def apply_patch(
    paths: ConfigPaths,
    patch: Mapping[str, Any],
    *,
    owner: str | None = "ma2pi",
    validate: Callable[[dict[str, Any]], Any] | None = None,
) -> Any:
    """Merge ``patch`` into the active config and write it atomically."""

    prepared = prepare_patch(paths, patch, owner=owner, validate=validate)
    commit_prepared(paths, prepared, owner=owner)
    return prepared.candidate
