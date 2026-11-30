# Tasks

## 1. Konfiguration `[mcp]`

- [x] 1.1 `McpSettings` und `parse_mcp` in `ma2pi/config/services.py` (und Fassade): `write` und `allow_commands` Default `false`, `token` leer oder ≥ 16 Zeichen; unbekannte Schlüssel ablehnen. Test: Defaults, zu kurzes Token, gültiges Token, `allow_commands` ohne `write` gültig.
- [x] 1.2 `AppConfig` um `mcp` erweitern, Loader und Golden-/Config-Tests anpassen. Test: `--check-config` mit und ohne `[mcp]`.
- [x] 1.3 Katalogfelder `mcp.write` und `mcp.allow_commands` (Gruppe `mcp`, Scope `global`); `mcp.token` in der Geheimnis-Ausnahmeliste. Test: Katalog enthält beide Felder, enthält kein Token-Feld.
- [x] 1.4 `redacted_config` und Apply-Patch: `token_set` statt Token, Token nur schreiben. Test: GET liefert kein Klartext-Token; Log-Redaction greift.

## 2. Protokoll und Route

- [x] 2.1 `ma2pi/mcp/protocol.py`: JSON-RPC für Revision `2026-07-28` (`server/discover`, Header-Validierung, `resultType`/`ttlMs`/`cacheScope`) und ältere Revisionen (`initialize` ohne Session, `ping`); Benachrichtigungen → 202; Werkzeugfehler als Ergebnis mit `isError: true`, unbekanntes Werkzeug `-32602`. Test: Discover, initialize, `notifications/initialized` 202, unbekannte Version `-32022`, HeaderMismatch `-32020`, unbekannte Methode 404/`-32601`, Ausnahme im Werkzeug → `isError` ohne Traceback.
- [x] 2.2 `ma2pi/web/routes/mcp.py` und Registrierung vor dem SPA-Catch-all; `Content-Type` → 415, GET/DELETE → 405; Token-Prüfung zeitkonstant und PIN-ohne-Token → 401; Origin über bestehenden Guard; `/.well-known/*` → 404. Test: ohne Token bei gesetztem Token 401; PIN aktiv ohne Token 401; gültiges Bearer durch; `text/plain` 415; `/.well-known/oauth-protected-resource` 404.
- [x] 2.3 `tools/list` liefert die sechzehn Werkzeuge in fester Reihenfolge unabhängig von den Schaltern. Test: Reihenfolge und Vollständigkeit bei `write` aus/an.
- [x] 2.4 Gemeinsamer Schreibpfad für alle Schreibwerkzeuge: Prüfung von `mcp.write`, `expected_generation`, Schreibgrenze auf dem fertigen Patch, `mcp.allow_commands` gegen den Stand vor dem Schreiben, `ConfigStore.apply`, `apply_busy` als `isError`, Journal-Eintrag. Test: jeder Ablehnungsgrund ändert nichts; Patch außerhalb der Grenze wird abgelehnt; Journal enthält Werkzeug und Ziel, bei Befehlen den Text, nie das Token.

## 3. Gemeinsame Lesewerkzeuge

- [x] 3.1 `ma2pi_status` mit Verbindung, Geräten, jüngster Aktivität, Generation und beiden Schaltern, ohne Geheimnisse. Test: kein Passwort/PIN/Token in der Antwort.
- [x] 3.2 `ma2pi_controls` (Geräte, Profil, Bänke, Bankgröße, Controls mit Art, Encoder-Kennung, Ports, LED-Noten) und `ma2pi_hardkeys`. Test: Control-Art und Ports; Bankgröße; Hardkey-Liste deckt `is_known`-Namen ab, Unbekanntes fehlt.

## 4. Mapping

- [x] 4.1 Fixture `tests/fixtures/assignment_patches.json`: Fälle aus Konfiguration, Scope, Control und Aktion mit erwarteter Auflösung (Aktion, Ziel, Herkunft, Offset, Konflikt) und erwartetem Patch; `assignment.test.ts` prüft die TypeScript-Seite dagegen. Mindestens: Hardkey global, Bank-Override, Aktion wechseln, Executor mit Bank-Offset, Encoder mit Screen-Encoder, Modifier, Entfernen global und in der Bank, `replace_override_in`. Test: `npm run test` grün.
- [x] 4.2 `ma2pi/mcp/assignment/`: Auflösung, Prüfung und Patches als Port von `assignment.ts`, jedes Modul unter 600 Zeilen. Test: pytest gegen `assignment_patches.json` und `assignment_golden.json`.
- [x] 4.3 `mapping_get` je Gerät und Bank, optional ein Control. Test: geerbter Executor mit Offset, expliziter Bank-Eintrag, unbelegtes Control, unbekanntes Gerät als `isError`.
- [x] 4.4 `mapping_validate` mit Vorschau (neue und ersetzte Belegung, verdeckende Bänke, Hinweis auf `mcp.allow_commands`), auch bei `write` aus. Test: schreibt nichts; ungültiges Encoder-Ziel nennt das Feld.
- [x] 4.5 `mapping_assign` und `mapping_clear` über den Schreibpfad aus 2.4. Test: Hardkey global; nur diese Bank; Aktion wechseln lässt keine Altfelder; Bank-Eintrag entfernen zeigt wieder das Geerbte; Command ohne `allow_commands` abgelehnt, mit gesetzt; `config`-Ereignis auf dem Bus.

## 5. Verdrahtung lesen

- [x] 5.1 `wiring_overview` und `wiring_node_types` (Kurz/Voll) aus Runtime/Katalog. Test: Überblick enthält Generation; Vollform eines Typs stimmt mit `GET /api/graph/nodes` überein.
- [x] 5.2 `wiring_examples` aus der Kopie `ma2pi/mcp/examples.json` mit den vorausgesetzten Controls je Vorlage. Test: Abweichung von `web/src/lib/graph/templates.fixture.json` scheitert; jede Vorlage besteht die Graph-Validierung mit einer Konfiguration, die ihre Controls enthält.
- [x] 5.3 `wiring_get_graph` (inkl. `standard`) mit aufgelösten Ports und Generation. Test: bekannter Graph, Standard, unbekannte Kennung.
- [x] 5.4 `wiring_validate` ohne Schreiben; Feldpfad bei Fehler; Hinweis bei neuem `ma.command` ohne `allow_commands`. Test: typfremde Leitung, gültiger Entwurf ändert die Config nicht.
- [x] 5.5 `wiring_observe` mit eigenem Listener, Fenster 0–10 s, Impulse und Deltas; nur aktive Graphen. Test mit Uhr: Fenster 0 liefert Stand; simulierte Impulse erscheinen; paralleler `GraphWatch` erhält weiter Ereignisse; inaktiver Graph nennt den Grund und `wiring_activate`.

## 6. Verdrahtung schreiben

- [x] 6.1 Merge-Patch-Diff (Python-Gegenstück zu `diffTree`) und `wiring_save_graph`; Positionen bestehender Knoten erhalten; aktiver Graph unverändert, neue Graphen inaktiv. Test: veraltete Generation abgelehnt; Position bleibt; Backup entsteht; neuer Graph mit `enabled = true` im Entwurf landet inaktiv; bestehender aktiver bleibt aktiv; neuer oder geänderter `ma.command` ohne `allow_commands` abgelehnt, unveränderter durch.
- [x] 6.2 `wiring_activate` und `wiring_delete_graph`; aktiver Graph nicht löschbar. Test: bei `write` aus Ablehnung mit Hinweis; veraltete Generation bei beiden abgelehnt; Journal enthält die Kennung; `config`-Ereignis auf dem Bus.

## 7. Oberfläche

- [x] 7.1 Gruppe `mcp` in `PLACES` (Ort `advanced`) und Titel „KI-Zugriff (MCP)“ in `web/src/lib/settings/layout.ts`; `mcp.write` und `mcp.allow_commands` in `MANAGED_ELSEWHERE`. Test: `layout.test.ts` (jede Gruppe genau ein Ort) grün; Panel „Allgemein“ zeigt beide Schalter nicht.
- [x] 7.2 Abschnitt „KI-Zugriff (MCP)“ in `AdvancedPage.svelte`: beide Schalter (`allow_commands` mit Erklärung und Beispiel, nur bei `write` bedienbar), Token setzen/erzeugen, URL, kopierbares Client-Snippet, Hinweis bei PIN ohne Token. Test: Speichern von `write`, `allow_commands` und Token; UI zeigt `token_set`; Snippet enthält `/mcp`; jeder Schalter erscheint auf der Seite genau einmal.

## 8. Dokumentation

- [x] 8.1 `docs/mcp.md` mit Verbindungsbeispiel, Werkzeugliste nach Bereichen, typischen Abläufen (Taste belegen, Graph bauen) und Sicherheitsmodell (zwei Schalter; Schreibgrenze gilt nur für MCP; PIN plus Token beschränkt den Agenten auf MCP); Verweise in `docs/api.md`, `docs/configuration.md`, README. Verifizieren: dokumentierte Defaults und Token-Regel stimmen mit Spec überein.

## 9. Integration und Abnahme

- [x] 9.1 Volle Suite: `pytest -q`, in `web/` `npm run check`, `npm run test`, `npm run check:offline`, `npm run build`; `openspec validate add-mcp-server --strict` fehlerfrei.
- [x] 9.2 Smoke-Test: Daemon mit `--dry-run`, Cursor (oder vergleichbarer Client) gegen `http://…/mcp` – Discover/initialize, Lesewerkzeuge, `mapping_validate`, `wiring_validate`; mit Token und `write`; Verhalten bei fehlendem Token (401); Ergebnis (Protokollrevision, Header-Unterstützung, Anzeige bei 401) in `docs/mcp.md` nachziehen falls nötig. Erledigt per curl gegen `--dry-run` (401, discover, initialize, Lese- und Schreibwerkzeuge, Graph anlegen/aktivieren/löschen); ein Lauf mit Cursor selbst steht noch aus.
- [x] 9.3 Abnahme auf dem Pi: Taste per Agent auf Hardkey und auf Executor legen, Wirkung an der MA prüfen, Bank-Override setzen und entfernen; Überblick und Live-Observe bei Tastendruck; optional Graph speichern und aktivieren; Geräte-Tab und Editor laden nach `config`-Ereignis neu. Ergebnis dokumentieren. Ergebnis: am Pult bestätigt, einschließlich Graph speichern und aktivieren.

## Workflow follow-up

- Nach bestandener Abnahme archivieren und Specs syncen.
- ADR-0034 von Proposed auf Accepted setzen, wenn Smoke-Test und Pi-Abnahme grün sind.
