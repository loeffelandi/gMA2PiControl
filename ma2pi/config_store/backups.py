"""Configuration backups: single files or, with ``profiles_dir``, whole sets.

``config-<stamp>.toml`` is a single file (configuration without profile files);
``config-<stamp>/`` is a set holding ``config.toml`` and the profile files under
their ``profiles_dir`` name.  ``last-good.toml`` / ``last-good/`` follow the same
rule.  Rotation counts backups, a set counts as one.
"""

from __future__ import annotations

import logging
import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

from .fileset import FileSet, read_current, read_files
from .paths import (
    CONFIG_MODE,
    DIR_MODE,
    BackupError,
    ConfigPaths,
    ConfigWriteError,
    _apply,
    _atomic_write,
    ensure_layout,
    profiles_dir_in,
    scenarios_dir_in,
)

LOGGER = logging.getLogger("ma2pi.config_store")

#: How many timestamped backups are kept; ``last-good`` is separate.
MAX_BACKUPS = 20
LAST_GOOD = "last-good.toml"
LAST_GOOD_SET = "last-good"
SET_MAIN = "config.toml"

_BACKUP_RE = re.compile(
    r"^(?P<stem>.+)-(?P<stamp>\d{8}-\d{6})(?:-(?P<seq>\d+))?(?P<ext>\.toml)?$"
)
_SET_ID_RE = re.compile(r"^(?:config-\d{8}-\d{6}(?:-\d+)?|last-good)$")


def _backup(
    path: Path,
    destination_dir: Path,
    *,
    mode: int = CONFIG_MODE,
    owner: str | None = None,
    now: datetime | None = None,
) -> Path | None:
    """Copy one file to ``<stem>-<stamp><suffix>`` inside ``destination_dir``."""

    if not path.is_file():
        return None
    destination_dir.mkdir(parents=True, exist_ok=True)
    stamp = (now or datetime.now()).strftime("%Y%m%d-%H%M%S")
    target = destination_dir / f"{path.stem}-{stamp}{path.suffix}"
    suffix = 0
    while target.exists():
        suffix += 1
        target = destination_dir / f"{path.stem}-{stamp}-{suffix}{path.suffix}"
    shutil.copy2(path, target)
    _apply(target, mode, owner)
    return target


def _write_extra(target: Path, relative: str | None, files: dict[str, str], owner: str | None) -> None:
    if relative is None:
        return
    directory = target / relative
    directory.mkdir(parents=True, exist_ok=True)
    _apply(directory, DIR_MODE, owner)
    for name, text in files.items():
        _atomic_write(directory / name, text, CONFIG_MODE, owner)


def write_set(snapshot: FileSet, target: Path, owner: str | None) -> None:
    """Write ``snapshot`` as a set directory (main file plus extra directories)."""

    target.mkdir(parents=True)
    _apply(target, DIR_MODE, owner)
    _atomic_write(target / SET_MAIN, snapshot.main, CONFIG_MODE, owner)
    _write_extra(target, snapshot.profiles_dir, snapshot.files, owner)
    _write_extra(target, snapshot.scenarios_dir, snapshot.scenario_files, owner)


def _unique_set_dir(backup_dir: Path, now: datetime | None) -> Path:
    stamp = (now or datetime.now()).strftime("%Y%m%d-%H%M%S")
    target = backup_dir / f"config-{stamp}"
    suffix = 0
    while target.exists():
        suffix += 1
        target = backup_dir / f"config-{stamp}-{suffix}"
    return target


def backup_snapshot(
    paths: ConfigPaths,
    snapshot: FileSet,
    *,
    owner: str | None,
    now: datetime | None = None,
) -> Path:
    """Back up ``snapshot`` (the state on disk) as a file or a set."""

    paths.backups.mkdir(parents=True, exist_ok=True)
    if not snapshot.is_set:
        target = _backup(paths.config, paths.backups, mode=CONFIG_MODE, owner=owner, now=now)
        if target is None:  # pragma: no cover - checked by the caller
            raise ConfigWriteError(f"Konfiguration {paths.config} fehlt")
        return target
    target = _unique_set_dir(paths.backups, now)
    write_set(snapshot, target, owner)
    return target


def write_last_good(paths: ConfigPaths, snapshot: FileSet, *, owner: str | None) -> None:
    """Keep the state before the newest write as ``last-good`` (file or set)."""

    backups = paths.backups
    stale_file = backups / LAST_GOOD
    stale_set = backups / LAST_GOOD_SET
    if not snapshot.is_set:
        _atomic_write(stale_file, snapshot.main, CONFIG_MODE, owner)
        shutil.rmtree(stale_set, ignore_errors=True)
        return
    tmp = backups / ".last-good.tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    write_set(snapshot, tmp, owner)
    shutil.rmtree(stale_set, ignore_errors=True)
    tmp.rename(stale_set)
    stale_file.unlink(missing_ok=True)


def backup_before_write(
    paths: ConfigPaths, snapshot: FileSet, *, owner: str | None
) -> Path:
    """Back up the complete old state, refresh ``last-good`` and rotate."""

    ensure_layout(paths, owner=owner)
    target = backup_snapshot(paths, snapshot, owner=owner)
    write_last_good(paths, snapshot, owner=owner)
    rotate_backups(paths.backups)
    return target


def _backup_sort_key(path: Path) -> tuple[str, int, int, str]:
    """Chronological sort key where base ``stamp.toml`` precedes ``stamp-1.toml``."""

    match = _BACKUP_RE.match(path.name)
    if match is not None:
        seq = int(match.group("seq") or "0")
        return (match.group("stamp"), seq, 0, path.name)
    try:
        mtime_ns = path.stat().st_mtime_ns
    except OSError:
        mtime_ns = 0
    return ("", 0, mtime_ns, path.name)


def _is_backup(path: Path) -> bool:
    match = _BACKUP_RE.match(path.name)
    if match is None:
        return False
    return path.is_file() if match.group("ext") else path.is_dir()


def rotate_backups(backup_dir: Path, keep: int = MAX_BACKUPS) -> None:
    """Keep the newest ``keep`` timestamped backups (files or sets), delete the rest."""

    if not backup_dir.is_dir() or keep <= 0:
        return
    entries = sorted(
        (path for path in backup_dir.iterdir() if _is_backup(path)),
        key=_backup_sort_key,
    )
    for old in entries[:-keep]:
        if old.is_dir():
            shutil.rmtree(old, ignore_errors=True)
        else:
            old.unlink(missing_ok=True)


def _backup_entries(backup_dir: Path) -> list[Path]:
    if not backup_dir.is_dir():
        return []
    entries = [
        path
        for path in backup_dir.iterdir()
        if (path.is_file() and path.suffix == ".toml")
        or (path.is_dir() and _SET_ID_RE.match(path.name))
    ]
    return sorted(
        entries,
        key=lambda path: (path.stat().st_mtime_ns, _backup_sort_key(path)),
        reverse=True,
    )


def _describe_backup(path: Path) -> dict[str, Any]:
    if path.is_dir():
        files = [entry for entry in path.rglob("*") if entry.is_file()]
        size = sum(entry.stat().st_size for entry in files)
        modified = max((entry.stat().st_mtime for entry in files), default=path.stat().st_mtime)
        kind = "set"
    else:
        stat = path.stat()
        size, modified, kind = stat.st_size, stat.st_mtime, "file"
    return {
        "id": path.name,
        "kind": kind,
        "size": size,
        "modified": datetime.fromtimestamp(modified).isoformat(timespec="seconds"),
        "last_good": path.name in (LAST_GOOD, LAST_GOOD_SET),
    }


def list_backups(paths: ConfigPaths) -> list[dict[str, Any]]:
    """Return the available configuration backups, newest first."""

    return [_describe_backup(path) for path in _backup_entries(paths.backups)]


def create_backup(paths: ConfigPaths, *, owner: str | None = "ma2pi") -> dict[str, Any]:
    """Back up the active configuration (a set if it has profile files)."""

    ensure_layout(paths, owner=owner)
    snapshot = read_current(paths)
    target = backup_snapshot(paths, snapshot, owner=owner)
    rotate_backups(paths.backups)
    return _describe_backup(target)


def load_backup(paths: ConfigPaths, backup_id: str) -> tuple[FileSet, str]:
    """Read backup ``backup_id``; returns its texts and its kind (``file``/``set``).

    Only plain names are accepted - ``*.toml`` files or ``config-<stamp>`` /
    ``last-good`` directories - so an API caller cannot leave the backup directory.
    """

    name = Path(backup_id).name
    if name != backup_id or name.startswith("."):
        raise BackupError(f"ungültige Backup-ID: {backup_id!r}")
    path = paths.backups / name
    if name.endswith(".toml"):
        if not path.is_file():
            raise BackupError(f"Backup {name!r} nicht gefunden")
        return FileSet(path.read_text(encoding="utf-8")), "file"
    if not _SET_ID_RE.match(name):
        raise BackupError(f"ungültige Backup-ID: {backup_id!r}")
    if not path.is_dir():
        raise BackupError(f"Backup {name!r} nicht gefunden")
    main_path = path / SET_MAIN
    if not main_path.is_file():
        raise BackupError(f"Backup {name!r} enthält keine {SET_MAIN}")
    main = main_path.read_text(encoding="utf-8")
    profiles = profiles_dir_in(main)
    scenarios = scenarios_dir_in(main)
    return (
        FileSet(
            main,
            profiles,
            read_files(path / profiles) if profiles is not None else {},
            scenarios,
            read_files(path / scenarios) if scenarios is not None else {},
        ),
        "set",
    )
