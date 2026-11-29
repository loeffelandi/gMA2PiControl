"""Write normalisation of ``banks`` for compact profiles (device-profile-files 2.1)."""

from __future__ import annotations

import tomllib

import tomlkit

from ma2pi.config_store.banks import compact_banks
from ma2pi.config_store import ConfigPaths, apply_patch

CURRENT = {"profiles": {"compact": {"bank_count": 4}, "plain": {}}}


def _bank(number, channel=None, notes=None):
    bank = {"number": number}
    if channel is not None:
        bank["channel"] = channel
    if notes is not None:
        bank["notes"] = notes
    return bank


def _banks(patch, name="compact"):
    return compact_banks(patch, CURRENT)["profiles"][name]["banks"]


def test_generated_banks_are_dropped_and_assigned_banks_stay():
    sent = [_bank(1, 1, {"60": "a"}), _bank(2, 2, {}), _bank(3, 3), _bank(4, 4, {})]
    assert _banks({"profiles": {"compact": {"banks": sent}}}) == [sent[0]]


def test_non_default_channel_keeps_the_bank():
    sent = [_bank(1, 9), _bank(2, 2)]
    assert _banks({"profiles": {"compact": {"banks": sent}}}) == [sent[0]]


def test_clearing_all_assignments_removes_the_key():
    sent = [_bank(n, n, {}) for n in range(1, 5)]
    assert _banks({"profiles": {"compact": {"banks": sent}}}) is None


def test_profile_without_bank_count_is_written_as_sent():
    sent = [_bank(1, 1, {}), _bank(2, 2, {})]
    patch = {"profiles": {"plain": {"banks": sent}}}
    assert compact_banks(patch, CURRENT) == patch


def test_bank_count_in_the_same_patch_counts():
    sent = [_bank(1, 1, {}), _bank(5, 5, {})]
    patch = {"profiles": {"plain": {"bank_count": 4, "banks": sent}}}
    assert compact_banks(patch, CURRENT)["profiles"]["plain"]["banks"] == [sent[1]]


def test_bank_above_bank_count_is_kept_for_the_validator():
    sent = [_bank(5, 5, {})]
    assert _banks({"profiles": {"compact": {"banks": sent}}}) == sent


def test_patch_without_banks_is_untouched():
    patch = {"ma2": {"port": 80}, "profiles": {"compact": {"label": "x"}}}
    assert compact_banks(patch, CURRENT) == patch


def test_file_text_stays_compact_and_keeps_comments(tmp_path):
    paths = ConfigPaths(state_dir=tmp_path / "state", etc_dir=tmp_path / "etc")
    paths.state_dir.mkdir(parents=True)
    paths.config.write_text(
        "# Kopf\n[profiles.compact]\nbank_count = 4  # vier\n"
        'control_groups = [{ prefix = "k", kind = "button", count = 2 }]  # Gruppen\n',
        encoding="utf-8",
    )
    banks = [_bank(n, n, {}) for n in range(1, 5)]
    banks[0]["notes"] = {"60": "k_1"}
    apply_patch(paths, {"profiles": {"compact": {"banks": banks}}}, owner=None)

    text = paths.config.read_text(encoding="utf-8")
    assert "# Kopf" in text and "# vier" in text and "# Gruppen" in text
    assert text.count("[[profiles.compact.banks]]") == 1
    assert "bank_count = 4" in text

    apply_patch(paths, {"profiles": {"compact": {"banks": [_bank(n, n, {}) for n in range(1, 5)]}}}, owner=None)
    text = paths.config.read_text(encoding="utf-8")
    assert "banks" not in tomllib.loads(text)["profiles"]["compact"]
    assert "# Gruppen" in text
    assert tomlkit.parse(text)["profiles"]["compact"]["bank_count"] == 4
