"""Validation of graphs against the node registry and the configuration.

Every error names ``graphs.<id>.nodes.<node>.<field>`` (or the wire).  The
order of the checks decides which error is reported first: per graph the
nodes in declaration order (type, parameters, node checks), then the wires,
then required inputs, then loops.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Mapping

from .. import hardkeys
from ..config.errors import ConfigError
from ..config.graphs import GraphConfig, NodeConfig
from .leds import led_protocol
from .nodes import NODE_TYPES
from .params import resolve_params
from .plan import LoopError, Plan, build_plan
from .types import IN, OUT, NodeType, Port

STANDARD_ID = "standard"

if TYPE_CHECKING:  # pragma: no cover
    from ..config import AppConfig

#: Ports of ``input.control`` that fit each control kind.
CONTROL_PORTS: dict[str, frozenset[str]] = {
    "button": frozenset({"held", "pressed", "released"}),
    "relative-encoder": frozenset({"delta"}),
    "fader": frozenset({"value"}),
    "poti": frozenset({"value"}),
    "encoder": frozenset({"value"}),
}


@dataclass(slots=True)
class CompiledNode:
    config: NodeConfig
    type: NodeType
    params: dict
    ports: dict[str, Port]


@dataclass(slots=True)
class CompiledGraph:
    config: GraphConfig
    nodes: dict[str, CompiledNode]
    #: ``(target node, input) -> (source node, output)``
    wires: dict[tuple[str, str], tuple[str, str]]
    plan: Plan


class NodeCheck:
    """Context handed to ``NodeType.check``."""

    def __init__(self, config: "AppConfig", path: str) -> None:
        self.config = config
        self.path = path

    def fail(self, field: str, message: str) -> None:
        raise ConfigError(f"{self.path}.{field}", message)

    def require(self, condition: bool, field: str, message: str) -> None:
        if not condition:
            self.fail(field, message)


def known_control_kinds(config: "AppConfig", control: str, device: str) -> set[str]:
    profiles = (
        [config.profile_for_device(device)] if device and device in config.devices
        else list(config.profiles.values())
    )
    return {p.control_kinds[control] for p in profiles if control in p.control_kinds}


def _check_reference(config: "AppConfig", node: CompiledNode, path: str) -> None:
    params = node.params
    kind = node.type.id
    if kind == "input.control":
        device = params["device"]
        if device and device not in config.devices:
            raise ConfigError(f"{path}.device", f"unbekanntes Gerät {device!r}")
        if not known_control_kinds(config, params["control"], device):
            raise ConfigError(f"{path}.control", f"unbekanntes Control {params['control']!r}")
    elif kind == "input.hardkey":
        try:
            hardkeys.resolve(params["hardkey"])
        except hardkeys.UnknownHardkey:
            raise ConfigError(f"{path}.hardkey", f"unbekannter Hardkey {params['hardkey']!r}") from None
    elif kind == "led.set":
        device = params["device"]
        if device not in config.devices:
            raise ConfigError(f"{path}.device", f"unbekanntes Gerät {device!r}")
        if led_protocol(config, device) is None:
            raise ConfigError(f"{path}.device", f"Gerät {device!r} hat kein LED-Protokoll")


def _compile_node(config: "AppConfig", graph_path: str, node: NodeConfig) -> CompiledNode:
    path = f"{graph_path}.nodes.{node.id}"
    node_type = NODE_TYPES.get(node.type)
    if node_type is None:
        raise ConfigError(f"{path}.type", f"unbekannter Knotentyp {node.type!r}")
    params = resolve_params(node_type.params, node.params, path)
    if node_type.check is not None:
        node_type.check(params, NodeCheck(config, path))
    compiled = CompiledNode(node, node_type, params, {p.name: p for p in node_type.ports_for(params)})
    _check_reference(config, compiled, path)
    return compiled


def _split(ref: str, path: str) -> tuple[str, str]:
    node, dot, port = ref.partition(".")
    if not dot or not node or not port:
        raise ConfigError(path, f"{ref!r} muss die Form knoten.port haben")
    return node, port


def _compile_wires(
    config: "AppConfig", graph_path: str, nodes: Mapping[str, CompiledNode], wires: Mapping[str, str]
) -> dict[tuple[str, str], tuple[str, str]]:
    result: dict[tuple[str, str], tuple[str, str]] = {}
    for target_ref, source_ref in wires.items():
        path = f"{graph_path}.wires.{target_ref}"
        target_id, target_port = _split(target_ref, path)
        source_id, source_port = _split(source_ref, path)
        target = _lookup(nodes, target_id, target_port, IN, path, "Eingang")
        source = _lookup(nodes, source_id, source_port, OUT, path, "Ausgang")
        if target_id == source_id:
            raise ConfigError(path, "ein Knoten darf nicht mit sich selbst verbunden werden")
        if target.type != source.type:
            raise ConfigError(
                path,
                f"Signaltypen passen nicht: {source_ref} ist {source.type}, {target_ref} erwartet {target.type}",
            )
        _check_control_port(config, nodes[source_id], source_port, path)
        result[(target_id, target_port)] = (source_id, source_port)
    return result


def _lookup(nodes, node_id: str, port: str, direction: str, path: str, label: str) -> Port:
    node = nodes.get(node_id)
    if node is None:
        raise ConfigError(path, f"unbekannter Knoten {node_id!r}")
    found = node.ports.get(port)
    if found is None or found.direction != direction:
        names = ", ".join(sorted(p.name for p in node.ports.values() if p.direction == direction)) or "keine"
        raise ConfigError(path, f"{node_id} hat keinen {label} {port!r} (vorhanden: {names})")
    return found


def _check_control_port(config: "AppConfig", node: CompiledNode, port: str, path: str) -> None:
    if node.type.id != "input.control":
        return
    kinds = known_control_kinds(config, node.params["control"], node.params["device"])
    if not any(port in CONTROL_PORTS.get(kind, ()) for kind in kinds):
        raise ConfigError(
            path, f"Port {port!r} passt nicht zur Art des Controls {node.params['control']!r} ({', '.join(sorted(kinds))})"
        )


def compile_graph(config: "AppConfig", graph: GraphConfig, graph_path: str) -> CompiledGraph:
    nodes = {nid: _compile_node(config, graph_path, node) for nid, node in graph.nodes.items()}
    wires = _compile_wires(config, graph_path, nodes, graph.wires)
    for node_id, node in nodes.items():
        for port in node.ports.values():
            if port.direction == IN and port.required and (node_id, port.name) not in wires:
                raise ConfigError(f"{graph_path}.nodes.{node_id}", f"Pflichteingang {port.name!r} ist nicht verdrahtet")
    try:
        plan = build_plan({nid: node.type.kind for nid, node in nodes.items()}, wires)
    except LoopError as exc:
        raise ConfigError(graph_path, str(exc)) from exc
    return CompiledGraph(graph, nodes, wires, plan)


def compile_stored(config: "AppConfig") -> dict[str, CompiledGraph]:
    """Compile every stored graph for structure (node types, wires, loops)."""

    return {
        gid: compile_graph(config, graph, f"graphs.{gid}")
        for gid, graph in config.graphs.items()
    }


def compile_running(
    config: "AppConfig",
) -> tuple[dict[str, CompiledGraph], dict[str, CompiledGraph]]:
    """The graphs that run: ``(executed, shadow)`` according to ``graph.active``.

    * ``active = standard``, no stored ``standard``: built-in graph as shadow,
      ``standard_banks`` executed.
    * ``active = standard`` with ``[graphs.standard]``: that graph executed,
      no banks, no shadow.
    * ``active`` is another id: only that graph.
    """

    from .standard import BANKS_ID, compile_bank_select, compile_standard

    executed: dict[str, CompiledGraph] = {}
    shadow: dict[str, CompiledGraph] = {}
    active = config.graph.active
    if active == STANDARD_ID:
        if STANDARD_ID in config.graphs:
            executed[STANDARD_ID] = compile_graph(
                config, config.graphs[STANDARD_ID], f"graphs.{STANDARD_ID}"
            )
        else:
            shadow[STANDARD_ID] = compile_graph(
                config, compile_standard(config), "graph.standard"
            )
            banks = compile_bank_select(config)
            if banks is not None:
                executed[BANKS_ID] = compile_graph(config, banks, "graph.standard")
    else:
        executed[active] = compile_graph(config, config.graphs[active], f"graphs.{active}")
    return executed, shadow


def compile_active(config: "AppConfig") -> dict[str, CompiledGraph]:
    """The graphs the runtime loads: executed graphs plus the watchable shadow."""

    executed, shadow = compile_running(config)
    return {**executed, **shadow}


def _node_path(gid: str, nid: str) -> str:
    return "graph.standard" if gid == STANDARD_ID else f"graphs.{gid}.nodes.{nid}"


def _check_status_names(config: "AppConfig", compiled: Mapping[str, CompiledGraph]) -> None:
    seen: dict[str, str] = {}
    for gid, graph in compiled.items():
        for nid, node in graph.nodes.items():
            if node.type.id != "status.signal":
                continue
            where = _node_path(gid, nid) if gid != STANDARD_ID else f"graph.standard.nodes.{nid}"
            name = node.params["name"]
            if name in seen:
                raise ConfigError(
                    f"{where}.name", f"Status-Signal {name!r} ist schon von {seen[name]} belegt"
                )
            seen[name] = where


def led_claims(config: "AppConfig", compiled: Mapping[str, CompiledGraph]) -> list[tuple[str, int, str]]:
    """``(device, note, owner)`` of every LED node of the given graphs, in graph order."""

    claims: list[tuple[str, int, str]] = []
    for gid, graph in compiled.items():
        for nid, node in graph.nodes.items():
            if node.type.id == "led.set":
                where = f"graph.standard.nodes.{nid}" if gid == STANDARD_ID else f"graphs.{gid}.nodes.{nid}"
                claims.append((node.params["device"], node.params["note"], where))
    return claims


def _check_led_notes(config: "AppConfig", compiled: Mapping[str, CompiledGraph]) -> None:
    from ..feedback.targets import build_feedback_targets

    owners: dict[tuple[str, int], str] = {}
    targets, _ = build_feedback_targets(config)
    for target in targets:
        owners.setdefault((target.device, target.note), f"mapping.playbacks.{target.control}")
    if config.uses_builtin_standard and config.led.enabled:
        led = config.led
        device = led.device
        if device is None:
            midi = [name for name, item in config.devices.items() if item.backend == "midi"]
            device = midi[0] if len(midi) == 1 else None
        if device is not None:
            for field in ("note", "fine_note", "nipple_note"):
                owners.setdefault((device, getattr(led, field)), f"led.{field}")
    for device, note, where in led_claims(config, compiled):
        if where.startswith("graph.standard."):
            continue  # the standard graph is the ``[led]`` functions, claimed above
        key = (device, note)
        if key in owners:
            raise ConfigError(
                f"{where}.note", f"Note {note} an {device} ist schon von {owners[key]} belegt"
            )
        owners[key] = where


def validate_config_shadow(
    config: "AppConfig",
) -> tuple[dict[str, CompiledGraph], dict[str, CompiledGraph]]:
    """``validate_config`` plus the graph that is only watched: ``(executed, shadow)``.

    While the built-in standard graph is active the implementation does the
    work; the runtime still evaluates it, without any effect, so the editor
    can show what a key press does.
    """

    compile_stored(config)
    executed, shadow = compile_running(config)
    running = {**executed, **shadow}
    _check_status_names(config, running)
    _check_led_notes(config, running)
    return executed, shadow


def validate_config(config: "AppConfig") -> dict[str, CompiledGraph]:
    """The cross check used by ``parse_config``; returns the graphs the runtime executes.

    The standard graph is checked with the others (names, LED notes) but not
    returned while the built-in implementation does its work.  The bank
    switching has no built-in implementation: its part of the standard graph
    (``standard_banks``) is executed as a graph of its own.
    """

    return validate_config_shadow(config)[0]
