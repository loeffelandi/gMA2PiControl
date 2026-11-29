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
    bank_numbers,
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
from .view import (
    ACTIONS,
    SOURCE_LABELS,
    assignment_from_arguments,
    assignment_view,
    conflict_view,
    tool_field,
)

__all__ = [
    "ACTIONS",
    "SOURCE_LABELS",
    "Assignment",
    "AssignmentError",
    "ControlRef",
    "Patch",
    "Scope",
    "assignment_from_arguments",
    "assignment_view",
    "bank_numbers",
    "bank_offset",
    "build_assign_patch",
    "build_delete_patch",
    "conflict_view",
    "encoder_id_for_control",
    "has_entry_in",
    "key_action",
    "layer_of",
    "raw_global_executor",
    "ref_from",
    "resolve_assignment",
    "scope_from",
    "tool_field",
    "validate_assignment",
]
