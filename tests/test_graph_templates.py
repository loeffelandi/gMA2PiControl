"""The editor's templates (``web/src/lib/graph/templates.ts``) against the real validation.

``templates.fixture.json`` holds the default graph of every template; the web
tests keep it in step with the TypeScript, this test proves the daemon accepts
each one.  A template that needs a node type the registry does not have yet
(``requires``) is skipped with that reason and starts to count as soon as the
node exists.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ma2pi.graph.nodes import NODE_TYPES

from .graph_helpers import graph_config

FIXTURE = Path(__file__).parent.parent / "web" / "src" / "lib" / "graph" / "templates.fixture.json"
TEMPLATES = json.loads(FIXTURE.read_text(encoding="utf-8"))


def _software(make_config):
    """The templates may switch banks, which needs a device with software banks."""

    def make(mutator=None):
        def apply(data):
            data["mapping"].setdefault("device_banks", {}).setdefault("midicraft-enc", {}).update(
                software_banks=True, bank_size=10
            )
            if mutator is not None:
                mutator(data)

        return make_config(apply)

    return make


def test_fixture_is_not_empty():
    assert len(TEMPLATES) >= 4


@pytest.mark.parametrize("template_id", sorted(TEMPLATES))
def test_template_is_accepted_by_the_validation(make_config, template_id):
    template = TEMPLATES[template_id]
    missing = [node for node in template["requires"] if node not in NODE_TYPES]
    if missing:
        pytest.skip(f"Knotentyp fehlt noch: {', '.join(missing)}")
    config = graph_config(_software(make_config), {"t": template["graph"]})
    assert config.graphs["t"].nodes  # parsed and validated by parse_config


@pytest.mark.parametrize("template_id", sorted(TEMPLATES))
def test_template_is_valid_next_to_the_standard_scenarios(make_config, template_id):
    template = TEMPLATES[template_id]
    if [node for node in template["requires"] if node not in NODE_TYPES]:
        pytest.skip("Knotentyp fehlt noch")
    config = graph_config(_software(make_config), {"t": template["graph"]}, standard="on")
    assert "t" in config.graphs


@pytest.mark.parametrize("template_id", sorted(TEMPLATES))
def test_template_twice_with_the_same_values_is_refused_for_shared_resources(make_config, template_id):
    """Two copies claim the same LED note or status name, which the daemon must name."""
    template = TEMPLATES[template_id]
    if [node for node in template["requires"] if node not in NODE_TYPES]:
        pytest.skip("Knotentyp fehlt noch")
    types = {node["type"] for node in template["graph"]["nodes"].values()}
    if not types & {"led.set", "status.signal"}:
        pytest.skip("teilt keine Ressource")
    with pytest.raises(Exception) as caught:
        graph_config(_software(make_config), {"a": template["graph"], "b": template["graph"]})
    assert "graphs." in str(caught.value) or "belegt" in str(caught.value)
