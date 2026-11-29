"""``[layouts]``: device layouts for the web UI."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from .errors import ConfigError
from .fields import choice, int_, reject_unknown, require, string, table
from .patterns import MAX_COUNT, check_pattern, fill
from .profiles.model import ProfileConfig


@dataclass(frozen=True, slots=True)
class LayoutCell:
    label: str = ""
    control: str | None = None
    col_span: int = 1
    row_span: int = 1
    color: str | None = None
    row: int | None = None
    col: int | None = None


@dataclass(frozen=True, slots=True)
class LayoutRow:
    cells: tuple[LayoutCell, ...] = ()


@dataclass(frozen=True, slots=True)
class DeviceLayout:
    profile: str
    columns: int
    rows: tuple[LayoutRow, ...] = ()
    name: str = ""


_COLORS = {"green", "blue", "red", "yellow", "grey", "black", "white"}
_CELL_KEYS = {"label", "control", "col_span", "row_span", "color", "row", "col"}


_PATTERN_KEYS = {"control", "label", "color", "count", "start"}
_POSITION_KEYS = ("row", "col", "col_span", "row_span")


def _expand_pattern(raw_cell: Any, cell_path: str) -> list[Any]:
    """Written-out cells of a cell pattern; any other cell stays as it is."""

    if not isinstance(raw_cell, dict):
        return [raw_cell]
    if "count" not in raw_cell:
        if "start" in raw_cell:
            raise ConfigError(f"{cell_path}.start", "gehört zu einem Zellenmuster (count)")
        return [raw_cell]
    reject_unknown(raw_cell, _PATTERN_KEYS | set(_POSITION_KEYS), cell_path)
    placed = [key for key in _POSITION_KEYS if key in raw_cell]
    if placed:
        raise ConfigError(
            cell_path,
            f"ein Zellenmuster darf nicht mit {', '.join(placed)} kombiniert werden; "
            "absolute Positionen gehören zu ausgeschriebenen Zellen",
        )
    count = int_(raw_cell["count"], f"{cell_path}.count")
    if not 1 <= count <= MAX_COUNT:
        raise ConfigError(f"{cell_path}.count", f"muss zwischen 1 und {MAX_COUNT} liegen")
    start = int_(raw_cell.get("start", 1), f"{cell_path}.start")
    if start < 0:
        raise ConfigError(f"{cell_path}.start", "darf nicht negativ sein")
    control = string(require(raw_cell, "control", cell_path), f"{cell_path}.control")
    check_pattern(control, f"{cell_path}.control", required=True)
    label = string(raw_cell.get("label", ""), f"{cell_path}.label", allow_empty=True)
    check_pattern(label, f"{cell_path}.label")
    cells = []
    for index in range(count):
        cell: dict[str, Any] = {
            "label": fill(label, start + index),
            "control": fill(control, start + index),
        }
        if "color" in raw_cell:
            cell["color"] = raw_cell["color"]
        cells.append(cell)
    return cells


def _parse_cell(
    raw_cell: Any,
    cell_path: str,
    profile: ProfileConfig,
    profile_name: str,
    columns: int,
    seen_controls: set[str],
) -> LayoutCell:
    cell_item = table(raw_cell, cell_path)
    reject_unknown(cell_item, _CELL_KEYS, cell_path)
    label = string(
        cell_item.get("label", ""),
        f"{cell_path}.label",
        allow_empty=True,
    )
    control = cell_item.get("control")
    if control is not None:
        control = string(control, f"{cell_path}.control")
        if control not in profile.control_names:
            raise ConfigError(
                f"{cell_path}.control",
                f"Control {control!r} kommt im Profil {profile_name!r} nicht vor",
            )
        if control in seen_controls:
            raise ConfigError(
                f"{cell_path}.control",
                f"Control {control!r} ist doppelt im Layout",
            )
        seen_controls.add(control)
    col_span = int_(cell_item.get("col_span", 1), f"{cell_path}.col_span")
    row_span = int_(cell_item.get("row_span", 1), f"{cell_path}.row_span")
    if col_span < 1 or row_span < 1:
        raise ConfigError(cell_path, "Spannen müssen mindestens 1 sein")
    color = cell_item.get("color")
    if color is not None:
        color = choice(color, f"{cell_path}.color", _COLORS)
    row = cell_item.get("row")
    if row is not None:
        row = int_(row, f"{cell_path}.row")
        if row < 1:
            raise ConfigError(f"{cell_path}.row", "muss mindestens 1 sein")
    col = cell_item.get("col")
    if col is not None:
        col = int_(col, f"{cell_path}.col")
        if col < 1:
            raise ConfigError(f"{cell_path}.col", "muss mindestens 1 sein")
        if col + col_span - 1 > columns:
            raise ConfigError(
                f"{cell_path}.col",
                "Zelle ragt über die Bezugsbreite hinaus",
            )
    if (row is None) != (col is None):
        raise ConfigError(cell_path, "row und col müssen gemeinsam angegeben werden")
    return LayoutCell(label, control, col_span, row_span, color, row, col)


def _parse_row(
    raw_row: Any,
    row_path: str,
    profile: ProfileConfig,
    profile_name: str,
    columns: int,
    seen_controls: set[str],
) -> LayoutRow:
    row_item = table(raw_row, row_path)
    reject_unknown(row_item, {"cells"}, row_path)
    cells_raw = row_item.get("cells", [])
    if not isinstance(cells_raw, list):
        raise ConfigError(f"{row_path}.cells", "muss ein Array sein")
    cells = [
        _parse_cell(
            cell,
            f"{row_path}.cells[{cell_index}]",
            profile,
            profile_name,
            columns,
            seen_controls,
        )
        for cell_index, raw_cell in enumerate(cells_raw)
        for cell in _expand_pattern(raw_cell, f"{row_path}.cells[{cell_index}]")
    ]
    if cells and all(cell.row is None for cell in cells):
        total_span = sum(cell.col_span for cell in cells)
        if total_span > columns:
            raise ConfigError(
                row_path,
                f"Zellen benötigen {total_span} Spalten, Layout hat {columns}",
            )
    return LayoutRow(tuple(cells))


def _check_overlaps(rows: list[LayoutRow], item_path: str) -> None:
    occupied: set[tuple[int, int]] = set()
    for layout_row in rows:
        for cell in layout_row.cells:
            if cell.row is None or cell.col is None:
                continue
            for grid_row in range(cell.row, cell.row + cell.row_span):
                for grid_col in range(cell.col, cell.col + cell.col_span):
                    if (grid_row, grid_col) in occupied:
                        raise ConfigError(
                            item_path,
                            f"Zellen überlappen sich bei Zeile {grid_row}, Spalte {grid_col}",
                        )
                    occupied.add((grid_row, grid_col))


def _parse_layout(
    name: str,
    entry: Any,
    item_path: str,
    profiles: Mapping[str, ProfileConfig],
    layouts: Mapping[str, DeviceLayout],
) -> DeviceLayout:
    item = table(entry, item_path)
    reject_unknown(item, {"profile", "columns", "rows"}, item_path)
    profile_name = string(require(item, "profile", item_path), f"{item_path}.profile")
    profile = profiles.get(profile_name)
    if profile is None:
        raise ConfigError(f"{item_path}.profile", f"unbekanntes Profil {profile_name!r}")
    if profile_name in layouts:
        raise ConfigError(
            f"{item_path}.profile",
            f"Profil {profile_name!r} hat bereits ein Layout",
        )
    columns = int_(item.get("columns", 1), f"{item_path}.columns")
    if columns < 1:
        raise ConfigError(f"{item_path}.columns", "muss mindestens 1 sein")
    rows_raw = item.get("rows", [])
    if not isinstance(rows_raw, list):
        raise ConfigError(f"{item_path}.rows", "muss ein Array of Tables sein")
    seen_controls: set[str] = set()
    rows = [
        _parse_row(
            raw_row,
            f"{item_path}.rows[{row_index}]",
            profile,
            profile_name,
            columns,
            seen_controls,
        )
        for row_index, raw_row in enumerate(rows_raw)
    ]
    _check_overlaps(rows, item_path)
    return DeviceLayout(profile_name, columns, tuple(rows), name=name)


def parse_layouts(
    raw: Any, profiles: Mapping[str, ProfileConfig]
) -> Mapping[str, DeviceLayout]:
    path = "layouts"
    if raw is None:
        return {}
    data = table(raw, path)
    layouts: dict[str, DeviceLayout] = {}
    for name, entry in data.items():
        layout = _parse_layout(name, entry, f"{path}.{name}", profiles, layouts)
        layouts[layout.profile] = layout
    return layouts
