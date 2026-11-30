"""``GraphRuntime``: loads compiled graphs and feeds them input.

One runtime lives in the daemon.  It reads every input event on the way to
playback router and mapping (``on_event``), keeps its own register of held
controls, wakes timed nodes (``tick``) and turns the effects of an
evaluation into calls on ``GraphSinks``.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Callable, Mapping

from ..config.bindings import controls_sending
from ..events import InputEvent
from .effects import Effect
from .evaluate import Evaluator, GraphRt, NodeRt, carry_state
from .sinks import GraphSinks, NullSinks

if TYPE_CHECKING:  # pragma: no cover
    from ..config import AppConfig
    from .validate import CompiledGraph

LOGGER = logging.getLogger("ma2pi.graph")

#: Effects that are display, not action: they also run after a swap and in silence.
_RUNTIME_EFFECTS = {"status_signal"}


@dataclass(slots=True)
class Held:
    """A control held on a device: the bank at press time and whether the graph took it."""

    bank: int
    consumed: bool


class GraphRuntime:
    def __init__(
        self,
        sinks: GraphSinks | None = None,
        *,
        clock: Callable[[], float] = time.monotonic,
        on_change: Callable[[NodeRt, str, Any], None] | None = None,
    ) -> None:
        self.sinks: GraphSinks = sinks if sinks is not None else NullSinks()
        self._clock = clock
        self._listeners: list[Callable[[NodeRt, str, Any], None]] = [on_change] if on_change else []
        self._eval = Evaluator(self._changed)
        self.graphs: dict[str, GraphRt] = {}
        self.register: dict[tuple[str, str], Held] = {}
        self.signals: dict[str, Any] = {}
        self.frozen = False
        self._silent = False
        self._suspended = False
        #: ``BankState`` (set by the daemon): source of ``input.bank``.
        self.banks: Any = None
        #: bank changes that arrived while effects were being applied
        self._applying = 0
        self._pending_banks: list[Any] = []
        #: control name -> control nodes reading it (``input.control``/``input.hardkey``)
        self._by_control: dict[str, list[tuple[GraphRt, NodeRt]]] = {}
        self._controls_of: dict[int, frozenset[str]] = {}

    def add_change_listener(self, listener: Callable[[NodeRt, str, Any], None]) -> None:
        """``listener(node, port, value)`` sees every changed output, pulses and steps included."""

        self._listeners.append(listener)

    def remove_change_listener(self, listener: Callable[[NodeRt, str, Any], None]) -> None:
        """Drop ``listener`` if it was added; a missing listener is ignored."""

        try:
            self._listeners.remove(listener)
        except ValueError:
            return

    def _changed(self, node: NodeRt, port: str, value: Any) -> None:
        for listener in self._listeners:
            try:
                listener(node, port, value)
            except Exception:  # an observer must never disturb the evaluation
                LOGGER.exception("Graph %s Knoten %s: Beobachter gestört", node.graph_id, node.id)

    # -- loading ------------------------------------------------------------

    def load(
        self,
        config: "AppConfig",
        compiled: Mapping[str, "CompiledGraph"],
        now: float | None = None,
        shadow: Mapping[str, "CompiledGraph"] | None = None,
        *,
        carry: bool = True,
    ) -> None:
        """Replace the loaded graphs; optionally carry state nodes over, settle displays.

        ``shadow`` graphs are only evaluated: they see the input but take no
        control, act on nothing and set no status signal.  ``carry=False``
        drops held controls and does not copy state across the swap (a
        scenario change must not inherit the previous scenario's graph state,
        even when graph ids match).
        """

        moment = self._clock() if now is None else now
        self.release_all()
        old = self.graphs if carry else {}
        if not carry:
            self.register.clear()
            self._pending_banks.clear()
        self.graphs = {}
        self.signals = {}
        for gid, item in compiled.items():
            graph = self._build(gid, item, old.get(gid))
            self.graphs[gid] = graph
        for gid, item in (shadow or {}).items():
            if gid in self.graphs:
                continue
            graph = self._build(gid, item, old.get(gid))
            graph.shadow = True
            self.graphs[gid] = graph
        self._index(config)
        self._settle(moment)

    def load_config(
        self, config: "AppConfig", now: float | None = None, *, carry: bool = True
    ) -> None:
        """Validate and load the graphs of ``config`` (the apply path)."""

        from .validate import validate_config_shadow

        executed, shadow = validate_config_shadow(config)
        self.load(config, executed, now, shadow, carry=carry)

    def _build(self, gid: str, item: "CompiledGraph", old: GraphRt | None) -> GraphRt:
        graph = GraphRt(gid, item.config.title, item.config.enabled)
        by_id = graph.by_id
        position = {nid: index for index, nid in enumerate(item.plan.order)}
        for nid in item.plan.order:
            node = item.nodes[nid]
            rt = NodeRt(gid, nid, node.type, node.params, node.ports.values(), position[nid])
            carry_state(old.by_id.get(nid) if old is not None else None, rt)
            by_id[nid] = rt
            graph.order.append(rt)
            if node.type.timed:
                graph.timed.append(rt)
        for (target, port), (source, out_port) in item.wires.items():
            delayed = (target, port) in item.plan.delayed
            src, dst = by_id[source], by_id[target]
            dst.sources[port] = (src, out_port, delayed)
            src.fan.setdefault(out_port, []).append((dst, port, delayed))
            if delayed and src not in graph.delayed_sources:
                graph.delayed_sources.append(src)
        return graph

    def _index(self, config: "AppConfig") -> None:
        self._by_control = {}
        self._controls_of = {}
        for graph in self.graphs.values():
            if not graph.enabled:
                continue
            for node in graph.order:
                if node.type.id == "input.control":
                    names = frozenset({node.params["control"]})
                elif node.type.id == "input.hardkey":
                    names = frozenset(controls_sending(config, node.params["hardkey"]))
                else:
                    continue
                self._controls_of[id(node)] = names
                for name in names:
                    self._by_control.setdefault(name, []).append((graph, node))

    def _settle(self, now: float) -> None:
        for graph in self.graphs.values():
            if not graph.enabled or graph.fault:
                continue
            for node in graph.order:
                if node.type.id == "input.bank":
                    self._eval.put(graph, node, "bank", self._bank_value(node))
            for node in graph.order:
                if node.type.id in ("input.control", "input.hardkey"):
                    self._seed_held(graph, node)
            self._apply(graph, self._eval.run(graph, now, settle=True))

    # -- matching -----------------------------------------------------------

    @staticmethod
    def _matches(node: NodeRt, device: str, bank: int) -> bool:
        params = node.params
        if params.get("device") and params["device"] != device:
            return False
        return not params.get("bank") or params["bank"] == bank

    def _is_held(self, node: NodeRt) -> bool:
        names = self._controls_of[id(node)]
        return any(
            control in names and self._matches(node, device, info.bank)
            for (device, control), info in self.register.items()
        )

    def _seed_held(self, graph: GraphRt, node: NodeRt) -> None:
        self._eval.put(graph, node, "held", self._is_held(node))

    def _claims(self, event: InputEvent, bank: int) -> bool:
        return any(
            graph.fault is None
            and not graph.shadow
            and node.params.get("consume")
            and self._matches(node, event.device, bank)
            for graph, node in self._by_control.get(event.control, ())
        )

    # -- input --------------------------------------------------------------

    def on_event(self, event: InputEvent, now: float | None = None) -> bool:
        """Read ``event``; ``True`` if the graph took the control (``consume``)."""

        self._suspended = False
        moment = self._clock() if now is None else now
        if event.kind == "key":
            return self._on_key(event, moment)
        consumed = self._claims(event, event.bank)
        if self.frozen:
            return consumed
        port = "delta" if event.kind == "encoder" else "value"
        touched: dict[str, GraphRt] = {}
        for graph, node in self._by_control.get(event.control, ()):
            if graph.fault is None and self._matches(node, event.device, event.bank):
                if node.type.id == "input.control":
                    self._eval.put(graph, node, port, event.value)
                    touched[graph.id] = graph
        self._run_touched(touched, moment, event)
        return consumed

    def _on_key(self, event: InputEvent, now: float) -> bool:
        key = (event.device, event.control)
        pressed = event.value >= 0.5
        if pressed:
            if key in self.register:
                return self.register[key].consumed
            info = Held(event.bank, self._claims(event, event.bank))
            self.register[key] = info
        else:
            released = self.register.pop(key, None)
            if released is None:
                return False
            info = released
        if self.frozen:
            return info.consumed
        touched: dict[str, GraphRt] = {}
        for graph, node in self._by_control.get(event.control, ()):
            if graph.fault is not None or not self._matches(node, event.device, info.bank):
                continue
            self._seed_held(graph, node)
            self._eval.put(graph, node, "pressed" if pressed else "released", True)
            touched[graph.id] = graph
        self._run_touched(touched, now, event)
        return info.consumed

    def _run_touched(self, touched: Mapping[str, GraphRt], now: float, event: Any) -> None:
        for graph in touched.values():
            self._apply(graph, self._eval.run(graph, now, event=event))

    # -- software banks -----------------------------------------------------

    def _bank_value(self, node: NodeRt) -> int:
        active = self.banks.active(node.params["device"]) if self.banks is not None else None
        return active or 0

    def bank_changed(self, change: Any) -> None:
        """``BankState`` listener: ``input.bank`` follows, after the running effects are done."""

        if not change.active_changed:
            return
        self._pending_banks.append(change)
        if not self._applying:
            self._flush_banks(self._clock())

    def _flush_banks(self, now: float) -> None:
        while self._pending_banks:
            change = self._pending_banks.pop(0)
            touched: dict[str, GraphRt] = {}
            for graph in self.graphs.values():
                if graph.fault is not None or not graph.enabled:
                    continue
                for node in graph.order:
                    if node.type.id == "input.bank" and node.params["device"] == change.device:
                        self._eval.put(graph, node, "bank", change.active)
                        self._eval.put(graph, node, "changed", True)
                        touched[graph.id] = graph
            self._run_touched(touched, now, None)

    # -- time ---------------------------------------------------------------

    def tick(self, now: float | None = None) -> None:
        """Wake the timed nodes that are due (called from the 5 ms encoder loop)."""

        if self.frozen:
            return
        moment = self._clock() if now is None else now
        for graph in self.graphs.values():
            if graph.fault is not None or not graph.enabled:
                continue
            due = [node for node in graph.timed if node.wake_at is not None and node.wake_at <= moment]
            if not due:
                continue
            for node in due:
                graph.dirty.add(node.idx)
            self._apply(graph, self._eval.run(graph, moment))

    def next_wake(self) -> float | None:
        wakes = [
            node.wake_at
            for graph in self.graphs.values()
            if graph.fault is None and graph.enabled
            for node in graph.timed
            if node.wake_at is not None
        ]
        return min(wakes) if wakes else None

    # -- losses -------------------------------------------------------------

    def _drop_held(self, devices: set[str] | None, now: float, *, silent: bool) -> None:
        """``held`` goes false without a ``released`` pulse; state nodes stay."""

        for key in [k for k in self.register if devices is None or k[0] in devices]:
            del self.register[key]
        touched: dict[str, GraphRt] = {}
        for graph in self.graphs.values():
            if graph.fault is not None or not graph.enabled:
                continue
            for node in graph.order:
                if id(node) in self._controls_of and node.out["held"] != self._is_held(node):
                    self._seed_held(graph, node)
                    touched[graph.id] = graph
        previous, self._silent = self._silent, silent
        try:
            self._run_touched(touched, now, None)
        finally:
            self._silent = previous

    def device_lost(self, device: str, now: float | None = None) -> None:
        self._drop_held({device}, self._clock() if now is None else now, silent=False)

    def connection_lost(self, now: float | None = None) -> None:
        """Local only: nothing is sent into the new session."""

        self._drop_held(None, self._clock() if now is None else now, silent=True)

    def suspend(self, now: float | None = None) -> None:
        """A learn run took over the input: forget what is held, release outputs."""

        if self._suspended:
            return
        self._suspended = True
        self._drop_held(None, self._clock() if now is None else now, silent=False)

    def release_all(self, *, send: bool = True) -> None:
        """Let go of every output of every graph (swap, shutdown)."""

        for graph in self.graphs.values():
            self._release_graph(graph, send=send)

    def _release_graph(self, graph: GraphRt, *, send: bool) -> None:
        if graph.shadow:
            for node in graph.order:
                if node.type.kind not in ("state", "logic", "source"):
                    node.state.clear()
            return
        try:
            self.sinks.release_owners(f"graph:{graph.id}.", send=send)
        except Exception:  # releasing must never raise into the caller
            LOGGER.exception("Graph %s: Freigabe fehlgeschlagen", graph.id)
        for node in graph.order:
            if node.type.kind not in ("state", "logic", "source"):
                node.state.clear()

    def fault(self, graph: GraphRt) -> None:
        self._release_graph(graph, send=True)

    # -- effects ------------------------------------------------------------

    def _apply(self, graph: GraphRt, effects: list[Effect]) -> None:
        self._applying += 1
        try:
            self._apply_effects(graph, effects)
        finally:
            self._applying -= 1
        if not self._applying and self._pending_banks:
            self._flush_banks(self._clock())

    def _apply_effects(self, graph: GraphRt, effects: list[Effect]) -> None:
        if graph.shadow:
            return
        if graph.fault is not None:
            self._release_graph(graph, send=True)
            return
        for effect in effects:
            if effect.name == "status_signal":
                name, value = effect.args
                self.signals[name] = value
                continue
            if self._silent and not effect.release and effect.name != "led":
                continue
            kwargs = {"send": False} if self._silent and effect.release else {}
            try:
                getattr(self.sinks, effect.name)(*effect.args, **kwargs)
            except Exception:
                LOGGER.exception("Graph %s: Ausgabe %s fehlgeschlagen", graph.id, effect.name)

    # -- executor state -----------------------------------------------------

    def executor_targets(self) -> set[tuple[int | str, int]]:
        """``(page, executor)`` every active ``input.executor`` node asks for."""

        return {
            (node.params["page"], node.params["executor"])
            for graph in self.graphs.values()
            if graph.enabled and graph.fault is None and not graph.shadow
            for node in graph.order
            if node.type.id == "input.executor"
        }

    def executor_update(
        self,
        page: int | str,
        executor: int,
        *,
        running: bool,
        fader: float,
        color: float,
        valid: bool,
        now: float | None = None,
    ) -> None:
        moment = self._clock() if now is None else now
        touched: dict[str, GraphRt] = {}
        for graph in self.graphs.values():
            if graph.fault is not None or not graph.enabled:
                continue
            for node in graph.order:
                if (
                    node.type.id == "input.executor"
                    and node.params["page"] == page
                    and node.params["executor"] == executor
                ):
                    put = self._eval.put
                    put(graph, node, "running", running)
                    put(graph, node, "fader", fader)
                    put(graph, node, "color", color)
                    put(graph, node, "valid", valid)
                    touched[graph.id] = graph
        self._run_touched(touched, moment, None)

    # -- status -------------------------------------------------------------

    def status(self) -> dict[str, Any]:
        return {
            "signals": dict(self.signals),
            "graphs": {
                gid: {"active": graph.enabled and graph.fault is None, "fault": graph.fault}
                for gid, graph in self.graphs.items()
                if not graph.shadow
            },
        }

    def snapshot(self) -> dict[str, Any]:
        """Output values and state of every node, for the live view."""

        return {
            gid: {
                node.id: {"out": dict(node.out), "state": _plain(node.state)}
                for node in graph.order
            }
            for gid, graph in self.graphs.items()
        }


def _plain(state: Mapping[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in state.items() if isinstance(value, (bool, int, float, str, type(None)))}
