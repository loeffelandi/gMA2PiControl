"""What a node asks the outside world to do after an evaluation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class Effect:
    """A call of the sink method ``name``.

    ``release`` effects let go of something; they are exempt from the effect
    brake and still go out (locally) when the console session is lost.
    """

    name: str
    args: tuple[Any, ...] = ()
    release: bool = False
