"""What the mapping parsers need to know about the parsed profiles."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

from ..profiles.model import ProfileConfig


@dataclass(frozen=True, slots=True)
class MappingContext:
    """Valid control names, encoder IDs and value kinds for one scope.

    ``value_kinds`` always spans every profile; ``controls`` and
    ``encoder_ids`` are narrowed to a single profile by ``for_profile``.
    """

    controls: set[str]
    value_kinds: dict[str, str]
    encoder_ids: set[int]

    @classmethod
    def from_profiles(cls, profiles: Mapping[str, ProfileConfig]) -> "MappingContext":
        controls: set[str] = set()
        value_kinds: dict[str, str] = {}
        encoder_ids: set[int] = set()
        for profile in profiles.values():
            controls.update(profile.control_names)
            value_kinds.update(profile.control_kinds)
            encoder_ids.update(profile.relative_encoder_ids.values())
        return cls(controls, value_kinds, encoder_ids)

    def for_profile(self, profile: ProfileConfig) -> "MappingContext":
        return MappingContext(
            profile.control_names,
            self.value_kinds,
            set(profile.relative_encoder_ids.values()),
        )
