"""``control_groups``: the control inventory of a profile as groups.

A group ``{prefix = "mc_fader", kind = "fader", count = 5, label = "F{n}"}``
stands for the controls ``mc_fader_1`` to ``mc_fader_5``.  The result is the
same list of ``ControlProfile`` a profile with written-out ``[[controls]]``
has, so nothing after the parser can tell the two apart.
"""

from __future__ import annotations

from typing import Any, Mapping

from ..errors import ConfigError
from ..fields import choice, int_, reject_unknown, require, string, table
from ..patterns import MAX_COUNT, check_pattern, fill
from .model import CONTROL_KINDS, ControlProfile

_GROUP_KEYS = {"prefix", "kind", "count", "label", "label_start"}


def _parse_group(
    raw_group: Any, group_path: str, seen_control_ids: set[str]
) -> list[ControlProfile]:
    group = table(raw_group, group_path)
    reject_unknown(group, _GROUP_KEYS, group_path)
    prefix = string(require(group, "prefix", group_path), f"{group_path}.prefix")
    kind = choice(group.get("kind", "button"), f"{group_path}.kind", CONTROL_KINDS)
    count = int_(require(group, "count", group_path), f"{group_path}.count")
    if not 1 <= count <= MAX_COUNT:
        raise ConfigError(f"{group_path}.count", f"muss zwischen 1 und {MAX_COUNT} liegen")
    start = int_(group.get("label_start", 1), f"{group_path}.label_start")
    if start < 0:
        raise ConfigError(f"{group_path}.label_start", "darf nicht negativ sein")
    pattern = group.get("label")
    if pattern is not None:
        pattern = string(pattern, f"{group_path}.label", allow_empty=True)
        check_pattern(pattern, f"{group_path}.label")
    controls: list[ControlProfile] = []
    for index in range(count):
        control_id = f"{prefix}_{index + 1}"
        if control_id in seen_control_ids:
            raise ConfigError(group_path, f"Control {control_id!r} doppelt im Profil")
        seen_control_ids.add(control_id)
        label = None if pattern is None else fill(pattern, start + index)
        controls.append(ControlProfile(control_id, kind, label))
    return controls


def parse_control_groups(item: Mapping[str, Any], item_path: str) -> list[ControlProfile]:
    groups_raw = item.get("control_groups", [])
    path = f"{item_path}.control_groups"
    if not isinstance(groups_raw, list):
        raise ConfigError(path, "muss ein Array of Tables sein")
    seen_control_ids: set[str] = set()
    controls: list[ControlProfile] = []
    for index, raw_group in enumerate(groups_raw):
        controls.extend(_parse_group(raw_group, f"{path}[{index}]", seen_control_ids))
    return controls
