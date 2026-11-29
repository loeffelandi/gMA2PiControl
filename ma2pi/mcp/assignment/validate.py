"""Value checks of the assignment model (port of ``validateAssignment``)."""

from __future__ import annotations

from .access import Assignment, AssignmentError, is_integer, number, text
from .resolve import key_action


def validate_assignment(assignment: Assignment) -> AssignmentError | None:
    """The first invalid field of ``assignment``, or ``None`` when it is valid."""

    kind = assignment.get("kind")
    if kind == "key":
        return _validate_key(assignment)
    if kind == "playback":
        return _validate_playback(assignment)
    if kind == "encoder":
        return _validate_encoder(assignment)
    if kind == "modifier":
        if not assignment.get("local") and not text(assignment.get("hardkey")):
            return AssignmentError("hardkey", "Bitte für den Modifier einen Hardkey angeben.")
    return None


def _validate_key(assignment: Assignment) -> AssignmentError | None:
    action = key_action(assignment)
    if action == "hardkey" and not text(assignment.get("hardkey")):
        return AssignmentError("hardkey", "Bitte einen Hardkey angeben.")
    if action == "command" and not text(assignment.get("command")):
        return AssignmentError("command", "Bitte ein Command angeben.")
    if action == "screen":
        screen = number(assignment.get("screen"))
        if screen is None or not is_integer(screen) or screen < 1:
            return AssignmentError("screen", "Screen muss eine Zahl ab 1 sein.")
    if action == "encoder_press":
        slot = number(assignment.get("encoderPress"))
        if slot is None or not is_integer(slot) or slot < 1 or slot > 4:
            return AssignmentError("encoder_press", "Encoder-Slot muss zwischen 1 und 4 liegen.")
    return None


def _validate_playback(assignment: Assignment) -> AssignmentError | None:
    page = assignment.get("page")
    if page != "current" and (not is_integer(page) or page < 1):
        return AssignmentError("page", 'Page muss eine Zahl ab 1 oder "current" sein.')
    executor = assignment.get("executor")
    if not is_integer(executor) or executor < 1:
        return AssignmentError("executor", "Executor muss eine Zahl ab 1 sein.")
    if assignment.get("target") == "button":
        button = assignment.get("button")
        if number(1 if button is None else button) not in (1, 2, 3):
            return AssignmentError("button", "Button muss 1, 2 oder 3 sein.")
    return None


def _validate_encoder(assignment: Assignment) -> AssignmentError | None:
    if text(assignment.get("attribute")):
        return None
    slot = number(assignment.get("slot"))
    if slot is None or not is_integer(slot) or slot < 1:
        return AssignmentError("slot", "Bitte Attributname oder Slot angeben.")
    if assignment.get("screenEncoder") is not None:
        screen = number(assignment["screenEncoder"])
        if screen != 0 and (screen is None or not is_integer(screen) or screen < 5 or screen > 10):
            return AssignmentError("screen", "Screen-Encoder muss zwischen 5 und 10 liegen.")
    return None
