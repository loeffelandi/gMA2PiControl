from __future__ import annotations


class ConfigError(ValueError):
    """A schema or reference error with a TOML path.

    ``file`` is set when the error lies in a profile file; ``path`` is then the
    path inside that file.
    """

    def __init__(self, path: str, message: str, *, file: str | None = None) -> None:
        self.path = path
        self.detail = message
        self.file = file
        location = f"{file}:{path}" if file and path else (file or path)
        super().__init__(f"{location}: {message}" if location else message)
