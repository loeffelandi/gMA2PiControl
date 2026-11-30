# Tasks

## 1. Begrenzte Port-Expansion (N1)

- [x] 1.1 `PortRule.expand` klemmt `count` auf das Feld-Maximum; `wiring_write`
  validiert Draft-Parameter vor `arrange`. Prüfen: neue Tests in
  `test_graph_arrange.py` / `test_graph_config.py` (Riesen-`count` →
  Validierungsfehler mit Feldbezug, keine Blockade; gültige Counts unverändert).

## 2. Fader-Warte-Puffer (N2)

- [x] 2.1 `playback`: `moves` deckeln/Timeout, `on_connection_lost` leert
  `_waiting`/`_reported`. Prüfen: neue Tests in `test_playback.py` (Disconnect
  leert; nie gemeldeter Executor → begrenzte Liste; begrenztes Replay).

## 3. MCP-Argument-Validierung (N8)

- [x] 3.1 `protocol._invalid_arguments` lehnt unbekannte Schlüssel ab
  (`additionalProperties: false`). Prüfen: neuer Test in `test_mcp_protocol.py`
  (unbekanntes Argument → `isError` mit Schlüssel; bekannte gültig).

## 4. Standard-Reset hält fremde Entwürfe (N10)

- [x] 4.1 `configStore.resetStandard` nutzt `heldIds` + `syncCanvasQuestion` wie
  `save`. Prüfen: neuer Test in `configStore.test.ts` (Reset mit überlappendem
  fremden Entwurf → Frage bleibt; sauberer Graph übernimmt).

## 5. Integration

- [x] 5.1 Python- und Web-Suite grün. Prüfen: `pytest -q`; `npm run check &&
  npm test`.

## Workflow follow-up

- Change archivieren und die Haupt-Specs `graph-nodes`, `executor-playback`,
  `mcp-server`, `graph-editor` prüfen.