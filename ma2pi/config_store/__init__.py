"""Configuration storage: paths, patches, backups and the file set (facade).

The active configuration lives in ``/var/lib/ma2pi``: ``config.toml`` and, when
``profiles_dir`` is set, one file per profile next to it.  The package is split
by concern (``paths``, ``fileset``, ``backups``, ``routing``, ``patch``,
``migrate``, ``install``); this module keeps every public name importable from
``ma2pi.config_store``.
"""

from __future__ import annotations

import os  # noqa: F401  (tests patch ``ma2pi.config_store.os.replace``)

from .backups import (
    LAST_GOOD,
    MAX_BACKUPS,
    create_backup,
    list_backups,
    load_backup,
    rotate_backups,
)
from .install import install_profile_files
from .migrate import config_paths, migrate, migrate_graph_schema
from .patch import (
    PreparedConfig,
    apply_patch,
    commit_prepared,
    merge_patch,
    prepare_patch,
    prepare_restore,
    write_password,
)
from .paths import (
    CONFIG_MODE,
    DEFAULT_ETC_DIR,
    DEFAULT_STATE_DIR,
    DIR_MODE,
    PASSWORD_MODE,
    BackupError,
    ConfigPaths,
    ConfigWriteError,
    _atomic_write,
    ensure_layout,
)

__all__ = [
    "CONFIG_MODE",
    "DEFAULT_ETC_DIR",
    "DEFAULT_STATE_DIR",
    "DIR_MODE",
    "LAST_GOOD",
    "MAX_BACKUPS",
    "PASSWORD_MODE",
    "BackupError",
    "ConfigPaths",
    "ConfigWriteError",
    "PreparedConfig",
    "apply_patch",
    "commit_prepared",
    "config_paths",
    "create_backup",
    "ensure_layout",
    "install_profile_files",
    "list_backups",
    "load_backup",
    "merge_patch",
    "migrate",
    "migrate_graph_schema",
    "prepare_patch",
    "prepare_restore",
    "rotate_backups",
    "write_password",
]
