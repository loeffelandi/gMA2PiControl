"""``GraphSinks``: everything a graph can do to the outside world.

The runtime calls these methods; ``ma2pi.graph_bridge`` implements them on top
of the mapping engine, the playback router, the client and the LED output.
Methods that let go of something accept ``send=False``: then only local state
is dropped and no frame goes out (the console session is gone).
"""

from __future__ import annotations

from typing import Any, Protocol


class GraphSinks(Protocol):
    def key_press(self, owner: str, keyname: str) -> None: ...

    def key_release(self, owner: str, keyname: str, *, send: bool = True) -> None: ...

    def command(self, text: str) -> None: ...

    def screen_shortcut(self, screen: int) -> None: ...

    def encoder_turn(
        self,
        owner: str,
        slot: int | None,
        attribute: str | None,
        delta: float,
        screen: bool,
        resolution: float,
    ) -> None: ...

    def encoder_press(
        self, owner: str, slot: int, screen: bool, pressed: bool, *, send: bool = True
    ) -> None: ...

    def encoder_resolution(self, slot: int, screen: bool) -> None: ...

    def playback_button(
        self,
        owner: str,
        page: int | str,
        executor: int,
        button: int,
        transport: str,
        pressed: bool,
        *,
        send: bool = True,
    ) -> None: ...

    def playback_fader(self, owner: str, page: int | str, executor: int, value: float) -> None: ...

    def default_event(self, event: Any, *, send: bool = True) -> None: ...

    def bank_select(self, owner: str, device: str, bank: int) -> None: ...

    def bank_indicator(self, owner: str, device: str, held: bool, *, send: bool = True) -> None: ...

    def led(self, owner: str, device: str, note: int, color: int, level: int) -> None: ...

    def release_owners(self, prefix: str, *, send: bool = True) -> None: ...


class NullSinks:
    """Does nothing; for tests and a daemon without outputs."""

    def __getattr__(self, name: str):
        return lambda *args, **kwargs: None
