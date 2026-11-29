from __future__ import annotations


class ConfigError(ValueError):
    """A schema or reference error with a TOML path."""

    def __init__(self, path: str, message: str) -> None:
        self.path = path
        self.detail = message
        super().__init__(f"{path}: {message}" if path else message)
