"""Split a merge patch between ``config.toml`` and the profile files."""

from __future__ import annotations

from typing import Any, Mapping

from ..config.errors import ConfigError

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
    patch: Mapping[str, Any], sources: Mapping[str, str]
) -> tuple[dict[str, Any], FilePatches]:
    """``profiles.<p>`` / ``layouts.<p>`` of a file-defined profile go to its file.

    Everything else - including new profiles and profiles in the main file -
    stays in the main patch.
    """

    main = {key: value for key, value in patch.items() if key not in ("profiles", "layouts")}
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
    return main, files
