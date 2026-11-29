"""Assignment model for the MCP mapping tools (Python port of ``web/src/lib/assignment.ts``).

Resolution, validation and merge patches for control assignments, global and
per bank.  ``tests/fixtures/assignment_patches.json`` holds cases both sides run.
"""

from .access import (
    Assignment,
    AssignmentError,
    ControlRef,
    Patch,
    Scope,
    bank_offset,
    encoder_id_for_control,
    layer_of,
    raw_global_executor,
    ref_from,
    scope_from,
)
from .patches import build_assign_patch, build_delete_patch
from .resolve import has_entry_in, key_action, resolve_assignment
from .validate import validate_assignment

__all__ = [
    "Assignment",
    "AssignmentError",
    "ControlRef",
    "Patch",
    "Scope",
    "bank_offset",
    "build_assign_patch",
    "build_delete_patch",
    "encoder_id_for_control",
    "has_entry_in",
    "key_action",
    "layer_of",
    "raw_global_executor",
    "ref_from",
    "resolve_assignment",
    "scope_from",
    "validate_assignment",
]
