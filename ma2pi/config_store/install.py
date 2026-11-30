"""Install support: copy the shipped profile files without ever overwriting one."""

from __future__ import annotations

import shutil
from pathlib import Path

from .paths import CONFIG_MODE, DIR_MODE, ConfigPaths, _apply, profiles_dir_of


def install_profile_files(
    paths: ConfigPaths, source_dir: Path, *, owner: str | None = "ma2pi"
) -> tuple[list[str], list[str]] | None:
    """Copy missing ``source_dir/*.toml`` into the configured ``profiles_dir``.

    Existing files are user data (learned notes) and stay untouched.  Returns
    ``(copied, kept)`` file names, or ``None`` when the active configuration
    does not use ``profiles_dir``.
    """

    target = profiles_dir_of(paths)
    if target is None or not source_dir.is_dir():
        return None
    directory = target[1]
    directory.mkdir(parents=True, exist_ok=True)
    _apply(directory, DIR_MODE, owner)
    copied: list[str] = []
    kept: list[str] = []
    for source in sorted(source_dir.glob("*.toml")):
        destination = directory / source.name
        if destination.exists():
            kept.append(source.name)
            continue
        shutil.copyfile(source, destination)
        _apply(destination, CONFIG_MODE, owner)
        copied.append(source.name)
    return copied, kept
