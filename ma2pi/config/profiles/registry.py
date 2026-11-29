"""State shared while the profiles are parsed, one profile after the other."""

from __future__ import annotations

from dataclasses import dataclass, field

from ..errors import ConfigError


@dataclass(slots=True)
class ProfileRegistry:
    """Encoder IDs and control owners that must be unique across profiles."""

    encoder_ids: set[int] = field(default_factory=set)
    control_owner: dict[str, str] = field(default_factory=dict)
    _next_auto_id: int = 1

    def claim_encoder_id(self, encoder_id: int, path: str) -> None:
        if encoder_id in self.encoder_ids:
            raise ConfigError(
                path,
                f"Encoder-ID {encoder_id} ist bereits in einem anderen Profil definiert",
            )
        self.encoder_ids.add(encoder_id)

    def claim_controls(self, profile: str, path: str, control_ids: set[str]) -> None:
        for control_id in sorted(control_ids):
            previous = self.control_owner.get(control_id)
            if previous is not None:
                raise ConfigError(
                    path,
                    f"Control {control_id!r} ist bereits in Profil {previous!r} definiert",
                )
            self.control_owner[control_id] = profile

    def next_auto_encoder_id(self) -> int:
        """Smallest unused encoder ID, registered as taken."""

        while self._next_auto_id in self.encoder_ids:
            self._next_auto_id += 1
        chosen = self._next_auto_id
        self._next_auto_id += 1
        self.encoder_ids.add(chosen)
        return chosen
