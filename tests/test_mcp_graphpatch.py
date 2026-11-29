"""RFC-7386 graph patches: Python port of ``diffTree`` / ``draft_patch`` rules."""

from __future__ import annotations

import copy
import json
from importlib.resources import files

from ma2pi.config_store.patch import merge_patch
from ma2pi.mcp.graphpatch import UNCHANGED, diff_tree, draft_patch

EXAMPLES = json.loads(files("ma2pi.mcp").joinpath("examples.json").read_text(encoding="utf-8"))


def _example(name: str) -> dict:
    return copy.deepcopy(EXAMPLES[name]["graph"])


def _end_state(stored: dict | None, draft: dict) -> dict:
    end = copy.deepcopy(draft)
    if stored is None:
        end["enabled"] = False
        return end
    if "enabled" in stored:
        end["enabled"] = stored["enabled"]
    else:
        end.pop("enabled", None)
    stored_nodes = stored.get("nodes")
    nodes = end.get("nodes")
    if isinstance(stored_nodes, dict) and isinstance(nodes, dict):
        for node_id, node in nodes.items():
            previous = stored_nodes.get(node_id)
            if not isinstance(node, dict) or not isinstance(previous, dict):
                continue
            if "x" not in node and "x" in previous:
                node["x"] = previous["x"]
            if "y" not in node and "y" in previous:
                node["y"] = previous["y"]
    return end


def _assert_roundtrip(stored: dict, draft: dict) -> dict:
    original = copy.deepcopy(draft)
    patch = draft_patch(stored, draft)
    assert draft == original
    assert patch is not None
    got = merge_patch(copy.deepcopy(stored), patch)
    assert got == _end_state(stored, original)
    return patch


# ---------------------------------------------------------------------------
# diff_tree


def test_diff_tree_unchanged_for_equal_values():
    assert diff_tree(1, 1) is UNCHANGED
    assert diff_tree(1, 1.0) is UNCHANGED
    assert diff_tree("a", "a") is UNCHANGED
    assert diff_tree(None, None) is UNCHANGED
    assert diff_tree([1, {"k": True}], [1, {"k": True}]) is UNCHANGED
    assert diff_tree({"a": 1, "b": [2]}, {"b": [2], "a": 1}) is UNCHANGED


def test_diff_tree_returns_after_when_not_both_dicts():
    assert diff_tree(1, 2) == 2
    assert diff_tree(None, {"a": 1}) == {"a": 1}
    assert diff_tree({"a": 1}, "x") == "x"


def test_diff_tree_deletes_missing_keys_with_none():
    assert diff_tree({"a": 1, "b": 2}, {"a": 1}) == {"b": None}
    assert diff_tree({"n": {"x": 1, "y": 2}}, {"n": {"x": 1}}) == {"n": {"y": None}}


def test_diff_tree_replaces_lists_as_a_whole():
    assert diff_tree([1, 2, 3], [1, 9, 3]) == [1, 9, 3]
    assert diff_tree({"a": [1, 2]}, {"a": [1, 3]}) == {"a": [1, 3]}
    assert diff_tree({"a": [1, 2]}, {"a": [1, 2, 3]}) == {"a": [1, 2, 3]}


def test_diff_tree_treats_bool_and_number_as_different():
    assert diff_tree(1, True) is True
    assert diff_tree(True, 1) == 1
    assert diff_tree(0, False) is False
    assert diff_tree(False, 0) == 0
    assert diff_tree({"n": 1}, {"n": True}) == {"n": True}
    assert diff_tree([1], [True]) == [True]
    assert diff_tree({"ok": True}, {"ok": True}) is UNCHANGED


def test_diff_tree_nested_partial_patch():
    before = {"title": "A", "nodes": {"k": {"type": "t", "x": 0, "n": 1}}}
    after = {"title": "A", "nodes": {"k": {"type": "t", "x": 0, "n": 2}}}
    assert diff_tree(before, after) == {"nodes": {"k": {"n": 2}}}
    after["nodes"]["fresh"] = {"type": "note"}
    assert diff_tree(before, after) == {
        "nodes": {"k": {"n": 2}, "fresh": {"type": "note"}},
    }


# ---------------------------------------------------------------------------
# draft_patch


def test_new_graph_forces_enabled_false():
    draft = {"title": "Neu", "enabled": True, "nodes": {}, "wires": {}}
    snapshot = copy.deepcopy(draft)
    patch = draft_patch(None, draft)
    assert patch == {"title": "Neu", "enabled": False, "nodes": {}, "wires": {}}
    assert draft == snapshot
    assert merge_patch({}, copy.deepcopy(patch)) == patch


def test_existing_enabled_graph_keeps_enabled_out_of_patch():
    stored = _example("layer-key")
    assert stored["enabled"] is True
    draft = copy.deepcopy(stored)
    draft["enabled"] = False
    draft["wires"]["switch.in"] = "key.pressed"
    patch = _assert_roundtrip(stored, draft)
    assert "enabled" not in patch
    assert patch == {"wires": {"switch.in": "key.pressed"}}
    assert merge_patch(copy.deepcopy(stored), patch)["enabled"] is True


def test_position_kept_when_draft_omits_it():
    stored = _example("mode-led")
    draft = copy.deepcopy(stored)
    del draft["nodes"]["key"]["x"]
    del draft["nodes"]["key"]["y"]
    draft["title"] = "Ohne Koordinaten"
    snapshot = copy.deepcopy(draft)
    patch = draft_patch(stored, draft)
    assert draft == snapshot
    assert patch == {"title": "Ohne Koordinaten"}
    merged = merge_patch(copy.deepcopy(stored), patch)
    assert merged["nodes"]["key"]["x"] == stored["nodes"]["key"]["x"]
    assert merged["nodes"]["key"]["y"] == stored["nodes"]["key"]["y"]


def test_position_replaced_when_draft_sets_it():
    stored = _example("hold-mode")
    draft = copy.deepcopy(stored)
    draft["nodes"]["led"]["x"] = 50
    draft["nodes"]["led"]["y"] = 80
    patch = _assert_roundtrip(stored, draft)
    assert patch == {"nodes": {"led": {"x": 50, "y": 80}}}


def test_deleted_node_and_wire_become_none():
    stored = _example("layer-key")
    draft = copy.deepcopy(stored)
    del draft["nodes"]["second"]
    del draft["wires"]["second.in"]
    patch = _assert_roundtrip(stored, draft)
    assert patch["nodes"]["second"] is None
    assert patch["wires"]["second.in"] is None


def test_unchanged_draft_returns_none():
    stored = _example("executor-led")
    draft = copy.deepcopy(stored)
    assert draft_patch(stored, draft) is None
    assert draft_patch(stored, stored) is None
    omitted = copy.deepcopy(stored)
    del omitted["nodes"]["led"]["x"]
    del omitted["nodes"]["led"]["y"]
    assert draft_patch(stored, omitted) is None


def test_draft_is_not_mutated():
    stored = _example("bank-modifier")
    draft = copy.deepcopy(stored)
    draft["enabled"] = False
    nested = draft["nodes"]["bank"]
    snapshot = copy.deepcopy(draft)
    draft_patch(stored, draft)
    draft_patch(None, draft)
    assert draft == snapshot
    assert draft["nodes"]["bank"] is nested
    assert nested == snapshot["nodes"]["bank"]


def test_new_node_without_position_stays_without():
    stored = _example("hold-mode")
    draft = copy.deepcopy(stored)
    draft["nodes"]["note"] = {"type": "meta.note", "text": "hi"}
    patch = _assert_roundtrip(stored, draft)
    assert patch["nodes"]["note"] == {"type": "meta.note", "text": "hi"}
    assert "x" not in patch["nodes"]["note"]
    assert "y" not in patch["nodes"]["note"]


def test_roundtrip_property_on_example_graphs():
    stored_layers = _example("layer-key")
    draft_layers = copy.deepcopy(stored_layers)
    draft_layers["nodes"]["switch"]["outputs"] = 3
    draft_layers["wires"]["extra.in"] = "switch.out2"
    _assert_roundtrip(stored_layers, draft_layers)

    stored_led = _example("mode-led")
    stored_led["enabled"] = False
    draft_led = copy.deepcopy(stored_led)
    draft_led["enabled"] = True
    del draft_led["nodes"]["signal"]
    del draft_led["wires"]["signal.in"]
    draft_led["nodes"]["toggle"]["x"] = 12
    patch = _assert_roundtrip(stored_led, draft_led)
    assert "enabled" not in patch
    assert patch["nodes"]["signal"] is None

    stored_bank = _example("bank-modifier")
    draft_bank = copy.deepcopy(stored_bank)
    del draft_bank["nodes"]["key"]["x"]
    draft_bank["nodes"]["key"]["y"] = 40
    draft_bank["title"] = "Neu gelegt"
    patch = _assert_roundtrip(stored_bank, draft_bank)
    assert "x" not in patch["nodes"]["key"]
    assert patch["nodes"]["key"]["y"] == 40

    stored_exec = _example("executor-led")
    draft_exec = {
        "title": stored_exec["title"],
        "enabled": False,
        "nodes": copy.deepcopy(stored_exec["nodes"]),
        "wires": {},
    }
    patch = _assert_roundtrip(stored_exec, draft_exec)
    assert patch["wires"] == {"led.on": None}
