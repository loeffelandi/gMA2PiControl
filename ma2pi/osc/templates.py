"""OSC route templates that expand into ``[[osc.routes]]`` rows."""

from __future__ import annotations

from typing import Any

from ..config.osc import OscRoute, route_as_dict

TEMPLATE_IDS = ("qlab", "cue", "command")


def list_templates() -> list[dict[str, str]]:
    """UI list: id and German label.  No invented media-server dictionaries."""

    return [
        {"id": "qlab", "label": "QLab"},
        {"id": "cue", "label": "Cue-Nummer"},
        {"id": "command", "label": "Befehlszeile"},
    ]


def protocol_routes(protocol_id: str, *, mode: str = "cue") -> tuple[OscRoute, ...]:
    """MSC routes for one standard protocol.

    ``cue`` puts only the cue number in the packet.  ``exec_page`` reads one
    address segment ``exec.page`` (``/exec/5.1/cue/12/start``) and appends it.
    """

    if protocol_id not in {"qlab", "cue"}:
        raise ValueError(f"unbekanntes Protokoll {protocol_id!r}")
    if mode == "exec_page":
        return _routes_for(
            protocol_id, page="", exec="{target}", prefix="/exec/{target}"
        )
    if mode != "cue":
        raise ValueError(f"unbekannter MSC-Modus {mode!r}")
    return _routes_for(protocol_id, page="", exec="")


def apply_template(
    template_id: str, *, page: str = "1", exec: str = "1"
) -> list[dict[str, Any]]:
    """Return route dicts for ``page`` / ``exec``.  Unknown id raises ``ValueError``."""

    if template_id not in TEMPLATE_IDS:
        raise ValueError(f"unbekannte Vorlage {template_id!r}")
    routes = _routes_for(template_id, page=str(page), exec=str(exec))
    return [route_as_dict(route) for route in routes]


def _routes_for(
    template_id: str, *, page: str, exec: str, prefix: str = ""
) -> tuple[OscRoute, ...]:
    if template_id == "qlab":
        return _qlab(page, exec, prefix=prefix)
    if template_id == "cue":
        return _cue(page, exec, prefix=prefix)
    return (
        OscRoute(match="/cmd", via="command", text="$1"),
    )


def _msc(
    match: str,
    command: str,
    *,
    cue: str = "",
    page: str = "",
    exec: str = "",
) -> OscRoute:
    return OscRoute(
        match=match,
        via="msc",
        command=command,
        cue=cue,
        page=page,
        exec=exec,
    )


def _qlab(page: str, exec: str, *, prefix: str = "") -> tuple[OscRoute, ...]:
    """QLab start/stop/pause/resume (+ workspace) and panic as Go Off.

    Pause maps to MSC Stop because grandMA2 has no Pause verb.
    """

    pairs = (
        ("start", "go", "{cue}"),
        ("stop", "stop", "0"),
        ("pause", "stop", "0"),
        ("resume", "resume", "{cue}"),
    )
    routes: list[OscRoute] = []
    for suffix, command, cue in pairs:
        routes.append(
            _msc(
                f"{prefix}/cue/{{cue}}/{suffix}",
                command,
                cue=cue,
                page=page,
                exec=exec,
            )
        )
        routes.append(
            _msc(
                f"/workspace/*{prefix}/cue/{{cue}}/{suffix}",
                command,
                cue=cue,
                page=page,
                exec=exec,
            )
        )
    routes.append(_msc(f"{prefix}/panic", "go_off", cue="0", page=page, exec=exec))
    routes.append(
        _msc(f"/workspace/*{prefix}/panic", "go_off", cue="0", page=page, exec=exec)
    )
    return tuple(routes)


def _cue(page: str, exec: str, *, prefix: str = "") -> tuple[OscRoute, ...]:
    return (
        _msc(f"{prefix}/cue/{{cue}}/go", "go", cue="{cue}", page=page, exec=exec),
        _msc(f"{prefix}/cue/{{cue}}/stop", "stop", cue="0", page=page, exec=exec),
        _msc(f"{prefix}/cue/{{cue}}/off", "go_off", cue="0", page=page, exec=exec),
    )
