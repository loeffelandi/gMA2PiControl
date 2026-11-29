from __future__ import annotations

import pytest

from ma2pi.config import ConfigError, load_config


def _controls(layout):
    return [
        cell.control
        for row in layout.rows
        for cell in row.cells
        if cell.control is not None
    ]


def test_cherry_layout_matches_photo(config):
    layout = config.layouts["cherry-g86"]
    assert layout.columns == 18
    assert len(layout.rows) == 8
    controls = _controls(layout)
    for control in ("pause_big", "go_plus_big", "go_minus_big", "store_big", "please_big"):
        assert control in controls
    pause = next(
        cell
        for row in layout.rows
        for cell in row.cells
        if cell.control == "pause_big"
    )
    assert (pause.col_span, pause.row_span, pause.color) == (2, 2, "green")
    assert (pause.row, pause.col) == (1, 2)
    cells = {
        cell.control: cell
        for row in layout.rows
        for cell in row.cells
        if cell.control is not None
    }
    assert (cells["user1"].row_span, cells["user1"].row, cells["user1"].col) == (
        2,
        5,
        5,
    )
    assert (cells["store_big"].row_span, cells["store_big"].row, cells["store_big"].col) == (
        2,
        7,
        11,
    )
    assert (cells["list"].col_span, cells["list"].row, cells["list"].col) == (2, 6, 7)
    assert (
        cells["please_big"].col_span,
        cells["please_big"].row,
        cells["please_big"].col,
    ) == (2, 8, 14)
    assert (cells["down"].row, cells["down"].col) == (8, 17)
    assert cells["x13"].color == "green"
    assert all(cells[f"x{n}"].color == "green" for n in range(11, 16))
    assert all(cells[f"x{n}"].color == "blue" for n in range(16, 21))
    labels = [cell.label for row in layout.rows for cell in row.cells]
    assert "Ch Pg+" in labels
    assert "Please" in labels


def test_asl_layout_has_encoders_and_buttons(config):
    layout = config.layouts["asl-mk2-e4b3"]
    controls = _controls(layout)
    assert [f"encoder.{index}" for index in range(1, 5)] == [
        control for control in controls if control.startswith("encoder.")
    ]
    for control in ("asl_click_1", "asl_click_4", "asl_button_2", "asl_button_3"):
        assert control in controls


@pytest.mark.parametrize(
    "profile,prefix,kind_count",
    [
        ("midicraft-push", "mcp", {"button": 30}),
        ("midicraft-fade", "mcf", {"fader": 5, "button": 20}),
        ("midicraft-turn", "mct", {"button": 15, "poti": 15}),
        ("midicraft-mix", "mcm", {"fader": 5, "button": 15, "poti": 5}),
        ("midicraft-enc", "mc", {"fader": 5, "button": 20, "encoder": 5}),
        ("midicraft-spot", "mcs", {"fader": 5, "button": 10, "poti": 10}),
    ],
)
def test_midicraft_layout_control_counts(config, profile, prefix, kind_count):
    layout = config.layouts[profile]
    controls = _controls(layout)
    assert len(controls) == sum(kind_count.values())
    for kind, expected in kind_count.items():
        actual = [
            control
            for control in controls
            if config.profiles[profile].control_kinds[control] == kind
        ]
        assert len(actual) == expected


@pytest.mark.parametrize(
    "profile",
    [
        "midicraft-push",
        "midicraft-fade",
        "midicraft-turn",
        "midicraft-mix",
        "midicraft-enc",
        "midicraft-spot",
    ],
)
def test_midicraft_profiles_have_16_banks(config, profile):
    banks = config.profiles[profile].banks
    assert [bank.number for bank in banks] == list(range(1, 17))
    assert [bank.channel for bank in banks] == list(range(1, 17))
    assert all(bank.notes for bank in banks[:1] if profile == "midicraft-enc")
    if profile != "midicraft-enc":
        assert all(not bank.notes for bank in banks)


def test_enc_bank_two_is_empty_until_learned(config):
    profile = config.profiles["midicraft-enc"]
    assert profile.banks[1].number == 2
    assert profile.banks[1].channel == 2
    assert profile.banks[1].notes == {}


def test_overlapping_absolute_cells_are_rejected(make_config):
    from ma2pi.config import ConfigError

    def mutate(data):
        data["layouts"]["asl-mk2-e4b3"]["rows"] = [
            {"cells": [{"label": "A", "row": 1, "col": 1, "row_span": 2}]},
            {"cells": [{"label": "B", "row": 2, "col": 1}]},
        ]

    with pytest.raises(ConfigError, match="überlappen"):
        make_config(mutate)


def test_auto_row_wider_than_columns_is_rejected(make_config):
    from ma2pi.config import ConfigError

    def mutate(data):
        data["layouts"]["asl-mk2-e4b3"]["columns"] = 2
        data["layouts"]["asl-mk2-e4b3"]["rows"] = [
            {"cells": [{"label": "A"}, {"label": "B"}, {"label": "C"}]}
        ]

    with pytest.raises(ConfigError, match="Spalten"):
        make_config(mutate)


def test_midicraft_enc_row_order_matches_hardware(config):
    rows = [
        [cell.control for cell in row.cells]
        for row in config.layouts["midicraft-enc"].rows
    ]
    assert rows[0][0] == "mc_encoder_1"
    assert rows[1][0] == "mc_click_1"
    assert rows[2][0] == "mc_row1_1"
    assert rows[3][0] == "mc_fader_1"
    assert rows[4][0] == "mc_row2_1"
    assert rows[5][0] == "mc_row3_1"


# --- cell patterns (change device-profile-files, part B) -------------------------


def _layout_with(data, cells, *, profile="midicraft-enc", columns=5):
    data["layouts"][profile]["columns"] = columns
    data["layouts"][profile]["rows"] = [{"cells": cells}]


def test_a_row_from_one_pattern(make_config):
    pattern = {"control": "mc_click_{n}", "label": "K{n}", "color": "green", "count": 5}
    config = make_config(lambda data: _layout_with(data, [pattern]))
    cells = config.layouts["midicraft-enc"].rows[0].cells
    assert [(c.control, c.label, c.color) for c in cells] == [
        (f"mc_click_{i}", f"K{i}", "green") for i in range(1, 6)
    ]


def test_a_pattern_equals_the_written_out_row(make_config):
    pattern = {"control": "mc_click_{n}", "label": "K{n}", "color": "green", "count": 5}
    written = [
        {"control": f"mc_click_{i}", "label": f"K{i}", "color": "green"} for i in range(1, 6)
    ]
    compact = make_config(lambda data: _layout_with(data, [pattern]))
    spelled = make_config(lambda data: _layout_with(data, written))
    assert compact.layouts["midicraft-enc"] == spelled.layouts["midicraft-enc"]


def test_a_second_row_starts_at_its_own_number(make_config):
    pattern = {"control": "mcp_button_{n}", "label": "{n}", "count": 6, "start": 7}

    def mutate(data):
        _layout_with(data, [pattern], profile="midicraft-push", columns=6)

    cells = make_config(mutate).layouts["midicraft-push"].rows[0].cells
    assert cells[0].control == "mcp_button_7"
    assert cells[-1].control == "mcp_button_12"
    assert cells[-1].label == "12"


def test_patterns_and_written_cells_mix_in_one_row(make_config):
    cells = [
        {"label": "Gap"},
        {"control": "mc_click_{n}", "label": "K{n}", "count": 3},
        {"control": "mc_click_4", "label": "four"},
    ]
    row = make_config(lambda data: _layout_with(data, cells)).layouts["midicraft-enc"].rows[0]
    assert [c.label for c in row.cells] == ["Gap", "K1", "K2", "K3", "four"]


@pytest.mark.parametrize("key", ["row", "col", "col_span", "row_span"])
def test_a_pattern_cannot_be_positioned(make_config, key):
    pattern = {"control": "mc_click_{n}", "label": "K{n}", "count": 2, key: 1}
    with pytest.raises(ConfigError, match=rf"midicraft-enc\.rows\[0\]\.cells\[0\].*{key}"):
        make_config(lambda data: _layout_with(data, [pattern]))


def test_a_pattern_naming_an_unknown_control_is_rejected_with_its_position(make_config):
    pattern = {"control": "mc_nothing_{n}", "label": "x", "count": 2}
    with pytest.raises(ConfigError, match=r"cells\[0\]\.control.*mc_nothing_1"):
        make_config(lambda data: _layout_with(data, [pattern]))


def test_a_pattern_cannot_use_a_control_twice(make_config):
    cells = [
        {"control": "mc_click_{n}", "label": "K{n}", "count": 2},
        {"control": "mc_click_2", "label": "again"},
    ]
    with pytest.raises(ConfigError, match=r"cells\[1\]\.control.*doppelt"):
        make_config(lambda data: _layout_with(data, cells))


@pytest.mark.parametrize(
    ("pattern", "match"),
    [
        ({"control": "mc_click_{n}", "label": "K{x}", "count": 2}, r"label.*\{n\}"),
        ({"control": "mc_click_{n}", "label": "K{", "count": 2}, r"label.*\{n\}"),
        ({"control": "mc_click_{0}", "label": "K", "count": 2}, r"control.*\{n\}"),
        ({"control": "mc_click_1", "label": "K", "count": 2}, r"control.*muss den Platzhalter"),
        ({"control": "mc_click_{n}", "count": 0}, r"count"),
        ({"control": "mc_click_{n}", "count": "2"}, r"count"),
        ({"label": "K{n}", "count": 2}, r"control.*fehlt"),
        ({"control": "mc_click_{n}", "label": "x", "count": 2, "colour": "green"}, r"unbekannte Schlüssel"),
    ],
)
def test_cell_pattern_validation(make_config, pattern, match):
    with pytest.raises(ConfigError, match=match):
        make_config(lambda data: _layout_with(data, [pattern]))


def test_start_without_count_is_rejected(make_config):
    with pytest.raises(ConfigError, match=r"cells\[0\]\.start.*Zellenmuster"):
        make_config(lambda data: _layout_with(data, [{"control": "mc_click_1", "start": 2}]))
