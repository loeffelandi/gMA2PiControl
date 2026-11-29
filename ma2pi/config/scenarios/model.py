"""Scenario identity as carried on ``AppConfig``."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ScenarioInfo:
    """One scenario as listed for the API: file name without ``.toml``, and title."""

    id: str
    title: str


@dataclass(frozen=True, slots=True)
class ScenarioSettings:
    """``[scenario]`` of the main file: which scenario is active."""

    active: str = "standard"


IMPLICIT_SCENARIO = ScenarioInfo("standard", "Standard")
