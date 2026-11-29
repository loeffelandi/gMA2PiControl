"""Paths, permissions and the atomic file write of the configuration store."""

from __future__ import annotations

import logging
import os
import tomllib
from dataclasses import dataclass
from pathlib import Path

from ..config.errors import ConfigError
from ..config.profiles.files import check_profiles_dir
from ..config.scenarios.files import check_scenarios_dir

LOGGER = logging.getLogger("ma2pi.config_store")

DEFAULT_STATE_DIR = Path("/var/lib/ma2pi")
DEFAULT_ETC_DIR = Path("/etc/ma2pi")

CONFIG_MODE = 0o640
PASSWORD_MODE = 0o600
DIR_MODE = 0o750


class ConfigWriteError(RuntimeError):
    """A configuration could not be written safely."""


class BackupError(ValueError):
    """A backup id is unknown or unsafe to restore."""


@dataclass(frozen=True, slots=True)
class ConfigPaths:
    """All paths the daemon reads or writes for its configuration."""

    state_dir: Path = DEFAULT_STATE_DIR
    etc_dir: Path = DEFAULT_ETC_DIR
    config_file: str = "config.toml"

    @property
    def config(self) -> Path:
        return self.state_dir / self.config_file

    @property
    def password(self) -> Path:
        return self.state_dir / "ma2pi.password"

    @property
    def backups(self) -> Path:
        return self.state_dir / "backups"

    @property
    def legacy_config(self) -> Path:
        return self.etc_dir / "config.toml"

    @property
    def legacy_password(self) -> Path:
        return self.etc_dir / "ma2pi.password"


def _owner_ids(user: str | None) -> tuple[int, int] | None:
    """Resolve ``user`` to (uid, gid); ``None`` when unavailable or not root."""
    if not user or os.geteuid() != 0:
        return None
    try:
        import grp
        import pwd

        entry = pwd.getpwnam(user)
        group = grp.getgrnam(user)
    except KeyError:
        return None
    return entry.pw_uid, group.gr_gid


def _apply(path: Path, mode: int, owner: str | None) -> None:
    try:
        os.chmod(path, mode)
    except OSError as exc:  # pragma: no cover - depends on filesystem
        LOGGER.warning("chmod %s fehlgeschlagen: %s", path, exc)
    ids = _owner_ids(owner)
    if ids is not None:
        try:
            os.chown(path, *ids)
        except OSError as exc:  # pragma: no cover - depends on filesystem
            LOGGER.warning("chown %s fehlgeschlagen: %s", path, exc)


def profiles_dir_in(main_text: str) -> str | None:
    """``profiles_dir`` written in ``main_text`` (``None`` if absent or unreadable)."""

    try:
        raw = tomllib.loads(main_text)
    except tomllib.TOMLDecodeError:
        return None
    if "profiles_dir" not in raw:
        return None
    try:
        return check_profiles_dir(raw["profiles_dir"])
    except ConfigError:
        return None


def profiles_dir_of(paths: ConfigPaths) -> tuple[str, Path] | None:
    """``profiles_dir`` of the active config as (written value, absolute path)."""

    try:
        relative = profiles_dir_in(paths.config.read_text(encoding="utf-8"))
    except OSError:
        return None
    if relative is None:
        return None
    return relative, paths.config.parent / relative


def scenarios_dir_in(main_text: str) -> str | None:
    """``scenarios_dir`` written in ``main_text`` (``None`` if absent or unreadable)."""

    try:
        raw = tomllib.loads(main_text)
    except tomllib.TOMLDecodeError:
        return None
    if "scenarios_dir" not in raw:
        return None
    try:
        return check_scenarios_dir(raw["scenarios_dir"])
    except ConfigError:
        return None


def scenarios_dir_of(paths: ConfigPaths) -> tuple[str, Path] | None:
    """``scenarios_dir`` of the active config as (written value, absolute path)."""

    try:
        relative = scenarios_dir_in(paths.config.read_text(encoding="utf-8"))
    except OSError:
        return None
    if relative is None:
        return None
    return relative, paths.config.parent / relative


def ensure_layout(paths: ConfigPaths, *, owner: str | None = "ma2pi") -> None:
    """Create the state, backup and profile directories and fix existing file modes."""

    for directory in (paths.state_dir, paths.backups):
        directory.mkdir(parents=True, exist_ok=True)
        _apply(directory, DIR_MODE, owner)
    for file, mode in ((paths.config, CONFIG_MODE), (paths.password, PASSWORD_MODE)):
        if file.is_file():
            _apply(file, mode, owner)
    for extra in (profiles_dir_of(paths), scenarios_dir_of(paths)):
        if extra is None:
            continue
        directory = extra[1]
        directory.mkdir(parents=True, exist_ok=True)
        _apply(directory, DIR_MODE, owner)
        for entry in directory.glob("*.toml"):
            if entry.is_file():
                _apply(entry, CONFIG_MODE, owner)


def _atomic_write(path: Path, text: str, mode: int, owner: str | None) -> None:
    """Write ``text`` via a synced temporary file and an atomic rename."""

    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        _apply(tmp, mode, owner)
        try:
            os.replace(tmp, path)
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise

    # Make the rename durable as well.
    dir_fd = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(dir_fd)
    finally:
        os.close(dir_fd)
