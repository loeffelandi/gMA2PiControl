"""Validate and write configuration changes, also across profile files."""

from __future__ import annotations

import copy
import dataclasses
import logging
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Mapping

from ..config import ConfigError, parse_config
from ..config.graphs import check_graph_deletions
from ..config.profiles.files import fs_reader, locate_error, merge_profile_files
from .backups import backup_before_write, load_backup
from .banks import compact_banks, drop_deprecated_profile_keys
from .fileset import read_current
from .paths import (
    CONFIG_MODE,
    DIR_MODE,
    PASSWORD_MODE,
    BackupError,
    ConfigPaths,
    ConfigWriteError,
    _apply,
    _atomic_write,
    ensure_layout,
)
from .routing import route_patch

LOGGER = logging.getLogger("ma2pi.config_store")

Writer = Callable[[Path, str, int, "str | None"], None]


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
            if child is None or isinstance(child, (list, tuple)) or not hasattr(
                child, "__setitem__"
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


def _merged(
    main: Mapping[str, Any], profiles_dir: str | None, files: Mapping[str, Mapping[str, Any]]
) -> tuple[dict[str, Any], dict[str, str]]:
    """Merged raw view (no ``profiles_dir``) and ``profile -> file``."""

    if profiles_dir is None:
        return dict(main), {}
    merged, sources = merge_profile_files(main, profiles_dir, files)
    merged.pop("profiles_dir", None)
    return merged, sources


def _validated(
    validate: Callable[[dict[str, Any]], Any] | None,
    raw: dict[str, Any],
    profiles_dir: str | None,
    sources: Mapping[str, str],
) -> Any:
    if validate is None:
        return raw
    try:
        result = validate(raw)
    except ConfigError as exc:
        located = locate_error(exc, sources)
        if located is exc:
            raise
        raise located from exc
    if profiles_dir is not None and hasattr(result, "profile_files"):
        return dataclasses.replace(
            result, profiles_dir=profiles_dir, profile_files=dict(sources)
        )
    return result


def prepare_patch(
    paths: ConfigPaths,
    patch: Mapping[str, Any],
    *,
    owner: str | None = "ma2pi",
    validate: Callable[[dict[str, Any]], Any] | None = None,
    allow_remove_standard: bool = False,
) -> PreparedConfig:
    """Merge and validate ``patch`` without touching any file."""

    ensure_layout(paths, owner=owner)
    current = read_current(paths)
    main_doc = _parse(current.main, str(paths.config))
    file_docs = {name: _parse(text, f"{current.profiles_dir}/{name}") for name, text in current.files.items()}
    merged, sources = _merged(
        main_doc.unwrap(), current.profiles_dir, {n: d.unwrap() for n, d in file_docs.items()}
    )
    patch = drop_deprecated_profile_keys(compact_banks(patch, merged))
    candidate = merge_patch(copy.deepcopy(merged), patch)
    check_graph_deletions(merged, candidate, allow_remove_standard=allow_remove_standard)
    result = _validated(validate, candidate, current.profiles_dir, _after(sources, patch))

    main_patch, file_patches = route_patch(patch, sources)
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

    reparsed_files = {
        name: tomllib.loads(rendered.get(name, text))
        for name, text in current.files.items()
        if name not in removed
    }
    reparsed, new_sources = _merged(tomllib.loads(rendered_main), current.profiles_dir, reparsed_files)
    result = _validated(validate, reparsed, current.profiles_dir, new_sources)

    files: dict[Path, str] = {paths.config: rendered_main}
    if current.profiles_dir is not None:
        directory = paths.config.parent / current.profiles_dir
        files.update({directory / name: text for name, text in rendered.items()})
        remove = tuple(directory / name for name in removed)
    else:
        remove = ()
    return PreparedConfig(candidate=result, files=files, remove=remove)


def _after(sources: Mapping[str, str], patch: Mapping[str, Any]) -> dict[str, str]:
    """Sources minus profiles the patch deletes (for error locations)."""

    profiles = patch.get("profiles")
    if not isinstance(profiles, Mapping):
        return dict(sources)
    return {name: file for name, file in sources.items() if profiles.get(name, True) is not None}


def _dumps(document: Any) -> str:
    import tomlkit

    return tomlkit.dumps(document)


def prepare_restore(paths: ConfigPaths, backup_id: str) -> PreparedConfig:
    """Validate backup ``backup_id`` and plan how it replaces the active files."""

    snapshot, kind = load_backup(paths, backup_id)
    try:
        raw = tomllib.loads(snapshot.main)
        if kind == "set":
            texts = {name: tomllib.loads(text) for name, text in snapshot.files.items()}
            reader: Callable[[str], Any] = lambda _directory: texts
        else:
            reader = fs_reader(paths.config.parent)
    except tomllib.TOMLDecodeError as exc:
        raise BackupError(f"Backup {backup_id!r} ist kein gültiges TOML: {exc}") from exc
    candidate = parse_config(raw, source_path=str(paths.config), read_profile_files=reader)

    files = {paths.config: snapshot.main}
    remove: tuple[Path, ...] = ()
    if kind == "set" and snapshot.profiles_dir is not None:
        directory = paths.config.parent / snapshot.profiles_dir
        files.update({directory / name: text for name, text in snapshot.files.items()})
        if directory.is_dir():
            remove = tuple(
                entry
                for entry in sorted(directory.glob("*.toml"))
                if entry.is_file() and entry.name not in snapshot.files
            )
    return PreparedConfig(candidate=candidate, files=files, remove=remove)


def commit_prepared(
    paths: ConfigPaths,
    prepared: PreparedConfig,
    *,
    owner: str | None = "ma2pi",
    writer: Writer = _atomic_write,
) -> None:
    """Back up the complete old state, then replace the files one by one.

    Profile files are written first and ``config.toml`` last; each replacement is
    atomic.  Files whose text does not change are not touched.
    """

    current = read_current(paths)
    backup_before_write(paths, current, owner=owner)

    def unchanged(path: Path, text: str) -> bool:
        try:
            return path.read_text(encoding="utf-8") == text
        except OSError:
            return False

    profile_files = sorted(path for path in prepared.files if path != paths.config)
    for path in profile_files:
        if unchanged(path, prepared.files[path]):
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        _apply(path.parent, DIR_MODE, owner)
        writer(path, prepared.files[path], CONFIG_MODE, owner)
        LOGGER.info("Profildatei atomar geschrieben: %s", path)
    main_text = prepared.files[paths.config]
    if not unchanged(paths.config, main_text):
        writer(paths.config, main_text, CONFIG_MODE, owner)
        LOGGER.info("Konfiguration atomar geschrieben: %s", paths.config)
    for path in prepared.remove:
        path.unlink(missing_ok=True)
        LOGGER.info("Profildatei entfernt: %s", path)


def apply_patch(
    paths: ConfigPaths,
    patch: Mapping[str, Any],
    *,
    owner: str | None = "ma2pi",
    validate: Callable[[dict[str, Any]], Any] | None = None,
    allow_remove_standard: bool = False,
) -> Any:
    """Merge ``patch`` into the active config and write it atomically."""

    prepared = prepare_patch(
        paths,
        patch,
        owner=owner,
        validate=validate,
        allow_remove_standard=allow_remove_standard,
    )
    commit_prepared(paths, prepared, owner=owner)
    return prepared.candidate


def write_password(paths: ConfigPaths, password: str, *, owner: str | None = "ma2pi") -> None:
    """Write the MA2 password to the state directory with ``0600``."""

    ensure_layout(paths, owner=owner)
    _atomic_write(paths.password, f"{password}\n", PASSWORD_MODE, owner)
    LOGGER.info("MA2-Passwort aktualisiert: %s", paths.password)
