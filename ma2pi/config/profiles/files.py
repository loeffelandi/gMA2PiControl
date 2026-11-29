"""Profile files: one ``<profile>.toml`` per profile in ``profiles_dir``.

A file holds ``[profile]`` (required) and ``[layout]`` (optional).  The files are
merged into the raw configuration before the normal parsers run, so every cross
check works on the merged view.  Reading is injectable (``ProfileFileReader``)
so ``parse_config`` needs no file system.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path, PurePosixPath
from typing import Any, Callable, Mapping

from ..errors import ConfigError

# profiles_dir (as written) -> {file name: parsed TOML table}
ProfileFileReader = Callable[[str], Mapping[str, Mapping[str, Any]]]

PROFILE_NAME = re.compile(r"^[A-Za-z0-9._-]+$")
_FILE_KEYS = ("profile", "layout")


def check_relative_dir(value: Any, key: str) -> str:
    """Validate a directory key: a relative path without ``..`` segments."""

    if not isinstance(value, str) or not value.strip():
        raise ConfigError(key, "muss ein nichtleerer Pfad sein")
    normalized = value.replace("\\", "/")
    path = PurePosixPath(normalized)
    if path.is_absolute() or re.match(r"^[A-Za-z]:", normalized):
        raise ConfigError(key, "muss relativ zum Konfigurationsverzeichnis sein")
    if ".." in path.parts:
        raise ConfigError(key, "darf keine '..'-Segmente enthalten")
    if str(path) == ".":
        raise ConfigError(key, "muss ein Unterverzeichnis nennen")
    return str(path)


def check_profiles_dir(value: Any) -> str:
    """Validate ``profiles_dir``: a relative path without ``..`` segments."""

    return check_relative_dir(value, "profiles_dir")


def fs_reader(base_dir: Path) -> ProfileFileReader:
    """Reader for ``<base_dir>/<profiles_dir>/*.toml`` (sorted by name)."""

    def read(profiles_dir: str) -> dict[str, dict[str, Any]]:
        directory = base_dir / profiles_dir
        resolved = directory.resolve()
        if not resolved.is_relative_to(base_dir.resolve()):
            raise ConfigError("profiles_dir", "führt aus dem Konfigurationsverzeichnis heraus")
        if not directory.is_dir():
            raise ConfigError("profiles_dir", f"Verzeichnis {profiles_dir!r} nicht gefunden")
        files: dict[str, dict[str, Any]] = {}
        for entry in sorted(directory.glob("*.toml")):
            if not entry.is_file():
                continue
            relative = f"{profiles_dir}/{entry.name}"
            if not entry.resolve().is_relative_to(resolved):
                raise ConfigError("", "Symlink führt aus dem Profilverzeichnis heraus", file=relative)
            try:
                with entry.open("rb") as handle:
                    files[entry.name] = tomllib.load(handle)
            except OSError as exc:
                raise ConfigError("", f"Datei nicht lesbar: {exc}", file=relative) from exc
            except tomllib.TOMLDecodeError as exc:
                raise ConfigError("", f"ungültiges TOML: {exc}", file=relative) from exc
        return files

    return read


def merge_profile_files(
    data: Mapping[str, Any], profiles_dir: str, files: Mapping[str, Mapping[str, Any]]
) -> tuple[dict[str, Any], dict[str, str]]:
    """Merge the files into ``profiles``/``layouts``; returns data and ``name -> file``."""

    main_profiles = data.get("profiles", {})
    main_layouts = data.get("layouts", {})
    if not isinstance(main_profiles, Mapping) or not isinstance(main_layouts, Mapping):
        return dict(data), {}
    profiles = dict(main_profiles)
    layouts = dict(main_layouts)
    sources: dict[str, str] = {}
    for file_name in sorted(files):
        relative = f"{profiles_dir}/{file_name}"
        name = file_name.removesuffix(".toml")
        if not PROFILE_NAME.match(name):
            raise ConfigError("", "der Dateiname ist kein gültiger Profilname", file=relative)
        content = files[file_name]
        for key in content:
            if key not in _FILE_KEYS:
                raise ConfigError(
                    key,
                    "in einer Profildatei sind nur [profile] und [layout] erlaubt",
                    file=relative,
                )
        if "profile" not in content:
            raise ConfigError("", "Abschnitt [profile] fehlt", file=relative)
        if name in profiles:
            raise ConfigError(
                f"profiles.{name}",
                f"Profil {name!r} ist in der Hauptdatei und in {relative} definiert",
            )
        profiles[name] = content["profile"]
        sources[name] = relative
        if "layout" in content:
            layout = content["layout"]
            if name in layouts:
                raise ConfigError(
                    f"layouts.{name}",
                    f"Layout {name!r} ist in der Hauptdatei und in {relative} definiert",
                )
            if isinstance(layout, Mapping):
                if "profile" in layout:
                    raise ConfigError(
                        "layout.profile",
                        "das Profil ergibt sich aus dem Dateinamen",
                        file=relative,
                    )
                layout = {"profile": name, **layout}
            layouts[name] = layout
    merged = {**data, "profiles": profiles}
    if layouts:
        merged["layouts"] = layouts
    return merged, sources


def locate_error(exc: ConfigError, sources: Mapping[str, str]) -> ConfigError:
    """Re-express an error inside a file-defined profile or layout as ``file:path``."""

    for name, relative in sources.items():
        for section, inner in (("profiles", "profile"), ("layouts", "layout")):
            prefix = f"{section}.{name}"
            if exc.path == prefix or exc.path.startswith((prefix + ".", prefix + "[")):
                return ConfigError(inner + exc.path[len(prefix):], exc.detail, file=relative)
    return exc
