from __future__ import annotations

import pytest

from ma2pi import PRODUCT_NAME
from ma2pi.cli import main


def test_help_exits_zero(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0
    assert PRODUCT_NAME in capsys.readouterr().out


def test_check_config_exit_zero(config, capsys):
    assert main(["--config", str(config.source_path), "--check-config"]) == 0
    assert "gültig" in capsys.readouterr().out


def test_check_config_error(tmp_path, capsys):
    path = tmp_path / "bad.toml"
    path.write_text("schema_version = 3\n", encoding="utf-8")
    assert main(["--config", str(path), "--check-config"]) == 2
    assert "Konfigurationsfehler" in capsys.readouterr().err


def test_list_devices(monkeypatch, config, capsys):
    from ma2pi.hid_input import DeviceInfo

    monkeypatch.setattr(
        "ma2pi.cli.list_devices",
        lambda: [DeviceInfo("/dev/input/event1", "Cherry", 0x046A, 0x0001, frozenset({"KEY_F1"}))],
    )
    assert main(["--config", str(config.source_path), "--list-devices"]) == 0
    out = capsys.readouterr().out
    assert "event1" in out
    assert "0x046a" in out


def test_dump_input_delegates(monkeypatch, config):
    calls = []

    async def fake(config):
        calls.append(config)
        return 0

    monkeypatch.setattr("ma2pi.cli.run_dump_input", fake)
    assert main(["--config", str(config.source_path), "--dump-input"]) == 0
    assert len(calls) == 1


def test_module_entry_point_is_thin():
    import ma2pi.__main__ as entry

    assert entry.main is main


async def test_run_daemon_shutdown_leaves_no_ma2pi_tasks(monkeypatch, make_config):
    import asyncio
    from ma2pi import daemon as main_mod

    cfg = make_config(lambda d: d["led"].update({"enabled": False}))
    web_calls = []

    async def fake_start_web(*args, **kwargs):
        web_calls.append(args)

    monkeypatch.setattr(main_mod, "start_web", fake_start_web)
    monkeypatch.setattr("ma2pi.hid_input.EvdevSource.list_devices", lambda self: [])
    monkeypatch.setattr("ma2pi.midi_input.list_midi_devices", lambda: [])

    stop_holder: list[asyncio.Event] = []
    orig_event = main_mod.asyncio.Event

    class CapturingEvent(asyncio.Event):
        def __init__(self) -> None:
            super().__init__()
            stop_holder.append(self)

    monkeypatch.setattr(main_mod.asyncio, "Event", CapturingEvent)
    daemon_task = asyncio.create_task(main_mod.run_daemon(cfg, dry_run=True))
    await asyncio.sleep(0.05)
    for ev in stop_holder:
        ev.set()
    rc = await asyncio.wait_for(daemon_task, timeout=3.0)
    assert rc == 0
    assert len(web_calls) == 1
    leaked = [
        t.get_name()
        for t in asyncio.all_tasks()
        if t is not asyncio.current_task() and t.get_name().startswith("ma2pi-") and not t.done()
    ]
    assert leaked == []


def test_check_config_counts_profile_files(tmp_path, raw_config, capsys):
    from .test_profile_files import _split, _write_set

    main_table, files = _split(raw_config)
    path = _write_set(tmp_path, main_table, files)
    assert main(["--config", str(path), "--check-config"]) == 0
    out = capsys.readouterr().out
    assert "Profildateien geladen: 2" in out


def test_check_config_names_a_missing_profile_directory(tmp_path, raw_config, capsys):
    from .test_profile_files import _split, _write_set

    main_table, files = _split(raw_config)
    path = _write_set(tmp_path, main_table, files)
    for entry in (tmp_path / "profiles.d").iterdir():
        entry.unlink()
    (tmp_path / "profiles.d").rmdir()
    assert main(["--config", str(path), "--check-config"]) == 2
    assert "profiles.d" in capsys.readouterr().err


def test_check_config_without_profiles_dir_prints_no_file_count(tmp_path, raw_config, capsys):
    import tomlkit

    path = tmp_path / "config.toml"
    path.write_text(tomlkit.dumps(raw_config), encoding="utf-8")
    assert main(["--config", str(path), "--check-config"]) == 0
    assert "Profildateien" not in capsys.readouterr().out


def test_check_config_accepts_mcp_section(tmp_path, raw_config, capsys):
    import tomlkit

    raw_config["mcp"] = {
        "write": True,
        "allow_commands": False,
        "token": "0123456789abcdef",
    }
    path = tmp_path / "config.toml"
    path.write_text(tomlkit.dumps(raw_config), encoding="utf-8")
    assert main(["--config", str(path), "--check-config"]) == 0
    assert "gültig" in capsys.readouterr().out
