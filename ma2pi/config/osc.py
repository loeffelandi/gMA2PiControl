"""``[osc]``: UDP receiver that maps OSC addresses to MSC or Web Remote commands."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Mapping

from . import limits as lim
from .errors import ConfigError
from .fields import bool_, choice, int_, reject_unknown, string, table

MSC_COMMANDS = frozenset(
    {"go", "stop", "resume", "timed_go", "set", "fire", "go_off"}
)
Via = Literal["msc", "command"]


#: Protocols the receiver translates into MSC.  Not a per-cue route list.
MSC_PROTOCOLS = frozenset({"qlab", "cue"})
#: ``cue`` sends the cue alone.  ``exec_page`` reads ``exec.page`` from the address.
MSC_MODES = frozenset({"cue", "exec_page"})


@dataclass(frozen=True, slots=True)
class OscMscSettings:
    """Ethernet-MSC destination.  ``host`` ``None`` uses ``[ma2].host``.

    ``enabled`` gates every MSC packet.  ``protocols`` name the OSC dialect.
    ``mode`` ``cue`` sends the cue alone.  ``mode`` ``exec_page`` reads
    ``exec.page`` from the address.  ``page`` and ``exec`` are kept for older
    files and are not stamped onto protocol packets.
    """

    host: str | None = None
    port: int = lim.MSC_PORT_DEFAULT
    page: str = "1"
    exec: str = "1"
    protocols: tuple[str, ...] = ()
    mode: str = "cue"
    enabled: bool = False


@dataclass(frozen=True, slots=True)
class OscRoute:
    """One OSC address pattern and its destination."""

    match: str
    via: Via
    #: MSC verb (``go``, ``stop``, …) when ``via == "msc"``.
    command: str = ""
    #: Web Remote command line when ``via == "command"``.
    text: str = ""
    cue: str = ""
    page: str = ""
    exec: str = ""
    time: str = ""
    fader: str = ""
    value: str = ""
    macro: str = ""


@dataclass(frozen=True, slots=True)
class OscSettings:
    """OSC receiver.  Off by default."""

    enabled: bool = False
    bind: str = "0.0.0.0"
    port: int = lim.OSC_PORT_DEFAULT
    allow_commands: bool = False
    msc: OscMscSettings = field(default_factory=OscMscSettings)
    routes: tuple[OscRoute, ...] = ()


def parse_osc(raw: Any) -> OscSettings:
    path = "osc"
    data = table(raw, path)
    reject_unknown(
        data,
        {"enabled", "bind", "port", "allow_commands", "msc", "routes"},
        path,
    )
    enabled = bool_(data.get("enabled", False), f"{path}.enabled")
    bind = string(data.get("bind", "0.0.0.0"), f"{path}.bind")
    port = int_(data.get("port", lim.OSC_PORT_DEFAULT), f"{path}.port")
    if not lim.PORT_MIN <= port <= lim.PORT_MAX:
        raise ConfigError(
            f"{path}.port", f"muss zwischen {lim.PORT_MIN} und {lim.PORT_MAX} liegen"
        )
    allow_commands = bool_(
        data.get("allow_commands", False), f"{path}.allow_commands"
    )
    msc = _parse_msc(data.get("msc", {}))
    routes = _parse_routes(data.get("routes", []))
    return OscSettings(
        enabled=enabled,
        bind=bind,
        port=port,
        allow_commands=allow_commands,
        msc=msc,
        routes=routes,
    )


def _parse_msc(raw: Any) -> OscMscSettings:
    path = "osc.msc"
    data = table(raw, path)
    reject_unknown(
        data, {"host", "port", "page", "exec", "protocols", "mode", "enabled"}, path
    )
    host = None
    if "host" in data and data["host"] is not None:
        host = string(data["host"], f"{path}.host")
    port = int_(data.get("port", lim.MSC_PORT_DEFAULT), f"{path}.port")
    if not lim.MSC_PORT_MIN <= port <= lim.MSC_PORT_MAX:
        raise ConfigError(
            f"{path}.port",
            f"muss zwischen {lim.MSC_PORT_MIN} und {lim.MSC_PORT_MAX} liegen",
        )
    page = _whole_number(data.get("page", "1"), f"{path}.page")
    exec_ = _whole_number(data.get("exec", "1"), f"{path}.exec")
    protocols = _parse_protocols(data.get("protocols", []), f"{path}.protocols")
    mode = choice(data.get("mode", "cue"), f"{path}.mode", set(MSC_MODES))
    enabled = bool_(data.get("enabled", False), f"{path}.enabled")
    return OscMscSettings(
        host=host,
        port=port,
        page=page,
        exec=exec_,
        protocols=protocols,
        mode=mode,
        enabled=enabled,
    )


def _whole_number(value: Any, path: str) -> str:
    """Positive integer as text.  Accepts ``1`` and ``\"1\"``."""

    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise ConfigError(path, "muss eine positive ganze Zahl sein")
    text = str(value).strip()
    if not text.isdigit() or int(text) < 1:
        raise ConfigError(path, "muss eine positive ganze Zahl sein")
    return str(int(text))


def _parse_protocols(raw: Any, path: str) -> tuple[str, ...]:
    if not isinstance(raw, list):
        raise ConfigError(path, "muss eine Liste sein")
    names: list[str] = []
    for index, item in enumerate(raw):
        name = choice(item, f"{path}[{index}]", set(MSC_PROTOCOLS))
        if name in names:
            raise ConfigError(f"{path}[{index}]", "ist doppelt")
        names.append(name)
    return tuple(names)


def _parse_routes(raw: Any) -> tuple[OscRoute, ...]:
    path = "osc.routes"
    if not isinstance(raw, list):
        raise ConfigError(path, "muss eine Liste sein")
    routes: list[OscRoute] = []
    for index, item in enumerate(raw):
        routes.append(_parse_route(item, f"{path}[{index}]"))
    return tuple(routes)


def _parse_route(raw: Any, path: str) -> OscRoute:
    data = table(raw, path)
    reject_unknown(
        data,
        {
            "match",
            "via",
            "command",
            "text",
            "cue",
            "page",
            "exec",
            "time",
            "fader",
            "value",
            "macro",
        },
        path,
    )
    match = string(data.get("match", ""), f"{path}.match")
    if not match.startswith("/"):
        raise ConfigError(f"{path}.match", "muss mit / beginnen")
    via = choice(data.get("via", "msc"), f"{path}.via", {"msc", "command"})
    command = string(data.get("command", ""), f"{path}.command", allow_empty=True)
    text = string(data.get("text", ""), f"{path}.text", allow_empty=True)
    if via == "msc":
        if command not in MSC_COMMANDS:
            raise ConfigError(
                f"{path}.command",
                f"muss einer von {', '.join(sorted(MSC_COMMANDS))} sein",
            )
    else:
        if not text.strip():
            raise ConfigError(f"{path}.text", "darf bei via = \"command\" nicht leer sein")
    return OscRoute(
        match=match,
        via=via,  # type: ignore[arg-type]
        command=command,
        text=text,
        cue=string(data.get("cue", ""), f"{path}.cue", allow_empty=True),
        page=string(data.get("page", ""), f"{path}.page", allow_empty=True),
        exec=string(data.get("exec", ""), f"{path}.exec", allow_empty=True),
        time=string(data.get("time", ""), f"{path}.time", allow_empty=True),
        fader=string(data.get("fader", ""), f"{path}.fader", allow_empty=True),
        value=string(data.get("value", ""), f"{path}.value", allow_empty=True),
        macro=string(data.get("macro", ""), f"{path}.macro", allow_empty=True),
    )


def route_as_dict(route: OscRoute) -> dict[str, Any]:
    """TOML-/API-Form einer Route; leere optionale Felder entfallen."""

    out: dict[str, Any] = {"match": route.match, "via": route.via}
    if route.via == "msc":
        out["command"] = route.command
    else:
        out["text"] = route.text
    for key in ("cue", "page", "exec", "time", "fader", "value", "macro"):
        value = getattr(route, key)
        if value:
            out[key] = value
    return out


def routes_as_dicts(routes: Mapping[int, OscRoute] | tuple[OscRoute, ...]) -> list[dict[str, Any]]:
    items = routes.values() if isinstance(routes, Mapping) else routes
    return [route_as_dict(route) for route in items]
