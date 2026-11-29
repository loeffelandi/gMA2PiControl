"""Scenario files: one ``<id>.toml`` per scenario in ``scenarios_dir``.

A file holds ``[scenario]`` (required title) and the occupancy sections
``[mapping]``, ``[graph]``, ``[graphs.<id>]``, ``[led]``.  They are merged into
the raw configuration before the normal parsers run.  Reading is injectable
(``ScenarioFileReader``) so ``parse_config`` needs no file system.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path
from typing import Any, Callable, Mapping, NamedTuple

from .. import limits as lim
from ..errors import ConfigError
from ..fields import string, table
from ..profiles.files import check_relative_dir
from .model import IMPLICIT_SCENARIO, ScenarioInfo

# scenarios_dir (as written) -> {file name: parsed TOML table}
ScenarioFileReader = Callable[[str], Mapping[str, Mapping[str, Any]]]

SCENARIO_ID = re.compile(r"^[a-z0-9_-]+$")
FILE_KEYS = frozenset({"scenario", "mapping", "graph", "graphs", "led"})
OCCUPANCY_KEYS = ("mapping", "graph", "graphs", "led")
STANDARD_ID = "standard"


class ScenarioMerge(NamedTuple):
    """Result of merging scenario files into the main table."""

    data: dict[str, Any]
    sources: dict[str, str]
    infos: tuple[ScenarioInfo, ...]
    active: str


def check_scenarios_dir(value: Any) -> str:
    """Validate ``scenarios_dir``: a relative path without ``..`` segments."""

    return check_relative_dir(value, "scenarios_dir")


def check_scenario_id(value: str, path: str) -> str:
    """Accept a scenario id: lowercase, digits, ``_`` and ``-``, bounded length."""

    if not SCENARIO_ID.match(value) or len(value) > lim.SCENARIO_ID_MAX_LENGTH:
        raise ConfigError(
            path,
            f"ungültige Kennung {value!r}: erlaubt sind a-z, 0-9, _ und - "
            f"(höchstens {lim.SCENARIO_ID_MAX_LENGTH} Zeichen)",
        )
    return value


def parse_active(raw: Any) -> str:
    """``[scenario] active`` of the main file."""

    data = table(raw, "scenario")
    unknown = sorted(set(data) - {"active"})
    if unknown:
        raise ConfigError(
            "scenario",
            f"unbekannte Schlüssel: {', '.join(unknown)} (erlaubt: active)",
        )
    if "active" not in data:
        raise ConfigError("scenario.active", "fehlt")
    return check_scenario_id(
        string(data["active"], "scenario.active"), "scenario.active"
    )


def fs_reader(base_dir: Path) -> ScenarioFileReader:
    """Reader for ``<base_dir>/<scenarios_dir>/*.toml`` (sorted by name)."""

    def read(scenarios_dir: str) -> dict[str, dict[str, Any]]:
        directory = base_dir / scenarios_dir
        resolved = directory.resolve()
        if not resolved.is_relative_to(base_dir.resolve()):
            raise ConfigError(
                "scenarios_dir", "führt aus dem Konfigurationsverzeichnis heraus"
            )
        if not directory.is_dir():
            raise ConfigError(
                "scenarios_dir", f"Verzeichnis {scenarios_dir!r} nicht gefunden"
            )
        files: dict[str, dict[str, Any]] = {}
        for entry in sorted(directory.glob("*.toml")):
            if not entry.is_file():
                continue
            relative = f"{scenarios_dir}/{entry.name}"
            if not entry.resolve().is_relative_to(resolved):
                raise ConfigError(
                    "",
                    "Symlink führt aus dem Szenarienverzeichnis heraus",
                    file=relative,
                )
            try:
                with entry.open("rb") as handle:
                    files[entry.name] = tomllib.load(handle)
            except OSError as exc:
                raise ConfigError(
                    "", f"Datei nicht lesbar: {exc}", file=relative
                ) from exc
            except tomllib.TOMLDecodeError as exc:
                raise ConfigError("", f"ungültiges TOML: {exc}", file=relative) from exc
        return files

    return read


def _title_of(content: Mapping[str, Any], relative: str) -> str:
    if "scenario" not in content:
        raise ConfigError("", "Abschnitt [scenario] fehlt", file=relative)
    section = content["scenario"]
    if not isinstance(section, Mapping):
        raise ConfigError("scenario", "muss eine Tabelle sein", file=relative)
    unknown = sorted(set(section) - {"title"})
    if unknown:
        raise ConfigError(
            "scenario",
            f"unbekannte Schlüssel: {', '.join(unknown)} (erlaubt: title)",
            file=relative,
        )
    if "title" not in section:
        raise ConfigError("scenario.title", "fehlt", file=relative)
    try:
        return string(section["title"], "scenario.title")
    except ConfigError as exc:
        raise ConfigError(exc.path, exc.detail, file=relative) from exc


def merge_scenario_files(
    data: Mapping[str, Any],
    scenarios_dir: str,
    files: Mapping[str, Mapping[str, Any]],
    *,
    active_override: str | None = None,
) -> ScenarioMerge:
    """Overlay the active scenario's occupancy sections; returns the merged table."""

    sources: dict[str, str] = {}
    infos: list[ScenarioInfo] = []
    contents: dict[str, Mapping[str, Any]] = {}
    for file_name in sorted(files):
        relative = f"{scenarios_dir}/{file_name}"
        name = file_name.removesuffix(".toml")
        try:
            check_scenario_id(name, "")
        except ConfigError as exc:
            raise ConfigError(
                "", "der Dateiname ist keine gültige Szenariokennung", file=relative
            ) from exc
        content = files[file_name]
        for key in content:
            if key not in FILE_KEYS:
                raise ConfigError(
                    key,
                    "in einer Szenariodatei sind nur [scenario], [mapping], "
                    "[graph], [graphs] und [led] erlaubt",
                    file=relative,
                )
        title = _title_of(content, relative)
        contents[name] = content
        sources[name] = relative
        infos.append(ScenarioInfo(name, title))

    for key in OCCUPANCY_KEYS:
        if key in data:
            raise ConfigError(
                key, "gehört in die Datei des Szenarios, nicht in die Hauptdatei"
            )

    if active_override is not None:
        active = check_scenario_id(
            string(active_override, "scenario.active"), "scenario.active"
        )
    elif "scenario" not in data:
        raise ConfigError("scenario.active", "fehlt")
    else:
        active = parse_active(data["scenario"])
    if active not in contents:
        raise ConfigError("scenario.active", "dieses Szenario gibt es nicht")

    merged = {
        key: value
        for key, value in data.items()
        if key not in ("scenarios_dir", "scenario")
    }
    overlay = contents[active]
    for key in OCCUPANCY_KEYS:
        if key in overlay:
            merged[key] = overlay[key]
    return ScenarioMerge(merged, sources, tuple(infos), active)


def locate_error(
    exc: ConfigError, sources: Mapping[str, str], active: str
) -> ConfigError:
    """Re-express an occupancy error as ``file:path`` of the active scenario."""

    relative = sources.get(active)
    if relative is None or exc.file:
        return exc
    for section in OCCUPANCY_KEYS:
        if (
            exc.path == section
            or exc.path.startswith(section + ".")
            or exc.path.startswith(section + "[")
        ):
            return ConfigError(exc.path, exc.detail, file=relative)
    return exc


def implicit_merge() -> ScenarioMerge:
    """The unmanaged view: one implicit scenario ``standard`` in the main file."""

    return ScenarioMerge({}, {}, (IMPLICIT_SCENARIO,), STANDARD_ID)
