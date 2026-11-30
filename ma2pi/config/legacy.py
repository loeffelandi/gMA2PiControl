"""One-time rewrite of ``enabled`` / ``standard_scenarios`` into ``graph.active``.

The parser no longer accepts those keys.  Loading an old file backs it up,
rewrites it (schema version 2) and then parses the new form.  A file that
already has ``graph.active`` is left alone.  Missing ``[graph]`` without the
old keys is already the new default and is not rewritten.
"""

from __future__ import annotations

import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping

from . import limits as lim

LOGGER = logging.getLogger("ma2pi.config")

_SCHEMA_AFTER_MIGRATION = 2


def needs_legacy_graph_migration(raw: Mapping[str, Any]) -> bool:
    """True when the file still has ``standard_scenarios`` or ``graphs.*.enabled``."""

    graph = raw.get("graph")
    if isinstance(graph, Mapping) and "active" in graph:
        return False
    if isinstance(graph, Mapping) and "standard_scenarios" in graph:
        return True
    graphs = raw.get("graphs")
    if not isinstance(graphs, Mapping):
        return False
    return any(isinstance(item, Mapping) and "enabled" in item for item in graphs.values())


def choose_active_from_legacy(raw: Mapping[str, Any]) -> tuple[str, list[str]]:
    """Pick ``graph.active`` from the old keys; return log lines for the edge cases.

    Insertion order of ``[graphs]`` is the file order (TOML tables keep it).
    Missing ``enabled`` counts as switched on, as the old parser did.
    """

    graph = raw.get("graph") if isinstance(raw.get("graph"), Mapping) else {}
    scenarios = graph.get("standard_scenarios") if isinstance(graph, Mapping) else None
    graphs = raw.get("graphs") if isinstance(raw.get("graphs"), Mapping) else {}
    enabled: list[str] = []
    if isinstance(graphs, Mapping):
        for graph_id, item in graphs.items():
            if not isinstance(item, Mapping):
                continue
            if "enabled" not in item or bool(item.get("enabled")):
                enabled.append(str(graph_id))
    logs: list[str] = []
    if scenarios == "off":
        if len(enabled) == 1:
            return enabled[0], logs
        if len(enabled) > 1:
            rest = ", ".join(enabled[1:])
            logs.append(
                f"Migration: mehrere Graphen waren eingeschaltet; aktiv ist {enabled[0]!r}, "
                f"die übrigen bleiben gespeichert: {rest}"
            )
            return enabled[0], logs
        logs.append("Migration: kein Graph war eingeschaltet; aktiv ist standard")
        return lim.GRAPH_STANDARD_ID, logs
    if enabled:
        logs.append(
            "Migration: eigene Graphen "
            f"{', '.join(enabled)} bleiben gespeichert, wirken aber nicht (aktiv ist standard)"
        )
    return lim.GRAPH_STANDARD_ID, logs


def migrate_legacy_graph_file(
    path: Path,
    *,
    now: datetime | None = None,
    owner: str | None = None,
    backups_dir: Path | None = None,
) -> bool:
    """Backup ``path`` and rewrite old graph keys.  ``False`` when nothing changed."""

    try:
        import tomlkit
    except ImportError:  # pragma: no cover - tomlkit is a runtime dependency
        LOGGER.warning("Schemamigration übersprungen: tomlkit fehlt")
        return False
    try:
        text = path.read_text(encoding="utf-8")
        document = tomlkit.parse(text)
    except OSError:
        raise
    except Exception as exc:
        LOGGER.warning("Schemamigration übersprungen, Datei nicht lesbar (%s): %s", path, exc)
        return False
    raw = document.unwrap() if hasattr(document, "unwrap") else dict(document)
    if not needs_legacy_graph_migration(raw):
        return False
    active, logs = choose_active_from_legacy(raw)
    destination = backups_dir if backups_dir is not None else path.parent / "backups"
    _backup_file(path, destination, now=now, owner=owner)
    _rewrite_document(document, active)
    _atomic_replace(path, tomlkit.dumps(document), owner)
    for line in logs:
        LOGGER.warning(line)
    LOGGER.info("Graph-Schema nach Version %s umgeschrieben: %s (aktiv=%s)", _SCHEMA_AFTER_MIGRATION, path, active)
    return True


def _rewrite_document(document: Any, active: str) -> None:
    import tomlkit

    graph = document.get("graph")
    if graph is None or not hasattr(graph, "__setitem__"):
        document["graph"] = tomlkit.table()
        graph = document["graph"]
    graph["active"] = active
    if "standard_scenarios" in graph:
        del graph["standard_scenarios"]
    graphs = document.get("graphs")
    if graphs is not None and hasattr(graphs, "items"):
        for _gid, item in list(graphs.items()):
            if hasattr(item, "__contains__") and "enabled" in item:
                del item["enabled"]
    document["schema_version"] = _SCHEMA_AFTER_MIGRATION


def _backup_file(
    path: Path,
    destination_dir: Path,
    *,
    now: datetime | None = None,
    owner: str | None = None,
) -> Path:
    import shutil

    destination_dir.mkdir(parents=True, exist_ok=True)
    stamp = (now or datetime.now()).strftime("%Y%m%d-%H%M%S")
    target = destination_dir / f"{path.stem}-{stamp}{path.suffix}"
    suffix = 0
    while target.exists():
        suffix += 1
        target = destination_dir / f"{path.stem}-{stamp}-{suffix}{path.suffix}"
    shutil.copy2(path, target)
    _apply_mode(target, 0o640, owner)
    LOGGER.info("Konfiguration vor Graph-Migration gesichert: %s", target)
    return target


def _atomic_replace(path: Path, text: str, owner: str | None) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)
    _apply_mode(path, 0o640, owner)


def _apply_mode(path: Path, mode: int, owner: str | None) -> None:
    try:
        os.chmod(path, mode)
    except OSError:
        pass
    if not owner or os.geteuid() != 0:
        return
    try:
        import grp
        import pwd

        entry = pwd.getpwnam(owner)
        group = grp.getgrnam(owner)
        os.chown(path, entry.pw_uid, group.gr_gid)
    except (KeyError, OSError):
        return
