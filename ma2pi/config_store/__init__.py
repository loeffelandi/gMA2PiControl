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
from .commit import commit_prepared, write_password
from .convert import ScenarioConflict, prepare_convert
from .install import install_profile_files, install_scenario_files
from .migrate import config_paths, migrate
from .patch import (
    PreparedConfig,
    apply_patch,
    merge_patch,
    prepare_patch,
    prepare_restore,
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
from .scenarios import (
    convert_to_scenarios,
    create_scenario,
    delete_scenario,
    prepare_create_scenario,
    prepare_delete_scenario,
    prepare_restore_standard,
    prepare_set_title,
    restore_standard,
    scenario_state,
    set_scenario_title,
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
    "ScenarioConflict",
    "apply_patch",
    "convert_to_scenarios",
    "create_scenario",
    "delete_scenario",
    "commit_prepared",
    "config_paths",
    "create_backup",
    "ensure_layout",
    "install_profile_files",
    "install_scenario_files",
    "list_backups",
    "load_backup",
    "merge_patch",
    "migrate",
    "prepare_convert",
    "prepare_create_scenario",
    "prepare_delete_scenario",
    "prepare_patch",
    "prepare_restore",
    "prepare_restore_standard",
    "prepare_set_title",
    "restore_standard",
    "scenario_state",
    "set_scenario_title",
    "rotate_backups",
    "write_password",
]
