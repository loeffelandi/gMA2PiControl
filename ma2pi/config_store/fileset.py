"""The configuration as a set of files: ``config.toml`` plus ``profiles_dir/*.toml``."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .paths import ConfigPaths, ConfigWriteError, profiles_dir_of


@dataclass(frozen=True, slots=True)
class FileSet:
    """Texts of one configuration state; ``files`` maps file name to text."""

    main: str
    profiles_dir: str | None = None
    files: dict[str, str] = field(default_factory=dict)


def read_files(directory: Path) -> dict[str, str]:
    """``*.toml`` texts of ``directory`` sorted by name; missing directory is empty."""

    if not directory.is_dir():
        return {}
    return {
        entry.name: entry.read_text(encoding="utf-8")
        for entry in sorted(directory.glob("*.toml"))
        if entry.is_file()
    }


def read_current(paths: ConfigPaths) -> FileSet:
    """The active configuration as it is on disk right now."""

    if not paths.config.is_file():
        raise ConfigWriteError(f"Konfiguration {paths.config} fehlt")
    main = paths.config.read_text(encoding="utf-8")
    profiles = profiles_dir_of(paths)
    if profiles is None:
        return FileSet(main)
    return FileSet(main, profiles[0], read_files(profiles[1]))
