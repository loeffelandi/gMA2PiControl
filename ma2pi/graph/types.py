"""Signal types, ports and the ``NodeType`` description (ADR-0031).

A node type is data plus one pure ``evaluate`` function.  The registry, the
catalog (``GET /api/graph/nodes``) and the runtime read the same objects, so
they cannot drift apart.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Mapping

from ..config.catalog.spec import FieldSpec

BOOL = "bool"
PULSE = "pulse"
DELTA = "delta"
NUMBER = "number"
SIGNALS = (BOOL, PULSE, DELTA, NUMBER)

SOURCE = "source"
LOGIC = "logic"
STATE = "state"
EFFECT = "effect"
DISPLAY = "display"
KINDS = (SOURCE, LOGIC, STATE, EFFECT, DISPLAY)

IN = "in"
OUT = "out"


def default_value(signal: str) -> Any:
    """The value of an unconnected input or an output at rest."""

    return False if signal in (BOOL, PULSE) else 0.0


@dataclass(frozen=True, slots=True)
class Port:
    name: str
    direction: str
    type: str
    required: bool = False


@dataclass(frozen=True, slots=True)
class PortRule:
    """Ports of a type as a function of its parameters.

    ``name`` may contain ``{n}``; ``count`` and ``type`` may name a parameter
    as ``"$param"``.  ``when = (param, value)`` keeps the rule only while the
    parameter has that value.  The rule is published as is, so a UI draws the
    same ports the runtime uses.
    """

    name: str
    direction: str
    type: str
    required: bool = False
    count: int | str = 1
    start: int = 0
    when: tuple[str, Any] | None = None

    def expand(self, params: Mapping[str, Any]) -> tuple[Port, ...]:
        if self.when is not None and params.get(self.when[0]) != self.when[1]:
            return ()
        count = params.get(self.count[1:]) if isinstance(self.count, str) else self.count
        signal = params.get(self.type[1:]) if self.type.startswith("$") else self.type
        if not isinstance(count, int) or signal not in SIGNALS:
            return ()
        return tuple(
            Port(self.name.replace("{n}", str(index)), self.direction, signal, self.required)
            for index in range(self.start, self.start + count)
        )

    def to_payload(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "name": self.name,
            "direction": self.direction,
            "type": self.type,
            "required": self.required,
        }
        if self.count != 1:
            data["count"] = self.count
            data["start"] = self.start
        if self.when is not None:
            data["when"] = {"key": self.when[0], "equals": self.when[1]}
        return data


@dataclass(frozen=True, slots=True)
class NodeType:
    id: str
    category: str
    kind: str
    label: str
    help: str
    params: tuple[FieldSpec, ...] = ()
    ports: tuple[PortRule, ...] = ()
    evaluate: Callable[[Any], None] | None = None
    #: ``check(params, ctx)`` adds cross-field and reference checks (raises ``ConfigError``).
    check: Callable[[Mapping[str, Any], Any], None] | None = None
    #: Nodes the runtime wakes on its own (clock, delay) need ``tick``.
    timed: bool = False
    extra: Mapping[str, Any] = field(default_factory=dict)

    def ports_for(self, params: Mapping[str, Any]) -> tuple[Port, ...]:
        found: list[Port] = []
        for rule in self.ports:
            found.extend(rule.expand(params))
        return tuple(found)

    def defaults(self) -> dict[str, Any]:
        return {spec.path: spec.default for spec in self.params if spec.default is not None}

    def to_payload(self) -> dict[str, Any]:
        defaults = self.defaults()
        return {
            "id": self.id,
            "category": self.category,
            "kind": self.kind,
            "label": self.label,
            "help": self.help,
            "params": [spec.to_payload() for spec in self.params],
            "port_rules": [rule.to_payload() for rule in self.ports],
            "ports": [
                {"name": p.name, "direction": p.direction, "type": p.type, "required": p.required}
                for p in self.ports_for(defaults)
            ],
        }
