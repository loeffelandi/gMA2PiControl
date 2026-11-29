"""Tests for the configuration read/write and connection-test API."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from aiohttp.test_utils import TestClient, TestServer

from ma2pi.config import load_config
from ma2pi.config_store import ConfigPaths
from ma2pi.ma2_client import ConnectionCheck
from ma2pi.mapping import MappingEngine
from ma2pi.runtime import ConfigStore
from ma2pi.web import create_app
from ma2pi.web.serialize import redacted_config

ROOT = Path(__file__).resolve().parents[1]


from .conftest import NullSink, copy_shipped_config


def _setup(tmp_path: Path, *, tester=None) -> tuple[ConfigPaths, ConfigStore]:
    paths = ConfigPaths(state_dir=tmp_path / "state", etc_dir=tmp_path / "etc")
    paths.state_dir.mkdir(parents=True)
    copy_shipped_config(paths.config)
    _disable_pin(paths.config)
    config = load_config(paths.config)
    engine = MappingEngine(config, NullSink())
    return paths, ConfigStore(config, engine, paths, tester=tester)


def _disable_pin(path: Path) -> None:
    import tomlkit

    document = tomlkit.parse(path.read_text(encoding="utf-8"))
    document["web"]["pin_enabled"] = False
    path.write_text(tomlkit.dumps(document), encoding="utf-8")


async def _app(store: ConfigStore) -> TestClient:
    client = TestClient(
        TestServer(
            create_app(
                store.config,
                dist_dir=Path("/nonexistent"),
                config_store=store,
            )
        )
    )
    await client.start_server()
    return client


def test_redacted_config_contains_no_password_material(config):
    payload = redacted_config(config)
    ma2 = payload["ma2"]

    assert "password_file" not in ma2
    assert "password_env" not in ma2
    assert "password" not in ma2
    assert ma2["password_set"] is True
    assert "source_path" not in payload
    assert "token" not in payload["mcp"]
    assert payload["mcp"]["token_set"] is False
    assert payload["mcp"]["write"] is False
    assert payload["mcp"]["allow_commands"] is False


async def test_get_config_never_returns_mcp_token(tmp_path):
    _, store = _setup(tmp_path)
    token = "0123456789abcdef"
    await store.apply({"mcp": {"token": token, "write": True}})
    client = await _app(store)
    try:
        response = await client.get("/api/config")
        assert response.status == 200
        text = await response.text()
        body = json.loads(text)
        assert token not in text
        assert "token" not in body["mcp"]
        assert body["mcp"]["token_set"] is True
        assert body["mcp"]["write"] is True
    finally:
        await client.close()


async def test_put_mcp_token_is_write_only_and_token_set_is_ignored(tmp_path):
    paths, store = _setup(tmp_path)
    client = await _app(store)
    headers = {"X-Ma2pi-Request": "1"}
    token = "0123456789abcdef"
    try:
        written = await client.put(
            "/api/config", json={"mcp": {"token": token}}, headers=headers
        )
        assert written.status == 200
        text = await written.text()
        assert token not in text
        body = await written.json()
        assert body["config"]["mcp"]["token_set"] is True
        assert "token" not in body["config"]["mcp"]
        assert load_config(paths.config).mcp.token == token

        ignored = await client.put(
            "/api/config",
            json={"mcp": {"token_set": False, "write": True}},
            headers=headers,
        )
        assert ignored.status == 200
        after_ignore = load_config(paths.config)
        assert after_ignore.mcp.token == token
        assert after_ignore.mcp.write is True
        ignored_body = await ignored.json()
        assert ignored_body["config"]["mcp"]["token_set"] is True
        assert ignored_body["config"]["mcp"]["write"] is True

        cleared = await client.put(
            "/api/config", json={"mcp": {"token": ""}}, headers=headers
        )
        assert cleared.status == 200
        assert load_config(paths.config).mcp.token == ""
        get_body = await (await client.get("/api/config")).json()
        assert get_body["mcp"]["token_set"] is False
        assert "token" not in get_body["mcp"]
    finally:
        await client.close()


async def test_get_config_never_returns_password(tmp_path):
    _, store = _setup(tmp_path)
    client = await _app(store)
    try:
        response = await client.get("/api/config")
        assert response.status == 200
        text = await response.text()
        body = json.loads(text)
        assert "password" not in body["ma2"]
        assert body["ma2"]["password_set"] is True
        assert "ma2.password" not in text
    finally:
        await client.close()


async def test_put_password_is_write_only(tmp_path):
    seen: dict[str, str | None] = {}

    async def tester(candidate, password):
        seen["password"] = password
        return ConnectionCheck(
            session=3,
            username=candidate.ma2.username,
            target="ws://test",
            reused=False,
        )

    paths, store = _setup(tmp_path, tester=tester)
    client = await _app(store)
    headers = {"X-Ma2pi-Request": "1"}
    try:
        response = await client.put(
            "/api/config",
            json={"ma2": {"password": "s3cret"}},
            headers=headers,
        )
        assert response.status == 200
        text = await response.text()
        assert "s3cret" not in text
        assert paths.password.read_text(encoding="utf-8").strip() == "s3cret"
        assert seen["password"] == "s3cret"

        loaded = load_config(paths.config)
        assert loaded.ma2.password_file == str(paths.password)

        body = await (await client.get("/api/config")).json()
        assert "s3cret" not in json.dumps(body)
        assert body["ma2"]["password_set"] is True
        assert "password_file" not in body["ma2"]
    finally:
        await client.close()


async def test_put_rejects_invalid_config_without_writing(tmp_path):
    paths, store = _setup(tmp_path)
    before = paths.config.read_bytes()
    client = await _app(store)
    try:
        response = await client.put(
            "/api/config",
            json={"ma2": {"port": 70000}},
            headers={"X-Ma2pi-Request": "1"},
        )
        assert response.status == 422
        body = await response.json()
        assert body["error"] == "validation_error"
        assert "ma2.port" in body["detail"]
        assert paths.config.read_bytes() == before
    finally:
        await client.close()


async def test_put_sets_and_removes_screen_encoders(tmp_path):
    _, store = _setup(tmp_path)
    client = await _app(store)
    headers = {"X-Ma2pi-Request": "1"}
    try:
        response = await client.put(
            "/api/config",
            json={
                "mapping": {
                    "screen_encoders": {
                        "1": 5,
                        "2": 6,
                        "3": None,
                        "4": None,
                    }
                }
            },
            headers=headers,
        )
        assert response.status == 200
        assert store.config.mapping.screen_encoders == {
            1: 5,
            2: 6,
        }

        response = await client.put(
            "/api/config",
            json={"mapping": {"screen_encoders": {"2": None}}},
            headers=headers,
        )
        assert response.status == 200
        assert store.config.mapping.screen_encoders == {1: 5}
        body = await (await client.get("/api/config")).json()
        assert body["mapping"]["screen_encoders"] == {"1": 5}
    finally:
        await client.close()


async def test_validate_does_not_write(tmp_path):
    paths, store = _setup(tmp_path)
    before = paths.config.read_bytes()
    client = await _app(store)
    headers = {"X-Ma2pi-Request": "1"}
    try:
        valid = await client.post(
            "/api/config/validate",
            json={"logging": {"level": "DEBUG"}},
            headers=headers,
        )
        assert valid.status == 200
        assert await valid.json() == {"valid": True}
        assert paths.config.read_bytes() == before

        invalid = await client.post(
            "/api/config/validate",
            json={"ma2": {"port": 70000}},
            headers=headers,
        )
        assert invalid.status == 422
    finally:
        await client.close()


async def test_connection_test_returns_no_password(tmp_path):
    seen: dict[str, str | None] = {}

    async def tester(candidate, password):
        seen["password"] = password
        seen["host"] = candidate.ma2.host
        return ConnectionCheck(
            session=9,
            username=candidate.ma2.username,
            target="ws://test",
            reused=False,
        )

    _, store = _setup(tmp_path, tester=tester)
    client = await _app(store)
    try:
        response = await client.post(
            "/api/test-connection",
            json={
                "host": "10.0.0.9",
                "port": 80,
                "username": "svt",
                "password": "s3cret",
            },
            headers={"X-Ma2pi-Request": "1"},
        )
        assert response.status == 200
        text = await response.text()
        assert "s3cret" not in text
        body = json.loads(text)
        assert body["session"] == 9
        assert body["username"] == "svt"
        assert seen["password"] == "s3cret"
        assert seen["host"] == "10.0.0.9"
    finally:
        await client.close()


def test_redacted_config_contains_layouts_profiles_and_bank_layers(make_config):
    def mutate(data):
        data["led"]["enabled"] = False
        data["profiles"]["bank-test"] = {
            "controls": [{"id": "bt_fader", "kind": "fader"}],
            "banks": [{"number": 1, "notes": {"70": "bt_fader"}}],
        }
        data["devices"]["banktest"] = {
            "backend": "midi",
            "vendor_id": 0x04D8,
            "product_id": 0x1234,
            "profile": "bank-test",
        }
        data["layouts"] = {
            "surface": {
                "profile": "bank-test",
                "columns": 1,
                "rows": [{"cells": [{"label": "F", "control": "bt_fader"}]}],
            }
        }
        data["mapping"]["device_banks"] = {
            "banktest": {"bank_size": 5, "1": {"ma_page": 2}}
        }

    config = make_config(mutate)
    data = redacted_config(config)
    assert data["layouts"]["surface"]["columns"] == 1
    assert data["layouts"]["surface"]["profile"] == "bank-test"
    assert data["profiles"]["bank-test"]["banks"][0]["notes"] == {"70": "bt_fader"}
    assert data["mapping"]["device_banks"]["banktest"]["bank_size"] == 5
    assert data["mapping"]["device_banks"]["banktest"]["1"]["ma_page"] == 2
    assert "banks" not in data["mapping"]["device_banks"]["banktest"]
    assert "password_file" not in data["ma2"]
    assert "pin" not in data["web"]


async def test_redacted_config_roundtrips_cleanly_through_prepare_patch(tmp_path):
    from ma2pi.config_store import prepare_patch

    from .conftest import full_payload

    paths, store = _setup(tmp_path)
    payload = full_payload(store.config)
    cleaned = store._clean_patch(payload, None)
    prepared = prepare_patch(
        paths,
        cleaned,
        validate=lambda raw: load_config(paths.config).__class__
        if False
        else store._validate(raw),
    )
    assert prepared.candidate.mapping.encoders == store.config.mapping.encoders
    assert prepared.candidate.mapping.device_banks == store.config.mapping.device_banks


async def test_put_config_strips_password_file_and_list_nones(tmp_path):
    paths, store = _setup(tmp_path)
    secret_probe = tmp_path / "probe.txt"
    secret_probe.write_text("do-not-read", encoding="utf-8")
    client = await _app(store)
    headers = {"X-Ma2pi-Request": "1"}
    try:
        response = await client.put(
            "/api/config",
            json={
                "ma2": {
                    "password_file": str(secret_probe),
                    "password_env": "EVIL_ENV",
                },
                "mapping": {
                    "encoders": [
                        {"id": 1, "slot": 1, "attribute": None},
                        {"id": 2, "slot": 2, "attribute": None},
                        {"id": 3, "slot": 3, "attribute": None},
                        {"id": 4, "slot": 4, "attribute": None},
                    ]
                },
            },
            headers=headers,
        )
        assert response.status == 200
        loaded = load_config(paths.config)
        assert loaded.ma2.password_file != str(secret_probe)
        assert loaded.ma2.password_env is None
    finally:
        await client.close()


async def test_store_roundtrips_led_feedback_fields_and_keeps_others(tmp_path):
    paths, store = _setup(tmp_path)

    updated = await store.apply(
        {
            "profiles": {
                "midicraft-enc": {
                    "led_feedback": {"enabled": False, "frame_interval_ms": 50}
                }
            }
        }
    )

    feedback = updated.profiles["midicraft-enc"].led_feedback
    assert feedback.enabled is False
    assert feedback.frame_interval_ms == 50
    # Keys that the patch does not mention survive the merge.
    assert feedback.protocol == "midicraft-v2"
    assert feedback.notes is not None and 65 in feedback.notes

    # An unrelated edit keeps the new fields in the file on disk.
    await store.apply({"logging": {"level": "DEBUG"}})
    reloaded = load_config(paths.config)
    again = reloaded.profiles["midicraft-enc"].led_feedback
    assert again.enabled is False
    assert again.frame_interval_ms == 50


def test_redacted_config_roundtrips_midi_remote_and_transport(make_config):
    def mutate(data):
        data["midi_remote"] = {"enabled": True, "channels": [15, 16], "sync": "check"}
        data["mapping"]["playbacks"]["mc_click_1"]["transport"] = "web"

    cfg = make_config(mutate)
    payload = redacted_config(cfg)
    assert payload["midi_remote"] == {
        "enabled": True,
        "port": 5004,
        "channels": [15, 16],
        "sync": "check",
        "telnet_port": 30000,
    }
    assert payload["mapping"]["playbacks"]["mc_click_1"]["transport"] == "web"
    assert "transport" not in payload["mapping"]["playbacks"]["mc_click_2"]

    def reapply(data):
        data["midi_remote"] = payload["midi_remote"]
        data["mapping"]["playbacks"] = payload["mapping"]["playbacks"]

    again = make_config(reapply)
    assert again.midi_remote == cfg.midi_remote
    assert again.mapping.playbacks == cfg.mapping.playbacks


def test_redacted_config_roundtrips_asl_feedback(make_config):
    def mutate(data):
        data["profiles"]["asl-mk2-e4b3"]["led_feedback"] = {
            "protocol": "asl-mk2",
            "dark_level": 10,
            "colors": {"blue": 80},
        }

    cfg = make_config(mutate)
    payload = redacted_config(cfg)
    feedback = payload["profiles"]["asl-mk2-e4b3"]["led_feedback"]
    assert feedback["protocol"] == "asl-mk2"
    assert (feedback["bright_level"], feedback["dark_level"]) == (127, 10)
    assert feedback["colors"] == {"blue": 80}
    midicraft = payload["profiles"]["midicraft-enc"]["led_feedback"]
    assert "colors" not in midicraft and "dark_level" not in midicraft


def test_redacted_config_preserves_custom_encoder_dot_control_id(make_config):
    from ma2pi.config import parse_config

    def mutate(data):
        data["profiles"]["banked-enc"] = {
            "controls": [
                {"id": "encoder.pan", "kind": "relative-encoder", "encoder_id": 9}
            ],
            "banks": [{"number": 1, "channel": 1, "notes": {"40": "encoder.pan"}}],
        }

    cfg = make_config(mutate)
    payload = redacted_config(cfg)
    ctrl = payload["profiles"]["banked-enc"]["controls"][0]
    assert ctrl["id"] == "encoder.pan"
    assert ctrl["encoder_id"] == 9
    payload["ma2"].pop("password_set", None)
    payload["ma2"]["password_env"] = "MA2PI_PASSWORD"
    payload["web"].pop("pin_set", None)
    payload["mcp"].pop("token_set", None)
    reparsed = parse_config(payload, source_path="<roundtrip>")
    assert reparsed.profiles["banked-enc"].controls[0].encoder_id == 9


async def test_get_config_sends_the_generation_as_etag(tmp_path):
    _, store = _setup(tmp_path)
    client = await _app(store)
    try:
        response = await client.get("/api/config")
        assert response.status == 200
        assert response.headers["ETag"] == '"0"'
    finally:
        await client.close()


async def test_put_with_current_generation_succeeds_and_returns_next(tmp_path):
    _, store = _setup(tmp_path)
    client = await _app(store)
    headers = {"X-Ma2pi-Request": "1"}
    try:
        etag = (await client.get("/api/config")).headers["ETag"]
        response = await client.put(
            "/api/config",
            json={"logging": {"level": "DEBUG"}},
            headers={**headers, "If-Match": etag},
        )
        assert response.status == 200
        body = await response.json()
        assert body["generation"] == 1
        assert response.headers["ETag"] == '"1"'
    finally:
        await client.close()


async def test_put_with_stale_generation_is_rejected_without_writing(tmp_path):
    paths, store = _setup(tmp_path)
    client = await _app(store)
    headers = {"X-Ma2pi-Request": "1"}
    try:
        first = await client.put(
            "/api/config", json={"logging": {"level": "DEBUG"}}, headers=headers
        )
        assert first.status == 200
        before = paths.config.read_bytes()
        stale = await client.put(
            "/api/config",
            json={"logging": {"level": "WARNING"}},
            headers={**headers, "If-Match": '"0"'},
        )
        assert stale.status == 412
        body = await stale.json()
        assert body["error"] == "stale_config"
        assert body["generation"] == 1
        assert paths.config.read_bytes() == before
        assert store.generation == 1
    finally:
        await client.close()


async def test_put_with_invalid_if_match_is_a_bad_request(tmp_path):
    _, store = _setup(tmp_path)
    client = await _app(store)
    try:
        response = await client.put(
            "/api/config",
            json={"logging": {"level": "DEBUG"}},
            headers={"X-Ma2pi-Request": "1", "If-Match": "abc"},
        )
        assert response.status == 400
        assert (await response.json())["error"] == "invalid_if_match"
    finally:
        await client.close()


async def test_put_without_if_match_stays_compatible(tmp_path):
    _, store = _setup(tmp_path)
    client = await _app(store)
    try:
        response = await client.put(
            "/api/config",
            json={"logging": {"level": "DEBUG"}},
            headers={"X-Ma2pi-Request": "1"},
        )
        assert response.status == 200
    finally:
        await client.close()


async def test_validation_errors_carry_the_field_path(tmp_path):
    _, store = _setup(tmp_path)
    client = await _app(store)
    headers = {"X-Ma2pi-Request": "1"}
    try:
        cases = [
            (
                {"mapping": {"playbacks": {"mc_click_1": {"page": 0, "executor": 1, "kind": "button", "button": 1}}}},
                "mapping.playbacks.mc_click_1.page",
            ),
            (
                {"mapping": {"playbacks": {"mc_click_1": {"page": 1, "executor": 0, "kind": "button", "button": 1}}}},
                "mapping.playbacks.mc_click_1.executor",
            ),
            (
                {"mapping": {"screen_encoders": {"1": 99}}},
                "mapping.screen_encoders",
            ),
            (
                {"mapping": {"playbacks": {"mc_fader_1": {"page": 1, "executor": 1, "kind": "fader", "transport": "midi"}}}},
                "mapping.playbacks.mc_fader_1.transport",
            ),
        ]
        for patch, expected in cases:
            response = await client.put("/api/config", json=patch, headers=headers)
            assert response.status == 422, patch
            body = await response.json()
            assert body["error"] == "validation_error"
            assert body["field"].startswith(expected), (body, expected)
            assert expected in body["detail"]
    finally:
        await client.close()


async def test_removing_a_profile_a_binding_points_at_is_refused(tmp_path):
    """A hand-edited dangling binding stops the daemon at start; the API never writes one."""

    _, store = _setup(tmp_path)
    client = await _app(store)
    headers = {"X-Ma2pi-Request": "1"}
    try:
        bound = await client.put(
            "/api/config", json={"led": {"fine_control": "mcs_button_10"}}, headers=headers
        )
        assert bound.status == 200
        before = store.config.profiles.keys()
        # Drop every device and layout of the profile, so only the binding can object.
        devices = {
            name: None
            for name, device in store.config.devices.items()
            if device.profile == "midicraft-spot"
        }
        if devices:
            assert (
                await client.put("/api/config", json={"devices": devices}, headers=headers)
            ).status == 200
        response = await client.put(
            "/api/config",
            json={"profiles": {"midicraft-spot": None}, "layouts": {"midicraft-spot": None}},
            headers=headers,
        )
        body = await response.json()
        assert response.status == 422, body
        assert "led.fine_control" in json.dumps(body)
        assert store.config.profiles.keys() == before
        assert store.config.led.fine_control == "mcs_button_10"
    finally:
        await client.close()


async def test_get_config_serves_the_written_out_form_of_a_compact_profile(tmp_path, raw_config):
    from .test_profile_templates_equivalence import _config, _fixture

    written = json.loads(
        json.dumps(redacted_config(_config(raw_config, _fixture("midicraft_written.toml"))))
    )
    paths, store = _setup(tmp_path)
    assert "bank_count" in (paths.state_dir / "profiles.d" / "midicraft-enc.toml").read_text(encoding="utf-8")
    client = await _app(store)
    try:
        response = await client.get("/api/config")
        assert response.status == 200
        body = await response.json()
    finally:
        await client.close()
    for name in ("midicraft-enc", "midicraft-fade"):
        profile = body["profiles"][name]
        assert "bank_count" not in profile and "control_groups" not in profile
        assert len(profile["controls"]) >= 25
        assert [bank["number"] for bank in profile["banks"]] == list(range(1, 17))
    assert body["profiles"] == written["profiles"]
    assert body["layouts"] == written["layouts"]


async def test_ui_bank_patch_keeps_a_compact_profile_compact(tmp_path):
    paths, store = _setup(tmp_path)
    client = await _app(store)
    headers = {"X-Ma2pi-Request": "1"}
    name = "midicraft-enc"
    profile_file = paths.state_dir / "profiles.d" / f"{name}.toml"
    main_before = paths.config.read_bytes()
    try:
        before = await (await client.get("/api/config")).json()
        banks = before["profiles"][name]["banks"]
        assert len(banks) == 16
        banks[1]["notes"] = {"60": banks[0]["notes"]["60"]}
        response = await client.put(
            "/api/config", json={"profiles": {name: {"banks": banks}}}, headers=headers
        )
        assert response.status == 200, await response.text()
        text = profile_file.read_text(encoding="utf-8")
        assert text.count("[[profile.banks]]") == 2
        assert "bank_count = 16" in text
        assert paths.config.read_bytes() == main_before
        after = await (await client.get("/api/config")).json()
        assert after["profiles"][name]["banks"] == banks
        assert after["profiles"][name]["controls"] == before["profiles"][name]["controls"]
    finally:
        await client.close()


async def test_patch_with_controls_against_control_groups_is_rejected(tmp_path):
    paths, store = _setup(tmp_path)
    client = await _app(store)
    before = paths.config.read_bytes()
    try:
        response = await client.put(
            "/api/config",
            json={"profiles": {"midicraft-enc": {"controls": [{"id": "x", "kind": "button"}]}}},
            headers={"X-Ma2pi-Request": "1"},
        )
        assert response.status == 422
        detail = (await response.json())["detail"]
        assert "controls" in detail and "control_groups" in detail
        assert paths.config.read_bytes() == before
    finally:
        await client.close()


async def test_patch_cannot_set_profiles_dir_and_the_api_never_shows_it(tmp_path):
    paths, store = _setup(tmp_path)
    client = await _app(store)
    try:
        body = await (await client.get("/api/config")).json()
        assert "profiles_dir" not in json.dumps(body)
        response = await client.put(
            "/api/config",
            json={"profiles_dir": "/etc/passwd.d", "web": {"pin_enabled": False}},
            headers={"X-Ma2pi-Request": "1"},
        )
        assert response.status == 200, await response.text()
        assert paths.config.read_text(encoding="utf-8").count("profiles_dir") == 1
        assert 'profiles_dir = "profiles.d"' in paths.config.read_text(encoding="utf-8")
        assert "passwd" not in await response.text()
        response = await client.put(
            "/api/config", json={"profiles_dir": "../x"}, headers={"X-Ma2pi-Request": "1"}
        )
        assert response.status == 200
        assert 'profiles_dir = "profiles.d"' in paths.config.read_text(encoding="utf-8")
    finally:
        await client.close()
