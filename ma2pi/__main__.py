"""``python -m ma2pi``: thin entry point; the CLI lives in ``ma2pi.cli``."""

from __future__ import annotations

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
