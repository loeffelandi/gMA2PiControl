"""RFC-7386-Merge-Patch für ``graphs.<id>`` (Python-Gegenstück zu ``diffTree``).

Ein MCP-Werkzeug gibt das Ergebnis von ``draft_patch`` an ``ConfigStore.apply``.
``None`` im Patch heisst „löschen“, deshalb ist das Sentinel für „nichts
geändert“ ein eigenes Objekt ``UNCHANGED``.
"""

from __future__ import annotations

import copy
from collections.abc import Mapping
from typing import Any

__all__ = ["UNCHANGED", "diff_tree", "draft_patch"]


class _UnchangedType:
    __slots__ = ()

    def __repr__(self) -> str:
        return "UNCHANGED"


UNCHANGED = _UnchangedType()
_ABSENT = object()


def _is_tree(value: object) -> bool:
    return isinstance(value, Mapping)


def _equal(left: Any, right: Any) -> bool:
    """Wie ``equal`` in TypeScript: ``===`` plus rekursive Dicts/Listen.

    ``1 == True`` gilt in Python, in JSON/TS aber nicht; Bool und Zahl
    werden deshalb strikt getrennt.  Int und Float bleiben austauschbar
    (JSON-Zahl).
    """

    if left is right:
        return True
    if isinstance(left, bool) or isinstance(right, bool):
        return False
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(
            _equal(a, b) for a, b in zip(left, right)
        )
    if _is_tree(left) and _is_tree(right):
        keys = set(left) | set(right)
        return all(k in left and k in right and _equal(left[k], right[k]) for k in keys)
    return left == right


def diff_tree(before: Any, after: Any) -> Any:
    """Merge-Patch, der ``before`` in ``after`` überführt; ``UNCHANGED`` wenn gleich.

    Listen werden als Ganzes ersetzt.  Fehlende Dict-Schlüssel werden zu
    ``None`` (RFC-7386-Löschung).  Sind nicht beide Dicts, ist das Ergebnis
    ``after``.
    """

    if _equal(before, after):
        return UNCHANGED
    if not _is_tree(before) or not _is_tree(after):
        return after
    patch: dict[str, Any] = {}
    for key in before:
        if key not in after:
            patch[key] = None
    for key, value in after.items():
        previous = before[key] if key in before else _ABSENT
        part = diff_tree(previous, value)
        if part is not UNCHANGED:
            patch[key] = part
    return patch


def _positions_kept(stored: Mapping[str, Any], draft: dict[str, Any]) -> None:
    """Übernimmt gespeicherte ``x``/``y``, wenn der Entwurf sie weglässt."""

    stored_nodes = stored.get("nodes")
    draft_nodes = draft.get("nodes")
    if not isinstance(stored_nodes, Mapping) or not isinstance(draft_nodes, dict):
        return
    for node_id, node in draft_nodes.items():
        if not isinstance(node, dict):
            continue
        previous = stored_nodes.get(node_id)
        if not isinstance(previous, Mapping):
            continue
        if "x" not in node and "x" in previous:
            node["x"] = previous["x"]
        if "y" not in node and "y" in previous:
            node["y"] = previous["y"]


def draft_patch(
    stored: Mapping[str, Any] | None, draft: Mapping[str, Any]
) -> dict[str, Any] | None:
    """Merge-Patch für ``graphs.<id>`` vom gespeicherten Graphen zum Entwurf.

    ``stored`` ist ``serialize_graph(...)`` oder ``None``, wenn der Graph neu
    ist.  ``draft`` wird nicht verändert.  ``enabled`` gehört nicht mehr zum
    Graphen (aktiv ist ``graph.active``); steht es noch im Entwurf, wird es
    ignoriert, damit der Parser den unbekannten Schlüssel nicht ablehnt.
    Rückgabe ``None``, wenn nichts zu ändern ist.  Ein neuer Graph liefert
    immer einen Patch.
    """

    prepared: dict[str, Any] = copy.deepcopy(dict(draft))
    prepared.pop("enabled", None)
    before: dict[str, Any] | None = None
    if stored is not None:
        before = copy.deepcopy(dict(stored))
        before.pop("enabled", None)
        _positions_kept(stored, prepared)
    patch = diff_tree(before, prepared)
    if patch is UNCHANGED:
        return None
    return patch
