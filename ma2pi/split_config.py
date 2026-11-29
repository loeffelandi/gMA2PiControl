"""``--split-config``: move every profile and its layout into ``profiles.d/``.

Nothing is written before the split set has been validated and its merged view
equals the monolithic one.  The write itself (backup of the old state, profile
files first, ``config.toml`` last) is the regular ``commit_prepared``.
"""

from __future__ import annotations

import json
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .config import AppConfig, ConfigError, parse_config
from .config.profiles.files import PROFILE_NAME
from .config_store import ConfigPaths, PreparedConfig, commit_prepared, list_backups
from .web.serialize import redacted_config

PROFILES_DIR = "profiles.d"


@dataclass(frozen=True, slots=True)
class SplitResult:
    changed: bool
    profiles: tuple[str, ...] = ()
    backup: str | None = None


def _view(config: AppConfig) -> str:
    return json.dumps(redacted_config(config), sort_keys=True)


_HEADER = re.compile(r"^\s*\[\[?\s*([A-Za-z0-9_.-]+)\s*\]\]?\s*(?:#.*)?$")
_MOVABLE = re.compile(r"^[A-Za-z0-9_-]+$")  # dots would make table headers ambiguous


def _owner(header: str, profiles: set[str], layouts: set[str]) -> tuple[str, str] | None:
    parts = header.split(".")
    if len(parts) >= 2 and parts[0] == "profiles" and parts[1] in profiles:
        return "profile", parts[1]
    if len(parts) >= 2 and parts[0] == "layouts" and parts[1] in layouts:
        return "layout", parts[1]
    return None


def _split_text(text: str, raw: dict[str, Any]) -> tuple[str, dict[str, str]]:
    """Cut the tables of every movable profile (and its layout) out of ``text``.

    Works on the lines so comments and formatting stay where they are: a block is
    a ``[table]`` header with the comment lines directly above it and the lines
    below it up to the next header.  The caller validates the result.
    """

    profiles = {name for name in raw.get("profiles", {}) if _MOVABLE.match(name)}
    layouts = {
        name
        for name in profiles
        if isinstance(raw.get("layouts", {}).get(name), dict)
        and raw["layouts"][name].get("profile") == name
    }
    out: dict[tuple[str, str] | None, list[str]] = {None: []}
    current: tuple[str, str] | None = None
    header_path = ""
    for line in text.splitlines():
        match = _HEADER.match(line)
        if match is None:
            if current is not None and current[0] == "layout" and header_path == f"layouts.{current[1]}":
                if re.match(rf'^\s*profile\s*=\s*"{re.escape(current[1])}"\s*(#.*)?$', line):
                    continue
            out[current].append(line)
            continue
        header_path = match.group(1)
        owner = _owner(header_path, profiles, layouts)
        carried: list[str] = []
        while out[current] and out[current][-1].lstrip().startswith("#"):
            carried.insert(0, out[current].pop())
        out.setdefault(owner, [])
        out[owner].extend(carried)
        if owner is not None:
            kind, name = owner
            top = "profiles" if kind == "profile" else "layouts"
            line = line.replace(f"{top}.{name}", kind, 1)
        out[owner].append(line)
        current = owner

    files: dict[str, str] = {}
    for name in sorted(profiles):
        body = out.get(("profile", name), [])
        layout = out.get(("layout", name), [])
        parts = ["\n".join(body).strip("\n")]
        if layout:
            parts.append("\n".join(layout).strip("\n"))
        files[f"{name}.toml"] = "\n\n".join(part for part in parts if part) + "\n"
    return "\n".join(out[None]).rstrip("\n") + "\n", files


def _with_profiles_dir(text: str) -> str:
    """Insert ``profiles_dir`` right after ``schema_version`` (it must stay top level)."""

    line = f'profiles_dir = "{PROFILES_DIR}"  # ein <Profil>.toml je Profil (Profile und Layouts)'
    result, count = re.subn(
        r"^(schema_version\s*=.*)$", lambda m: f"{m.group(1)}\n{line}", text, count=1, flags=re.M
    )
    if count != 1:
        raise ConfigError("schema_version", "nicht auffindbar; profiles_dir kann nicht gesetzt werden")
    return result


def split_config(config: AppConfig, *, owner: str | None = "ma2pi") -> SplitResult:
    """Split the monolithic ``config`` file; a second call changes nothing."""

    path = Path(config.source_path)
    if config.profiles_dir is not None:
        return SplitResult(False)
    text = path.read_text(encoding="utf-8")
    main_text, texts = _split_text(text, tomllib.loads(text))
    if not texts:
        return SplitResult(False)
    main_text = _with_profiles_dir(main_text)

    loaded = {name: tomllib.loads(content) for name, content in texts.items()}
    after = parse_config(
        tomllib.loads(main_text),
        source_path=str(path),
        read_profile_files=lambda _directory: loaded,
    )
    if _view(after) != _view(config) or after.profiles != config.profiles or after.layouts != config.layouts:
        raise ConfigError("", "die Aufteilung würde die zusammengeführte Konfiguration verändern; nichts geschrieben")

    paths = ConfigPaths(state_dir=path.parent, config_file=path.name)
    directory = path.parent / PROFILES_DIR
    files = {path: main_text, **{directory / name: content for name, content in texts.items()}}
    commit_prepared(paths, PreparedConfig(candidate=after, files=files), owner=owner)
    backup = next((item["id"] for item in list_backups(paths) if not item["last_good"]), None)
    return SplitResult(True, tuple(name.removesuffix(".toml") for name in texts), backup)
