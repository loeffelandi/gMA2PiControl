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
#: Output adds ``addresses``: only a stored executor address, nothing else.
OSC_OUT_MODES = MSC_MODES | {"addresses"}
#: Which Device-ID byte ``[osc.msc]`` writes.  ``all`` is 0x7F.
MSC_SENDS = frozenset({"all", "device", "group"})
MSC_DEVICE_MIN = 0
MSC_DEVICE_MAX = 111
MSC_GROUP_MIN = 1
MSC_GROUP_MAX = 15


@dataclass(frozen=True, slots=True)
class OscMscSettings:
    """Ethernet-MSC destination.  ``host`` ``None`` uses ``[ma2].host``.

    ``enabled`` gates every MSC packet.  ``protocols`` name the OSC dialect.
    ``mode`` ``cue`` sends the cue alone.  ``mode`` ``exec_page`` reads
    ``exec.page`` from the address.  ``page`` and ``exec`` are kept for older
    files and are not stamped onto protocol packets.
    ``send`` picks the Device ID: ``all`` (0x7F), ``device`` or ``group``.
    """

    host: str | None = None
    port: int = lim.MSC_PORT_DEFAULT
    page: str = "1"
    exec: str = "1"
    protocols: tuple[str, ...] = ()
    mode: str = "cue"
    enabled: bool = False
    send: str = "all"
    device: int = 0
    group: int = 1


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
class OscOutTarget:
    """One OSC destination.  ``host`` may be a broadcast address."""

    host: str
    port: int


@dataclass(frozen=True, slots=True)
class OscOutMessage:
    """Go on this console executor sends ``address`` instead of the dialect.

    ``page`` and ``exec`` use the console order of ``Executor <page>.<exec>``.
    """

    page: str
    exec: str
    address: str


@dataclass(frozen=True, slots=True)
class OscOutSettings:
    """MSC in, OSC out.  Off by default.  Independent of the receiver."""

    enabled: bool = False
    port: int = lim.OSC_OUT_PORT_DEFAULT
    mode: str = "cue"
    protocols: tuple[str, ...] = ()
    targets: tuple[OscOutTarget, ...] = ()
    messages: tuple[OscOutMessage, ...] = ()
    device: int = 0
    group: int = 1


@dataclass(frozen=True, slots=True)
class OscSettings:
    """OSC receiver and the separate MSC-to-OSC output.  Both off by default."""

    enabled: bool = False
    bind: str = "0.0.0.0"
    port: int = lim.OSC_PORT_DEFAULT
    allow_commands: bool = False
    msc: OscMscSettings = field(default_factory=OscMscSettings)
    routes: tuple[OscRoute, ...] = ()
    out: OscOutSettings = field(default_factory=OscOutSettings)


def parse_osc(raw: Any) -> OscSettings:
    path = "osc"
    data = table(raw, path)
    reject_unknown(
        data,
        {"enabled", "bind", "port", "allow_commands", "msc", "routes", "out"},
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
    out = _parse_out(data.get("out", {}))
    return OscSettings(
        enabled=enabled,
        bind=bind,
        port=port,
        allow_commands=allow_commands,
        msc=msc,
        routes=routes,
        out=out,
    )


def _parse_msc(raw: Any) -> OscMscSettings:
    path = "osc.msc"
    data = table(raw, path)
    reject_unknown(
        data,
        {"host", "port", "page", "exec", "protocols", "mode", "enabled", "send", "device", "group"},
        path,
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
        send=choice(data.get("send", "all"), f"{path}.send", set(MSC_SENDS)),
        device=_bounded(
            data.get("device", 0),
            f"{path}.device",
            MSC_DEVICE_MIN,
            MSC_DEVICE_MAX,
        ),
        group=_bounded(
            data.get("group", 1),
            f"{path}.group",
            MSC_GROUP_MIN,
            MSC_GROUP_MAX,
        ),
    )


def _parse_out(raw: Any) -> OscOutSettings:
    path = "osc.out"
    data = table(raw, path)
    reject_unknown(
        data,
        {"enabled", "port", "mode", "protocols", "targets", "messages", "device", "group"},
        path,
    )
    port = int_(data.get("port", lim.OSC_OUT_PORT_DEFAULT), f"{path}.port")
    if not lim.MSC_PORT_MIN <= port <= lim.MSC_PORT_MAX:
        raise ConfigError(
            f"{path}.port",
            f"muss zwischen {lim.MSC_PORT_MIN} und {lim.MSC_PORT_MAX} liegen",
        )
    return OscOutSettings(
        enabled=bool_(data.get("enabled", False), f"{path}.enabled"),
        port=port,
        mode=choice(data.get("mode", "cue"), f"{path}.mode", set(OSC_OUT_MODES)),
        protocols=_parse_protocols(data.get("protocols", []), f"{path}.protocols"),
        targets=_parse_targets(data.get("targets", [])),
        messages=_parse_messages(data.get("messages", [])),
        device=_bounded(
            data.get("device", 0), f"{path}.device", MSC_DEVICE_MIN, MSC_DEVICE_MAX
        ),
        group=_bounded(
            data.get("group", 1), f"{path}.group", MSC_GROUP_MIN, MSC_GROUP_MAX
        ),
    )


def _parse_targets(raw: Any) -> tuple[OscOutTarget, ...]:
    path = "osc.out.targets"
    if not isinstance(raw, list):
        raise ConfigError(path, "muss eine Liste sein")
    targets: list[OscOutTarget] = []
    for index, item in enumerate(raw):
        targets.append(_parse_target(item, f"{path}[{index}]"))
    return tuple(targets)


def _parse_target(raw: Any, path: str) -> OscOutTarget:
    data = table(raw, path)
    reject_unknown(data, {"host", "port"}, path)
    port = int_(data.get("port", 0), f"{path}.port")
    if not lim.PORT_MIN <= port <= lim.PORT_MAX:
        raise ConfigError(
            f"{path}.port", f"muss zwischen {lim.PORT_MIN} und {lim.PORT_MAX} liegen"
        )
    return OscOutTarget(host=string(data.get("host", ""), f"{path}.host"), port=port)


def _parse_messages(raw: Any) -> tuple[OscOutMessage, ...]:
    path = "osc.out.messages"
    if not isinstance(raw, list):
        raise ConfigError(path, "muss eine Liste sein")
    messages: list[OscOutMessage] = []
    seen: set[str] = set()
    for index, item in enumerate(raw):
        message = _parse_message(item, f"{path}[{index}]")
        key = f"{message.page}.{message.exec}"
        if key in seen:
            raise ConfigError(f"{path}[{index}].executor", "ist doppelt")
        seen.add(key)
        messages.append(message)
    return tuple(messages)


def _parse_message(raw: Any, path: str) -> OscOutMessage:
    data = table(raw, path)
    reject_unknown(data, {"executor", "address"}, path)
    address = string(data.get("address", ""), f"{path}.address")
    if not address.startswith("/"):
        raise ConfigError(f"{path}.address", "muss mit / beginnen")
    page, exec_ = _executor(data.get("executor", ""), f"{path}.executor")
    return OscOutMessage(page=page, exec=exec_, address=address)


def _executor(value: Any, path: str) -> tuple[str, str]:
    """``11.2`` is page 11, executor 2, as in ``Executor 11.2`` on the console."""

    text = string(value, path)
    page, dot, exec_ = text.strip().partition(".")
    if not dot or not page.isdigit() or not exec_.isdigit():
        raise ConfigError(path, "muss Seite.Executor sein, zum Beispiel 11.2")
    if int(page) < 1 or int(exec_) < 1:
        raise ConfigError(path, "muss Seite.Executor sein, zum Beispiel 11.2")
    return str(int(page)), str(int(exec_))


def _bounded(value: Any, path: str, low: int, high: int) -> int:
    number = int_(value, path)
    if not low <= number <= high:
        raise ConfigError(path, f"muss zwischen {low} und {high} liegen")
    return number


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
