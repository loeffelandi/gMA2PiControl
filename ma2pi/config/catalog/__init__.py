"""Field catalog: what the UI may edit and under which limits (ADR-0029).

Each entry is a ``FieldSpec``; bounds come from ``config.limits`` and the
parsers share them.  ``catalog_payload`` is the body of ``GET /api/config/schema``.
Secrets are filtered out when the payload is built, so a ``secret`` entry can
never reach the UI.
"""

from __future__ import annotations

from typing import Any

from ...palette import COLOR_INDICES
from .feedback import FEEDBACK_FIELDS
from .general import MCP_FIELDS, SCENARIO_FIELDS, WEB_FIELDS
from .led import LED_FIELDS
from .mapping import MAPPING_FIELDS
from .profiles import PROFILE_FIELDS
from .spec import FIELD_TYPES, SCOPES, FieldSpec

SCHEMA_VERSION = 1

CATALOG: tuple[FieldSpec, ...] = (
    *LED_FIELDS,
    *FEEDBACK_FIELDS,
    *PROFILE_FIELDS,
    *MAPPING_FIELDS,
    *WEB_FIELDS,
    *MCP_FIELDS,
    *SCENARIO_FIELDS,
)


def catalog_payload() -> dict[str, Any]:
    """The catalog as JSON-serialisable data, without secret fields."""

    return {
        "version": SCHEMA_VERSION,
        "color_names": dict(COLOR_INDICES),
        "fields": [spec.to_payload() for spec in CATALOG if not spec.secret],
    }


__all__ = ["CATALOG", "FIELD_TYPES", "SCHEMA_VERSION", "SCOPES", "FieldSpec", "catalog_payload"]
