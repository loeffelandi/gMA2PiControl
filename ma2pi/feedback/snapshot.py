"""Parsed ``playbacks`` responses."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from .encoders import nearest_color


@dataclass(frozen=True, slots=True)
class ExecutorState:
    running: bool
    color: int | None


@dataclass(frozen=True, slots=True)
class PlaybackSnapshot:
    """One decoded ``playbacks`` response."""

    page: int
    items_type: int
    executors: dict[int, ExecutorState]
    seen_executors: frozenset[int] = field(default_factory=frozenset)
    empty_executors: frozenset[int] = field(default_factory=frozenset)
    #: Leading executor -> width, for every ``combinedItems > 1`` in the answer.
    combined: Mapping[int, int] = field(default_factory=dict)
    #: Executor number -> fader position ``executorBlocks[].fader.v`` in 0..1.
    faders: dict[int, float] = field(default_factory=dict)

    def lead_of(self, executor: int) -> int | None:
        """Return the leading executor that covers ``executor``, if any.

        A slot is covered when a wide executor reaches over it and the answer
        has no item of its own for it.
        """

        if executor in self.seen_executors:
            return None
        for lead, width in self.combined.items():
            if lead < executor < lead + width:
                return lead
        return None


def _iter_items(items: Any) -> list[dict[str, Any]]:
    """Flatten the nested ``itemGroups[].items`` structure into executor items."""

    result: list[dict[str, Any]] = []

    def visit(entry: Any) -> None:
        if isinstance(entry, list):
            for child in entry:
                visit(child)
        elif isinstance(entry, dict):
            result.append(entry)

    visit(items)
    return result


def _is_empty_item(item: dict[str, Any]) -> bool:
    """True for an executor slot without content.

    The onPC never sends ``isEmpty``; an unused slot arrives grey, with an
    empty title and without ``bottomButtons``.  Wide fader executors lack
    ``bottomButtons`` too, so the title decides.
    """

    if item.get("isEmpty") is True:
        return True
    title = item.get("tt")
    if isinstance(title, dict):
        title = title.get("t")
    return title == "" and "bottomButtons" not in item


def _fader_levels(item: dict[str, Any], exec_num: int) -> dict[int, float]:
    """Map each ``executorBlocks`` entry to the executor slot it belongs to.

    A wide executor has one block per covered slot. Block 0 is the lead
    (``iExec``); block ``i`` is executor ``exec_num + i``.
    """

    blocks = item.get("executorBlocks")
    if not isinstance(blocks, list):
        return {}
    levels: dict[int, float] = {}
    for offset, block in enumerate(blocks):
        if not isinstance(block, dict):
            continue
        fader = block.get("fader")
        if not isinstance(fader, dict):
            continue
        raw = fader.get("v")
        if isinstance(raw, bool) or not isinstance(raw, (int, float)):
            continue
        levels[exec_num + offset] = max(0.0, min(1.0, float(raw)))
    return levels


def parse_playbacks(payload: dict[str, Any]) -> PlaybackSnapshot | None:
    """Turn one Web Remote ``playbacks`` response into executor states."""

    page = payload.get("iPage")
    if not isinstance(page, int):
        return None
    executors: dict[int, ExecutorState] = {}
    seen_executors: set[int] = set()
    empty_executors: set[int] = set()
    combined: dict[int, int] = {}
    faders: dict[int, float] = {}
    items_type = 0
    for group in payload.get("itemGroups") or []:
        if not isinstance(group, dict):
            continue
        items = _iter_items(group.get("items"))
        if items and not items_type:
            group_type = group.get("itemsType")
            items_type = group_type if isinstance(group_type, int) else 0
        for item in items:
            index = item.get("iExec")
            if not isinstance(index, int):
                continue
            exec_num = index + 1
            seen_executors.add(exec_num)
            width = item.get("combinedItems")
            if isinstance(width, int) and not isinstance(width, bool) and width > 1:
                combined[exec_num] = width
            faders.update(_fader_levels(item, exec_num))
            if _is_empty_item(item):
                empty_executors.add(exec_num)
                continue
            running = item.get("isRun")
            if isinstance(running, bool):
                pass
            elif isinstance(running, int):
                running = bool(running)
            else:
                continue
            color = nearest_color(item.get("bC"))
            if color is None:
                color = nearest_color(item.get("bdC"))
            executors[exec_num] = ExecutorState(running, color)
    if not executors and not seen_executors:
        return None
    return PlaybackSnapshot(
        page,
        items_type,
        executors,
        frozenset(seen_executors),
        frozenset(empty_executors),
        combined,
        faders,
    )
