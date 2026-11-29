"""Split a merge patch between ``config.toml`` and the profile files."""

from __future__ import annotations

from typing import Any, Mapping

from ..config.errors import ConfigError
from ..config.scenarios.files import OCCUPANCY_KEYS

#: ``name -> {"profile": ..., "layout": ...}`` per profile file; ``None`` removes the file.
FilePatches = dict[str, "dict[str, Any] | None"]


def _layout_for_file(name: str, value: Any) -> Any:
    """Layouts in a file name their profile by the file name, never by a key."""

    if isinstance(value, Mapping) and "profile" in value:
        if value["profile"] != name:
            raise ConfigError(
                f"layouts.{name}.profile",
                "ein Layout in einer Profildatei gehört zum Profil dieser Datei",
            )
        return {key: item for key, item in value.items() if key != "profile"}
    return value


def route_patch(
    patch: Mapping[str, Any],
    sources: Mapping[str, str],
    *,
    active_scenario: str | None = None,
) -> tuple[dict[str, Any], FilePatches, dict[str, Any] | None]:
    """Split ``patch`` into main file, profile files and the active scenario file.

    Occupancy sections (``mapping`` / ``graph`` / ``graphs`` / ``led``) go to the
    active scenario when ``active_scenario`` is set; otherwise they stay in main.
    """

    main = {
        key: value for key, value in patch.items() if key not in ("profiles", "layouts")
    }
    occupancy: dict[str, Any] | None = None
    if active_scenario is not None:
        taken = {key: main.pop(key) for key in OCCUPANCY_KEYS if key in main}
        occupancy = taken or None
    files: FilePatches = {}
    for section, inner in (("profiles", "profile"), ("layouts", "layout")):
        if section not in patch:
            continue
        part = patch[section]
        if not isinstance(part, Mapping):
            main[section] = part
            continue
        rest: dict[str, Any] = {}
        for name, value in part.items():
            if name not in sources:
                rest[name] = value
                continue
            if section == "profiles" and value is None:
                files[name] = None
                continue
            if section == "layouts":
                value = _layout_for_file(name, value)
            entry = files.setdefault(name, {})
            if entry is not None:
                entry[inner] = value
        if rest:
            main[section] = rest
    return main, files, occupancy
