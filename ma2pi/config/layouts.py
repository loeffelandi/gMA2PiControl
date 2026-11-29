from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from .errors import ConfigError
from .fields import choice, int_, reject_unknown, require, string, table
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


def parse_layouts(
    raw: Any, profiles: Mapping[str, ProfileConfig]
) -> Mapping[str, DeviceLayout]:
    path = "layouts"
    if raw is None:
        return {}
    data = table(raw, path)
    layouts: dict[str, DeviceLayout] = {}
    colors = {"green", "blue", "red", "yellow", "grey", "black", "white"}
    for name, entry in data.items():
        item_path = f"{path}.{name}"
        item = table(entry, item_path)
        reject_unknown(item, {"profile", "columns", "rows"}, item_path)
        profile_name = string(
            require(item, "profile", item_path), f"{item_path}.profile"
        )
        profile = profiles.get(profile_name)
        if profile is None:
            raise ConfigError(
                f"{item_path}.profile", f"unbekanntes Profil {profile_name!r}"
            )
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
        rows: list[LayoutRow] = []
        seen_controls: set[str] = set()
        for row_index, raw_row in enumerate(rows_raw):
            row_path = f"{item_path}.rows[{row_index}]"
            row_item = table(raw_row, row_path)
            reject_unknown(row_item, {"cells"}, row_path)
            cells_raw = row_item.get("cells", [])
            if not isinstance(cells_raw, list):
                raise ConfigError(f"{row_path}.cells", "muss ein Array sein")
            cells: list[LayoutCell] = []
            for cell_index, raw_cell in enumerate(cells_raw):
                cell_path = f"{row_path}.cells[{cell_index}]"
                cell_item = table(raw_cell, cell_path)
                reject_unknown(
                    cell_item,
                    {"label", "control", "col_span", "row_span", "color", "row", "col"},
                    cell_path,
                )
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
                    color = choice(color, f"{cell_path}.color", colors)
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
                    raise ConfigError(
                        cell_path, "row und col müssen gemeinsam angegeben werden"
                    )
                cells.append(
                    LayoutCell(label, control, col_span, row_span, color, row, col)
                )
            if cells and all(cell.row is None for cell in cells):
                total_span = sum(cell.col_span for cell in cells)
                if total_span > columns:
                    raise ConfigError(
                        row_path,
                        f"Zellen benötigen {total_span} Spalten, Layout hat {columns}",
                    )
            rows.append(LayoutRow(tuple(cells)))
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
        layouts[profile_name] = DeviceLayout(
            profile_name, columns, tuple(rows), name=name
        )
    return layouts
