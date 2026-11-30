"""OSC receiver: parse, match, MSC packets and UDP service."""

from __future__ import annotations

from .templates import TEMPLATE_IDS, apply_template, list_templates

__all__ = ["TEMPLATE_IDS", "apply_template", "list_templates"]
