"""Convert a monolith configuration into ``scenarios.d/standard.toml``."""

from __future__ import annotations

import re
import tomllib
from typing import Any, Callable

from ..config import AppConfig, ConfigError, parse_config
from ..config.scenarios.files import STANDARD_ID
from .fileset import read_current
from .patch import PreparedConfig
from .paths import ConfigPaths

SCENARIOS_DIR = "scenarios.d"
_HEADER = re.compile(r"^\s*\[\[?\s*([A-Za-z0-9_.-]+)\s*\]\]?\s*(?:#.*)?$")
Validate = Callable[[dict[str, Any]], Any]


class ScenarioConflict(Exception):
    """A scenario change is refused; ``code`` is the API error code."""

    def __init__(self, code: str, detail: str) -> None:
        self.code = code
        self.detail = detail
        super().__init__(detail)


def _occupancy(config: AppConfig) -> tuple:
    return (config.mapping, config.graph, dict(config.graphs), config.led)


def _is_occupancy(header: str) -> bool:
    if header == "graphs" or header.startswith("graphs."):
        return True
    if header == "graph" or header.startswith("graph."):
        return True
    return any(
        header == key or header.startswith(key + ".") for key in ("mapping", "led")
    )


def _split_occupancy(text: str) -> tuple[str, str]:
    """Cut occupancy tables out of ``text``; returns ``(main, occupancy)``."""

    main_lines: list[str] = []
    occ_lines: list[str] = []
    current: list[str] = main_lines
    for line in text.splitlines():
        match = _HEADER.match(line)
        if match is not None:
            current = occ_lines if _is_occupancy(match.group(1)) else main_lines
            source = occ_lines if current is main_lines else main_lines
            carried: list[str] = []
            while source and source[-1].lstrip().startswith("#"):
                carried.insert(0, source.pop())
            current.extend(carried)
        current.append(line)
    return "\n".join(main_lines).rstrip("\n") + "\n", "\n".join(occ_lines).rstrip(
        "\n"
    ) + "\n"


def _with_scenario_keys(text: str) -> str:
    dir_line = f'scenarios_dir = "{SCENARIOS_DIR}"'
    active = f'\n[scenario]\nactive = "{STANDARD_ID}"\n'
    if re.search(r"^scenarios_dir\s*=", text, flags=re.M):
        raise ConfigError("scenarios_dir", "ist schon gesetzt")
    anchor = (
        r"^(profiles_dir\s*=.*)$"
        if re.search(r"^profiles_dir\s*=", text, flags=re.M)
        else r"^(schema_version\s*=.*)$"
    )
    result, count = re.subn(
        anchor, lambda m: f"{m.group(1)}\n{dir_line}", text, count=1, flags=re.M
    )
    if count != 1:
        raise ConfigError(
            "schema_version",
            "nicht auffindbar; Szenarienverzeichnis kann nicht gesetzt werden",
        )
    if not re.search(r"^\[scenario\]", result, flags=re.M):
        result = result.replace(dir_line, dir_line + active, 1)
    return result


def prepare_convert(
    paths: ConfigPaths, *, validate: Validate | None = None
) -> PreparedConfig:
    """Turn a monolith into ``scenarios.d/standard.toml`` plus ``[scenario] active``."""

    current = read_current(paths)
    if current.scenarios_dir is not None:
        raise ScenarioConflict(
            "scenarios_managed",
            "Die Konfiguration ist schon in Szenarien aufgeteilt.",
        )
    profile_reader = lambda _d: {n: tomllib.loads(t) for n, t in current.files.items()}
    before = parse_config(
        tomllib.loads(current.main),
        source_path=str(paths.config),
        read_profile_files=profile_reader,
    )
    main_text, occupancy = _split_occupancy(current.main)
    main_text = _with_scenario_keys(main_text)
    standard_text = '[scenario]\ntitle = "Standard"\n\n' + occupancy
    after = parse_config(
        tomllib.loads(main_text),
        source_path=str(paths.config),
        read_profile_files=profile_reader,
        read_scenario_files=lambda _d: {"standard.toml": tomllib.loads(standard_text)},
    )
    if _occupancy(after) != _occupancy(before):
        raise ConfigError(
            "",
            "die Aufteilung würde die wirksame Konfiguration verändern; nichts geschrieben",
        )
    directory = paths.config.parent / SCENARIOS_DIR
    return PreparedConfig(
        candidate=after,
        files={paths.config: main_text, directory / "standard.toml": standard_text},
    )
