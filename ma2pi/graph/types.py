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
#: Last resort when a count parameter has no declared maximum.
_PORT_COUNT_CAP = 64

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


#: Wording of a port for people; ``name`` stays the id that wires and TOML use.
#: A rule may say more (``PortRule.label``/``help``); this is the fallback by name.
PORT_LABELS: dict[str, str] = {
    "in": "Eingang",
    "out": "Ausgang",
    "in{n}": "Eingang {n}",
    "out{n}": "Ausgang {n}",
    "held": "gehalten",
    "pressed": "gedrückt",
    "released": "losgelassen",
    "delta": "Drehschritte",
    "value": "Wert",
    "running": "läuft",
    "fader": "Fader",
    "color": "Farbe",
    "valid": "gültig",
    "enable": "Freigabe",
    "tick": "Takt",
    "phase": "Phase",
    "toggle": "Umschalten",
    "set": "Einschalten",
    "reset": "Zurücksetzen",
    "next": "Weiter",
    "prev": "Zurück",
    "index": "Nummer",
    "rising": "steigt",
    "falling": "fällt",
    "select": "Auswahl",
    "factor": "Faktor",
    "on": "Leuchtet",
    "brightness": "Helligkeit",
    "screen": "Screen",
    "resolution": "Auflösung",
}


@dataclass(frozen=True, slots=True)
class Port:
    name: str
    direction: str
    type: str
    required: bool = False
    label: str = ""
    help: str = ""

    def to_payload(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "name": self.name,
            "direction": self.direction,
            "type": self.type,
            "required": self.required,
            "label": self.label or self.name,
        }
        if self.help:
            data["help"] = self.help
        return data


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
    #: Wording for people (``{n}`` is replaced like in ``name``); default by name.
    label: str | None = None
    #: One sentence on what the port does, shown next to it.
    help: str = ""

    @property
    def text(self) -> str:
        return self.label or PORT_LABELS.get(self.name) or self.name

    def expand(
        self, params: Mapping[str, Any], *, limits: Mapping[str, int] | None = None
    ) -> tuple[Port, ...]:
        if self.when is not None and params.get(self.when[0]) != self.when[1]:
            return ()
        count = self._bounded_count(params, limits)
        signal = params.get(self.type[1:]) if self.type.startswith("$") else self.type
        if not isinstance(count, int) or signal not in SIGNALS:
            return ()
        return tuple(
            Port(
                self.name.replace("{n}", str(index)),
                self.direction,
                signal,
                self.required,
                self.text.replace("{n}", str(index)),
                self.help,
            )
            for index in range(self.start, self.start + count)
        )

    def _bounded_count(
        self, params: Mapping[str, Any], limits: Mapping[str, int] | None
    ) -> Any:
        raw = params.get(self.count[1:]) if isinstance(self.count, str) else self.count
        if isinstance(raw, bool) or not isinstance(raw, int):
            return raw
        high = _PORT_COUNT_CAP
        if isinstance(self.count, str) and limits is not None:
            declared = limits.get(self.count[1:])
            if declared is not None:
                high = declared
        if raw > high:
            return high
        if raw < 0:
            return 0
        return raw

    def to_payload(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "name": self.name,
            "direction": self.direction,
            "type": self.type,
            "required": self.required,
            "label": self.text,
        }
        if self.help:
            data["help"] = self.help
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
        limits = {
            spec.path: int(spec.max)
            for spec in self.params
            if spec.max is not None and spec.type == "integer"
        }
        found: list[Port] = []
        for rule in self.ports:
            found.extend(rule.expand(params, limits=limits))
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
            "ports": [p.to_payload() for p in self.ports_for(defaults)],
        }
