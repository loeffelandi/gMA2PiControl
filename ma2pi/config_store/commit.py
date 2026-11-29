"""Write a prepared configuration: backup, extras first, main last, rollback."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING, Callable

from .backups import backup_before_write
from .fileset import read_current
from .paths import (
    CONFIG_MODE,
    DIR_MODE,
    PASSWORD_MODE,
    ConfigPaths,
    _apply,
    _atomic_write,
    ensure_layout,
)

if TYPE_CHECKING:
    from .patch import PreparedConfig

LOGGER = logging.getLogger("ma2pi.config_store")

Writer = Callable[[Path, str, int, "str | None"], None]


def commit_prepared(
    paths: ConfigPaths,
    prepared: "PreparedConfig",
    *,
    owner: str | None = "ma2pi",
    writer: Writer = _atomic_write,
) -> None:
    """Back up the complete old state, then replace the files one by one.

    Extra files (profiles, scenarios) are written first and ``config.toml`` last;
    each replacement is atomic.  Files whose text does not change are not touched.
    """

    current = read_current(paths)
    backup_before_write(paths, current, owner=owner)

    def unchanged(path: Path, text: str) -> bool:
        try:
            return path.read_text(encoding="utf-8") == text
        except OSError:
            return False

    originals: dict[Path, str | None] = {}

    def snapshot(path: Path) -> None:
        if path in originals:
            return
        try:
            originals[path] = path.read_text(encoding="utf-8")
        except OSError:
            originals[path] = None

    extra = sorted(path for path in prepared.files if path != paths.config)
    try:
        for path in extra:
            if unchanged(path, prepared.files[path]):
                continue
            snapshot(path)
            path.parent.mkdir(parents=True, exist_ok=True)
            _apply(path.parent, DIR_MODE, owner)
            writer(path, prepared.files[path], CONFIG_MODE, owner)
            LOGGER.info("Datei atomar geschrieben: %s", path)
        main_text = prepared.files[paths.config]
        if not unchanged(paths.config, main_text):
            snapshot(paths.config)
            writer(paths.config, main_text, CONFIG_MODE, owner)
            LOGGER.info("Konfiguration atomar geschrieben: %s", paths.config)
        for path in prepared.remove:
            snapshot(path)
            path.unlink(missing_ok=True)
            LOGGER.info("Datei entfernt: %s", path)
    except BaseException:
        for path, text in originals.items():
            if text is None:
                path.unlink(missing_ok=True)
            else:
                _atomic_write(path, text, CONFIG_MODE, owner)
        raise


def write_password(
    paths: ConfigPaths, password: str, *, owner: str | None = "ma2pi"
) -> None:
    """Write the MA2 password to the state directory with ``0600``."""

    ensure_layout(paths, owner=owner)
    _atomic_write(paths.password, f"{password}\n", PASSWORD_MODE, owner)
    LOGGER.info("MA2-Passwort aktualisiert: %s", paths.password)
