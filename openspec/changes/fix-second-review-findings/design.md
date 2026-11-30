# Design

## Context

Siehe proposal.md – Why. N1: `PortRule.expand` (`types.py:122`) klemmt `count`
nicht; `arrange._height` (`arrange.py:54`) ruft `ports_for` mit unvalidierten
Draft-Parametern; `wiring_write._plan`/`_layout` läuft vor `store.validate`. Das
count-Maximum steht in `config/limits.py` (`LOGIC_INPUTS_MAX=8`,
`SWITCH_OUTPUTS_MAX=8`); `params.py` validiert ablehnend, aber erst nach dem
Layout. N2: `playback._waiting`/`moves` ohne Deckel; `on_connection_lost` leert
`_waiting` nicht. N8: `protocol._invalid_arguments` prüft nur `required`; die
Schemas deklarieren `additionalProperties: false`. N10:
`configStore.resetStandard` ruft `wiring.prune()` ohne `hold`/
`syncCanvasQuestion` (anders als `save`).

## Goals / Non-Goals

**Goals:**

- Keine Daemon-Blockade durch Riesen-`count`; begrenzter Wartepuffer;
  unbekannte MCP-Argumente sichtbar ablehnen; Reset respektiert fremde Entwürfe.

**Non-Goals:**

- Neue Knotentypen; Änderung der Arrange-Algorithmik; MCP-Auth-Modell (by design).

## Decisions

### D1: Clamp in expand, Validierung vor Layout

`PortRule.expand` klemmt `count` auf das Feld-Maximum (defensive Grenze an der
Primitive). Zusätzlich validiert `wiring_write` die Draft-Parameter vor
`_layout`/`arrange`, damit ein Riesen-`count` gar nicht erst expandiert wird.

*Alternativen:* nur die Reihenfolge tauschen — verworfen; `expand` bleibt als
Primitive für andere Aufrufer unsicher, der Clamp an der Quelle ist robust. Das
Maximum aus `FieldSpec`/`limits` ableiten.

### D2: Wartepuffer deckeln und bei Disconnect leeren

`moves` je `_Wait` auf die letzten N begrenzen (z. B. 256) und/oder Einträge nach
Timeout verwerfen; `on_connection_lost` leert `_waiting` und `_reported`.

*Alternativen:* unbegrenzt mit nur Timeout — verworfen; Speicher wächst bei
schnellem Drehen. N als benannte Konstante.

### D3: Unbekannte Argument-Schlüssel ablehnen

`_invalid_arguments` prüft `arguments` gegen `schema.properties`
(`additionalProperties: false`) und nennt unbekannte Schlüssel. Kein voller
JSON-Schema-Validator nötig; Typen prüfen die Handler.

*Alternativen:* `jsonschema`-Bibliothek — neue Dependency, verworfen.

### D4: resetStandard nutzt heldIds und syncCanvasQuestion

`resetStandard` ruft nach `prune` dieselbe Hold-Logik wie `save`: `heldIds()`,
geschriebene Graphen aus `hold` entfernen, `syncCanvasQuestion(hold)`.

## Risks / Trade-offs

- [Risk] Clamp verwirft übergroße Werte still → die Validierung lehnt mit
  Feldbezug ab; der Clamp ist nur defensiv, ein Test deckt die Ablehnung ab.
- [Risk] Wartepuffer-Deckel verliert bewusste Bewegungen → N groß genug für
  normale Bedienung; das Replay bleibt für den behaltenen Ausschnitt korrekt.

## Migration Plan

Reine Code-Fixes, keine Datenmigration. Deploy über `push.sh`.