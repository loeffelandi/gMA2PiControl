# Proposal

## Why

Vier Befunde aus dem zweiten Review: (N1) eine ungedeckelte Port-Expansion im
Anordnen-Pfad kann den Daemon einfrieren oder per OOM killen — ein einziger
MCP-Aufruf mit riesigem `count` genügt; (N2) der Fader-Warte-Puffer wächst
unbegrenzt, wenn die Konsole einen Executor nie meldet; (N8) die
MCP-Argument-Validierung prüft nur Pflichtfelder, unbekannte Felder verschwinden
spurlos; (N10) `resetStandard` umgeht die Overlap-Konfliktfrage anderer Graphen.

## What Changes

- Die Port-Expansion wird begrenzt: `count` wird auf das Feld-Maximum geklemmt
  und übergroße Entwürfe werden validiert, bevor der Anordnen-Pfad expandiert.
- Der Fader-Warte-Puffer bekommt einen Deckel/Timeout und wird bei
  Verbindungsverlust geleert.
- MCP-Tools lehnen unbekannte Argument-Schlüssel ab (`additionalProperties:
  false` wird durchgesetzt).
- `resetStandard` hält überlappende Entwürfe anderer Graphen und synchronisiert
  die Fragen wie der Save-Pfad.

## Capabilities

### New Capabilities

_Keine._

### Modified Capabilities

- `graph-nodes`: ADDED „Begrenzte Port-Expansion".
- `executor-playback`: ADDED „Begrenzter Fader-Warte-Puffer".
- `mcp-server`: ADDED „Argument-Schema-Validierung".
- `graph-editor`: ADDED „Standard-Reset hält fremde Entwürfe".

## Impact

- `ma2pi/graph/types.py` (`expand`), `ma2pi/graph/arrange.py` (`_height`),
  `ma2pi/mcp/tools/wiring_write.py` (`_plan`/`_layout`-Reihenfolge).
- `ma2pi/playback.py` (`_waiting`, `moves`, `on_connection_lost`).
- `ma2pi/mcp/protocol.py` (`_invalid_arguments`).
- `web/src/lib/configStore.svelte.ts` (`resetStandard`).
- Tests: `test_graph_arrange.py`, `test_playback.py`, `test_mcp_protocol.py`,
  `configStore.test.ts`.