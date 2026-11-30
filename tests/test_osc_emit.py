"""MSC command to OSC address, including the free executor page."""

from __future__ import annotations

import pytest

from ma2pi.config.osc import OscOutMessage, OscOutSettings
from ma2pi.osc.emit import osc_addresses, osc_payloads
from ma2pi.osc.msc import MscEvent


def _event(command: str, *, cue: str = "12.000", exec: str | None = None, page: str | None = None) -> MscEvent:
    return MscEvent(command=command, cue=cue, exec=exec, page=page)


def _out(**kwargs: object) -> OscOutSettings:
    return OscOutSettings(**kwargs)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("command", "protocols", "mode", "exec", "page", "expected"),
    [
        ("go", ("qlab",), "cue", None, None, ("/cue/12/start",)),
        ("go", ("qlab",), "exec_page", "5", "1", ("/exec/5.1/cue/12/start",)),
        ("go", ("cue",), "cue", None, None, ("/cue/12/go",)),
        ("go", ("cue",), "exec_page", "5", "1", ("/exec/5.1/cue/12/go",)),
        ("stop", ("qlab",), "cue", None, None, ("/cue/12/stop",)),
        ("resume", ("qlab",), "exec_page", "5", "1", ("/exec/5.1/cue/12/resume",)),
        ("go_off", ("cue",), "cue", None, None, ("/cue/12/off",)),
        ("go_off", ("cue",), "exec_page", "5", "1", ("/exec/5.1/cue/12/off",)),
        ("resume", ("cue",), "cue", None, None, ()),
        ("go_off", ("qlab",), "cue", None, None, ()),
        ("go", ("qlab", "cue"), "cue", None, None, ("/cue/12/start", "/cue/12/go")),
    ],
)
def test_dialect_table(command, protocols, mode, exec, page, expected):
    settings = _out(protocols=protocols, mode=mode)
    assert osc_addresses(_event(command, exec=exec, page=page), settings) == expected


def test_mapped_executor_go_sends_only_the_stored_address():
    settings = _out(
        protocols=("qlab",),
        mode="exec_page",
        messages=(OscOutMessage(page="11", exec="2", address="/panic"),),
    )
    event = _event("go", cue="7.000", exec="2", page="11")
    assert osc_addresses(event, settings) == ("/panic",)


def test_stop_on_a_mapped_executor_stays_on_the_dialect():
    settings = _out(
        protocols=("qlab",),
        messages=(OscOutMessage(page="11", exec="2", address="/panic"),),
    )
    event = _event("stop", cue="7.000", exec="2", page="11")
    assert osc_addresses(event, settings) == ("/cue/7/stop",)


def test_other_executor_stays_on_the_dialect():
    settings = _out(
        protocols=("qlab",),
        mode="exec_page",
        messages=(OscOutMessage(page="11", exec="2", address="/panic"),),
    )
    event = _event("go", cue="7.000", exec="5", page="1")
    assert osc_addresses(event, settings) == ("/exec/5.1/cue/7/start",)


def test_go_without_an_executor_ignores_the_map():
    settings = _out(
        protocols=("qlab",),
        messages=(OscOutMessage(page="11", exec="2", address="/panic"),),
    )
    assert osc_addresses(_event("go"), settings) == ("/cue/12/start",)


def test_set_is_a_fader_float_in_either_mode():
    event = MscEvent(command="set", cue="", exec="3", page="2", value=0.45)
    for mode in ("cue", "exec_page"):
        payloads = osc_payloads(event, _out(protocols=("qlab",), mode=mode))
        assert payloads == (("/exec/3.2/fader", (0.45,)),)
        assert osc_addresses(event, _out(protocols=(), mode=mode)) == ("/exec/3.2/fader",)


def test_addresses_mode_sends_only_a_mapped_go():
    settings = _out(
        mode="addresses",
        protocols=("qlab",),
        messages=(OscOutMessage(page="11", exec="2", address="/panic"),),
    )
    mapped = _event("go", cue="7.000", exec="2", page="11")
    other = _event("go", cue="7.000", exec="5", page="1")
    assert osc_payloads(mapped, settings) == (("/panic", ()),)
    assert osc_addresses(other, settings) == ()
    assert osc_addresses(_event("stop", cue="7.000", exec="2", page="11"), settings) == ()
    assert osc_addresses(_event("go"), settings) == ()
    fader = MscEvent(command="set", cue="", exec="2", page="11", value=1.0)
    assert osc_addresses(fader, settings) == ()
