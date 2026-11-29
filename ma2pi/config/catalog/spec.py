"""``FieldSpec``: one editable configuration field as the UI needs to know it."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

#: Types the UI renders; an unknown type is shown read-only.
FIELD_TYPES = (
    "integer",
    "number",
    "boolean",
    "text",
    "enum",
    "color-index",
    "control-ref",
    "note",
    "note-list",
    "path",
    "number-list",
    "page-ref",
    "led-level",
    "device-ref",
)

#: ``device`` fields live in the Devices tab, ``mapping`` fields in the Mapping
#: tab and ``global`` fields in the shared section; ``graph`` fields are node
#: parameters of the signal graph and only appear in the node catalog.
SCOPES = ("device", "mapping", "global", "graph")


@dataclass(frozen=True, slots=True)
class FieldSpec:
    """Description of one config field.

    ``path`` is the TOML path; ``*`` stands for a dynamic key (profile name,
    screen slot, palette colour).  Bounds are published exactly as the parsers
    check them: ``min``/``max`` are inclusive unless ``min_exclusive`` is set,
    ``min_ref`` names a sibling whose value is the exclusive lower bound, and
    ``off_value`` is an extra accepted value outside the range (``0`` switches
    ``refresh_interval_ms`` off).  ``secret`` fields are never published.
    """

    path: str
    group: str
    scope: str
    type: str
    default: Any
    label: str
    help: str
    min: float | None = None
    max: float | None = None
    step: float | None = None
    min_exclusive: bool = False
    min_ref: str | None = None
    off_value: float | None = None
    enum: tuple[str, ...] | None = None
    unit: str | None = None
    #: ``(sibling key, value)``: shown only while the sibling has this value.
    visible_when: tuple[str, Any] | None = None
    advanced: bool = False
    restart_required: bool = False
    secret: bool = False
    #: ``True`` if ``null`` removes the key and the default applies again.
    nullable: bool = False
    #: Symbolic values a ``control-ref`` accepts besides a control name.
    symbols: tuple[str, ...] = ()
    #: What a ``control-ref`` points to (``control`` or ``modifier``).
    ref_kind: str | None = None
    #: Binding kind (``momentary``, ``fine``, ``nipple``): ``/api/status`` reports
    #: the control ``auto`` resolves to under ``bindings.<kind>``.
    binding: str | None = None
    #: Key range of a dynamic last segment (``mapping.screen_encoders.*``).
    key_min: int | None = None
    key_max: int | None = None
    key_enum: tuple[str, ...] | None = None
    #: LED function a note field belongs to (one note, one function).
    owner: str | None = None
    #: Device whose LEDs a colour, level or LED-note field addresses: a sibling
    #: parameter (``device``), ``@led`` (the ``[led]`` device) or ``@profile``
    #: (the profile in the path).
    led_device: str | None = None
    #: Edited through the shared assignment model, not through a second path.
    assignment: bool = False
    #: Superseded by the signal graph: still read (the standard graph is built
    #: from it), but no form offers it as an input any more.
    deprecated: bool = False

    def to_payload(self) -> dict[str, Any]:
        """JSON shape of the entry; ``None`` and empty values are omitted."""

        data: dict[str, Any] = {
            "path": self.path,
            "group": self.group,
            "scope": self.scope,
            "type": self.type,
            "default": self.default,
            "label": self.label,
            "help": self.help,
        }
        optional = {
            "min": self.min,
            "max": self.max,
            "step": self.step,
            "min_ref": self.min_ref,
            "off_value": self.off_value,
            "enum": list(self.enum) if self.enum is not None else None,
            "unit": self.unit,
            "visible_when": (
                {"key": self.visible_when[0], "equals": self.visible_when[1]}
                if self.visible_when is not None
                else None
            ),
            "symbols": list(self.symbols) or None,
            "ref_kind": self.ref_kind,
            "binding": self.binding,
            "key_min": self.key_min,
            "key_max": self.key_max,
            "key_enum": list(self.key_enum) if self.key_enum is not None else None,
            "owner": self.owner,
            "led_device": self.led_device,
        }
        data.update({key: value for key, value in optional.items() if value is not None})
        flags = {
            "min_exclusive": self.min_exclusive,
            "advanced": self.advanced,
            "restart_required": self.restart_required,
            "nullable": self.nullable,
            "assignment": self.assignment,
            "deprecated": self.deprecated,
        }
        data.update({key: True for key, value in flags.items() if value})
        return data
