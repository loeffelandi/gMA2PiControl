"""The colour preview and colour edits never reach a device on their own."""

from __future__ import annotations

from ma2pi import led_output

from .test_config_api import _app, _setup


async def test_schema_reads_and_colour_edits_through_the_api_send_no_led_frame(
    tmp_path, monkeypatch
):
    frames: list[tuple[str, tuple]] = []

    def spy(name):
        def record(self, *args, **kwargs):
            frames.append((name, args))

        return record

    for name in ("_write", "open", "enable", "set_color", "set_button", "apply_mode", "set_mode_color"):
        monkeypatch.setattr(led_output.LedOutput, name, spy(name))

    _, store = _setup(tmp_path)
    client = await _app(store)
    try:
        assert (await client.get("/api/config/schema")).status == 200
        assert (await client.get("/api/config")).status == 200
        response = await client.put(
            "/api/config",
            json={"led": {"screen_color": 48, "fine_color": 16}},
            headers={"X-Ma2pi-Request": "1"},
        )
        assert response.status == 200
        assert store.config.led.screen_color == 48
    finally:
        await client.close()

    assert frames == []
