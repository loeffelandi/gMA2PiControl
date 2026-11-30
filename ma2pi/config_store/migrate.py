"""One-time migration of the legacy ``/etc/ma2pi`` configuration.

The active configuration lives in ``/var/lib/ma2pi`` because the daemon needs a
writable location for hot reload and backups, while the systemd unit keeps
``ProtectSystem=strict``.  ``/etc/ma2pi`` is only the legacy/initial location and
is migrated once.
"""

from __future__ import annotations

import logging
import shutil
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

from .backups import _backup
from .paths import (
    CONFIG_MODE,
    DEFAULT_ETC_DIR,
    DIR_MODE,
    PASSWORD_MODE,
    ConfigPaths,
    _apply,
    _atomic_write,
)

if TYPE_CHECKING:  # pragma: no cover - typing only
    from ..config import AppConfig

LOGGER = logging.getLogger("ma2pi.config_store")


def _rewrite_password_path(
    config: Path, password: Path, owner: str | None = None
) -> bool:
    """Point ``ma2.password_file`` at ``password`` while keeping comments."""
    try:
        import tomlkit
    except ImportError:  # pragma: no cover - tomlkit is a runtime dependency
        return False
    try:
        document = tomlkit.parse(config.read_text(encoding="utf-8"))
    except Exception as exc:  # invalid TOML/search: keep the byte copy
        LOGGER.warning("Passwortpfad nicht angepasst (%s): %s", config, exc)
        return False
    ma2 = document.get("ma2")
    if ma2 is None or "password_file" not in ma2:
        return False
    ma2["password_file"] = str(password)
    _atomic_write(config, tomlkit.dumps(document), CONFIG_MODE, owner)
    return True


def migrate(
    paths: ConfigPaths,
    *,
    owner: str | None = "ma2pi",
    now: datetime | None = None,
) -> bool:
    """Copy a legacy ``/etc/ma2pi`` configuration into the state dir once.

    Returns ``True`` when a migration happened.  Running it again is a no-op,
    which keeps ``install.sh`` idempotent.  The legacy files stay in place; a
    timestamped copy is written to ``backups/`` first.
    """

    stamped = now or datetime.now()
    if paths.config.exists():
        if paths.password.exists() or not paths.legacy_password.is_file():
            return False
        paths.backups.mkdir(parents=True, exist_ok=True)
        _apply(paths.backups, DIR_MODE, owner)
        _backup(
            paths.legacy_password,
            paths.backups,
            mode=PASSWORD_MODE,
            owner=owner,
            now=stamped,
        )
        shutil.copy2(paths.legacy_password, paths.password)
        _apply(paths.password, PASSWORD_MODE, owner)
        _rewrite_password_path(paths.config, paths.password, owner)
        LOGGER.info("Passwortdatei von %s nach %s migriert", paths.etc_dir, paths.state_dir)
        return True
    if not paths.legacy_config.is_file():
        return False

    paths.backups.mkdir(parents=True, exist_ok=True)
    _apply(paths.backups, DIR_MODE, owner)

    backup = _backup(
        paths.legacy_config,
        paths.backups,
        mode=CONFIG_MODE,
        owner=owner,
        now=stamped,
    )
    if backup is not None:
        LOGGER.info("Altkonfiguration gesichert: %s", backup)

    shutil.copy2(paths.legacy_config, paths.config)
    _apply(paths.config, CONFIG_MODE, owner)

    if paths.legacy_password.is_file():
        _backup(
            paths.legacy_password,
            paths.backups,
            mode=PASSWORD_MODE,
            owner=owner,
            now=stamped,
        )
        shutil.copy2(paths.legacy_password, paths.password)
        _apply(paths.password, PASSWORD_MODE, owner)
        _rewrite_password_path(paths.config, paths.password, owner)

    LOGGER.info("Konfiguration von %s nach %s migriert", paths.etc_dir, paths.state_dir)
    return True


def migrate_graph_schema(
    paths: ConfigPaths,
    *,
    owner: str | None = None,
    now: datetime | None = None,
) -> bool:
    """Rewrite ``enabled`` / ``standard_scenarios`` into ``graph.active`` if needed."""

    from ..config.legacy import migrate_legacy_graph_file

    if not paths.config.is_file():
        return False
    return migrate_legacy_graph_file(
        paths.config, now=now, owner=owner, backups_dir=paths.backups
    )


def config_paths(config: "AppConfig") -> ConfigPaths:
    """Pick the writable state directory and migrate legacy ``/etc`` once."""

    source = Path(config.source_path) if config.source_path else None
    if source is not None and source.parent != DEFAULT_ETC_DIR:
        paths = ConfigPaths(state_dir=source.parent, config_file=source.name)
    else:
        paths = ConfigPaths(etc_dir=source.parent if source is not None else DEFAULT_ETC_DIR)
        if source is not None and not paths.config.exists():
            try:
                migrate(paths)
            except OSError as exc:
                LOGGER.warning("Automatische Migration nach %s fehlgeschlagen: %s", paths.state_dir, exc)
    try:
        migrate_graph_schema(paths)
    except OSError as exc:
        LOGGER.warning("Graph-Schemamigration von %s fehlgeschlagen: %s", paths.config, exc)
    return paths
