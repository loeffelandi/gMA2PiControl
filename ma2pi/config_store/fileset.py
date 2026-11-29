"""The configuration as a set of files: main plus profile and scenario files."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .paths import ConfigPaths, ConfigWriteError, profiles_dir_of, scenarios_dir_of


@dataclass(frozen=True, slots=True)
class FileSet:
    """Texts of one configuration state; ``files`` maps profile file name to text."""

    main: str
    profiles_dir: str | None = None
    files: dict[str, str] = field(default_factory=dict)
    scenarios_dir: str | None = None
    scenario_files: dict[str, str] = field(default_factory=dict)

    @property
    def is_set(self) -> bool:
        return self.profiles_dir is not None or self.scenarios_dir is not None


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
    scenarios = scenarios_dir_of(paths)
    return FileSet(
        main,
        None if profiles is None else profiles[0],
        {} if profiles is None else read_files(profiles[1]),
        None if scenarios is None else scenarios[0],
        {} if scenarios is None else read_files(scenarios[1]),
    )
