from __future__ import annotations

import copy
import dataclasses
import tomllib
from pathlib import Path

import pytest

from ma2pi.config import AppConfig, load_config, parse_config

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config.toml"


def _neutral_main_text() -> str:
    """Shipped ``config.toml`` (occupancy lives in ``scenarios.d/standard.toml``)."""

    return CONFIG_PATH.read_text(encoding="utf-8")


def _neutral_scenario_text() -> str:
    """``scenarios.d/standard.toml`` without the ENC software-bank example.

    The shipped file turns software banks on for the ENC (``bank_size = 10``
    and the Nipple + column keys / U1..U4 selection).  Most tests describe the plain device
    banks and would otherwise all have to know about it; the golden files and
    ``test_software_banks_*`` read the real file.
    """

    import tomlkit

    path = CONFIG_PATH.parent / "scenarios.d" / "standard.toml"
    document = tomlkit.parse(path.read_text(encoding="utf-8"))
    mapping = document["mapping"]
    mapping.pop("bank_select", None)
    banks = mapping.get("device_banks")
    if banks is not None:
        banks.pop("midicraft-enc", None)
        if not banks:
            mapping.pop("device_banks")
    return tomlkit.dumps(document)


@pytest.fixture(scope="session")
def neutral_config_path(tmp_path_factory) -> Path:
    import shutil

    base = tmp_path_factory.mktemp("shipped")
    path = base / "config.toml"
    path.write_text(_neutral_main_text(), encoding="utf-8")
    shutil.copytree(CONFIG_PATH.parent / "profiles.d", base / "profiles.d")
    scenarios = base / "scenarios.d"
    scenarios.mkdir()
    (scenarios / "standard.toml").write_text(_neutral_scenario_text(), encoding="utf-8")
    return path


@pytest.fixture
def config(neutral_config_path) -> AppConfig:
    loaded = load_config(neutral_config_path)
    # Most tests exercise the API without the PIN gate; auth has its own tests.
    return dataclasses.replace(
        loaded, web=dataclasses.replace(loaded.web, pin_enabled=False)
    )


def load_raw_config() -> dict:
    """The shipped configuration as one raw table: main, profiles and the active scenario."""

    from ma2pi.config.profiles.files import fs_reader, merge_profile_files
    from ma2pi.config.scenarios.files import merge_scenario_files

    main = tomllib.loads(_neutral_main_text())
    if "profiles_dir" in main:
        merged, _ = merge_profile_files(main, main["profiles_dir"], fs_reader(CONFIG_PATH.parent)(main["profiles_dir"]))
        merged.pop("profiles_dir")
        main = merged
    if "scenarios_dir" in main:
        files = {"standard.toml": tomllib.loads(_neutral_scenario_text())}
        overlay = merge_scenario_files(main, main["scenarios_dir"], files)
        main = overlay.data
    # The MIDICRAFT profiles ship compact; most tests edit the written-out form,
    # which test_profile_templates_equivalence proves to mean the same.
    written = tomllib.loads((Path(__file__).parent / "fixtures" / "midicraft_written.toml").read_text(encoding="utf-8"))
    main["profiles"].update(written["profiles"])
    main["layouts"].update(written["layouts"])
    return main


def copy_shipped_config(destination: Path) -> None:
    """Copy ``config.toml`` and ``profiles.d`` next to ``destination`` (a ``config.toml`` path)."""

    import shutil

    destination.write_text(_neutral_main_text(), encoding="utf-8")
    profiles = CONFIG_PATH.parent / "profiles.d"
    if profiles.is_dir():
        shutil.copytree(profiles, destination.parent / "profiles.d", dirs_exist_ok=True)
    scenarios = destination.parent / "scenarios.d"
    scenarios.mkdir(exist_ok=True)
    (scenarios / "standard.toml").write_text(_neutral_scenario_text(), encoding="utf-8")


def full_payload(config: AppConfig) -> dict:
    """What a full GET -> PUT round trip sends, minus what the UI never writes.

    Control inventories of compact profiles (``control_groups``) and layouts are
    hardware description; a patch carrying them is refused or would write them
    out, so a round trip leaves them out.
    """

    from ma2pi.web.serialize import redacted_config

    payload = redacted_config(config)
    payload.pop("layouts", None)
    payload.pop("scenarios", None)
    payload.pop("scenarios_dir", None)
    for name, profile in payload.get("profiles", {}).items():
        if name in config.profile_files and profile.get("banks"):
            profile.pop("controls", None)
    return payload


@pytest.fixture
def raw_config() -> dict:
    return load_raw_config()


@pytest.fixture
def make_config(raw_config):
    def _make(mutator=None) -> AppConfig:
        data = copy.deepcopy(raw_config)
        if mutator is not None:
            mutator(data)
        return parse_config(data, source_path="<test>")

    return _make


@pytest.fixture
def small_config(make_config) -> AppConfig:
    """A fast client config with a fake password source."""

    def mutate(data):
        data["ma2"]["host"] = "127.0.0.1"
        data["ma2"]["port"] = 9
        data["ma2"]["password_file"] = None
        data["ma2"]["password_env"] = "MA2PI_TEST_PASSWORD"
        data["ma2"]["hardkey_transport"] = "native"
        data["ma2"]["keepalive_interval"] = 0.05
        data["reconnect"]["initial_delay"] = 0.01
        data["reconnect"]["max_delay"] = 0.05
        data["reconnect"]["jitter"] = 0.0
        data["reconnect"]["login_failure_delay"] = 0.02
        data["rate_limit"]["messages_per_second"] = 40
        data["rate_limit"]["burst"] = 50

    return make_config(mutate)


@pytest.fixture(autouse=True)
def test_password(monkeypatch):
    monkeypatch.setenv("MA2PI_TEST_PASSWORD", "secret")


class NullSink:
    """Shared no-op ``ActionSink`` test double matching ``MappingEngine``."""

    def press(self, keyname: str, hold: bool = False) -> None:
        pass

    def release(self, keyname: str) -> None:
        pass

    def command(self, text: str) -> None:
        pass

    def encoder_slot(self, slot: int, delta: float, screen: bool = False) -> None:
        pass

    def encoder_attribute(self, name: str, value: float) -> None:
        pass

    def toggle_screen_mode(self) -> None:
        pass

    def encoder_press(self, slot: int, pressed: bool, screen: bool = False) -> None:
        pass

    def encoder_resolution(self, slot: int, screen: bool = False) -> None:
        pass

    def screen_shortcut(self, screen: int) -> None:
        pass
