# Tasks

## 1. Rückbau von add-config-scenarios

- [x] 1.1 Merges `change/scenarios-api`, `change/scenarios-ui`, `change/scenarios-core` auf `main` mit `git revert -m 1` in umgekehrter Reihenfolge zurücknehmen; ADR 0035 samt Eintrag in `docs/adr/README.md` entfernen; Konflikte von Hand lösen (`StandardView.svelte`, `WiringPage.svelte`, `docs/api.md`). Test: volle Suite grün; im Repo kommen weder `scenarios_dir`, `scenarios.d`, `/api/scenarios` noch `scenario_list` vor (Suche); Schattengraph und Layout der Statusseite bleiben.
- [x] 1.2 `web/dist` neu bauen; `npm run test`, `check`, `check:offline`. Test: keine Szenario-Auswahl in Kopfzeile oder Einstellungen.
- [x] 1.3 Pi: Code ausrollen, Konfiguration aus `/var/lib/ma2pi/backups/config-20261130-013751` über die Backup-Wiederherstellung zurückholen, `scenarios.d` entfernen, Dienst neu starten. Prüfen: `GET /api/status` ohne Fehler, Standard-Logik an wie vorher, Verbindung zur MA steht.
- [x] 1.4 Änderung `add-config-scenarios` in `openspec/changes` löschen.

## 2. Konfiguration und Migration

- [x] 2.1 Schlüssel `[graph] active` (Standard `"standard"`) in Parser, Katalog und `GET /api/config`; `graphs.<id>.enabled` und `graph.standard_scenarios` aus Parser und Katalog entfernen (nur Migration liest sie); `standard` als reservierte ID. Test: unbekannte Kennung → Feldfehler `graph.active`; Graph mit ID `standard` zulässig; Golden-Konfigurationstests angepasst.
- [x] 2.2 Schemamigration beim Laden nach der Tabelle in design.md (Entscheidung 5), mit Backup davor und Protokollzeilen für die Randfälle. Test: je Zeile der Tabelle eine Konfiguration; zweite Migration ändert nichts; Konfiguration der neuen Form wird nicht umgeschrieben.
- [x] 2.3 Validierung nur für den aktiven Graphen (Status-Signal-Namen, LED-Noten); Löschen des aktiven Graphen abgelehnt. Test: gleiche LED-Note in zwei Graphen, einer aktiv → gültig; aktiven Graphen entfernen → Feldfehler.

## 3. Laufzeit

- [x] 3.1 Laufzeit lädt genau den aktiven Graphen nach design.md Entscheidung 3: implizit mit eingebauter Logik und `standard_banks` und Schattengraph, gespeichert `standard` als echter Graph, oder ein anderer Graph. Test: je Fall, welche Graphen geladen sind und wer Tasten übernimmt; kein Replay beim Tausch.
- [x] 3.2 Wechsel von `graph.active` über `PUT /api/config`: gehaltene Eingänge und Ausgänge des alten Graphen frei, Zustände neu (`carry_state` nur für gleichen Graphen), Bänke unverändert, Fehlschlag lässt den alten aktiv, `config`-Ereignis. Test: gehaltene Taste mit Executor-Taster beim Wechsel freigegeben; Zustandsknoten beginnen neu; ungültiger Zielgraph; zwei Änderungen mit derselben Generation, eine abgelehnt.
- [x] 3.3 Ein gespeicherter Graph `standard` ersetzt den impliziten ohne Doppelbelegung; `POST /api/graph/standard/reset` entfernt ihn (Backup, atomar, `config`-Ereignis); „schon Vorgabe“ ohne Änderung. Test: Übernahme ohne Verhaltensänderung (bestehender Äquivalenztest mit `graphs.standard`); Zurücksetzen mit und ohne aktiven Standard; anderer Graph bleibt aktiv.
- [x] 3.4 `GET /api/graph/standard` unverändert nutzbar; `GET /api/graph/state` und Beobachten für den aktiven Graphen; für nicht aktive Graphen `404 unknown_graph` mit klarem Text. Test: Beobachten des aktiven Graphen, des inaktiven.

## 4. MCP

- [x] 4.1 `wiring_set_enabled` → `wiring_activate` (`graph`, `expected_generation`, nur mit `mcp.write`, Journal); `wiring_overview`/`wiring_get_graph` nennen `active`; `wiring_save_graph` legt neue Graphen inaktiv an; `wiring_delete_graph` lehnt den aktiven ab. Spec und Doku von `add-mcp-server` (`docs/mcp.md`, `openspec/changes/add-mcp-server/specs/mcp-server/spec.md`) entsprechend anpassen. Test: Aktivieren ohne Schreibschalter abgelehnt; veraltete Generation abgelehnt; Journal enthält Kennung; Löschen des aktiven abgelehnt.

## 5. Oberfläche

- [x] 5.1 Graphenliste: „Standard“ zuerst, aktiver Graph markiert, „Aktivieren“ bei den anderen, Sperre während des Wechsels, Rückfrage bei offenem Entwurf, Neuladen nach `config`-Ereignis eines anderen Clients. Test: Aktivieren; Entwurf offen (Abbruch/Bestätigung); Wechsel durch anderen Client.
- [x] 5.2 Löschen: für den aktiven Graphen und `standard` nicht angeboten, mit Hinweis. Test: beide Fälle.
- [x] 5.3 Standard-Graph direkt bearbeitbar: Strukturänderung speichert `graphs.standard` nach Erklärung („ersetzt die Standard-Logik, einfache Felder wirken nicht mehr“); „Zum Bearbeiten übernehmen“ entfällt; Parameteränderung am unveränderten Standard läuft wie bisher in die Felder. Test: Struktur ändern und speichern; Abbruch; Parameter ändern.
- [x] 5.4 „Auf Standard zurücksetzen“ mit Bestätigung, nur sichtbar bei gespeichertem `standard`; Hinweis „Vorgabe gilt“ sonst. Test: Zurücksetzen, Abbruch, nicht sichtbar.
- [x] 5.5 Fehler beim Wechseln, Speichern und Zurücksetzen als bleibende Meldung (vorhandenes Meldungssystem). Test: Fehlerantwort erzeugt eine bleibende Meldung.
- [x] 5.6 Oberflächentexte „Standard-Szenarien“ zu „Standard-Graph“ (Verdrahtung, Geräteseite, Hinweise „durch Graph ersetzt“). Test: bestehende Tests angepasst, kein „Szenario“ in `web/src`.

## 6. Dokumentation

- [x] 6.1 `docs/configuration.md` (Schlüssel `graph.active`, Migration), `docs/api.md` (`graph.active` über `PUT /api/config`, `POST /api/graph/standard/reset`), `docs/mcp.md`, README; ADR „Ein aktiver Graph, Standard als Überschreibung“ (Status Proposed, Entscheidungen 1 bis 4). Verifizieren: dokumentierte Defaults und Regeln stimmen mit dem Spec überein.

## 7. Integration und Abnahme

- [x] 7.1 Volle Suite: `pytest -q`, in `web/` `npm run check`, `npm run test`, `npm run check:offline`, `npm run build`; `openspec validate single-active-graph --strict` fehlerfrei.
- [x] 7.2 Abnahme auf dem Pi: Migration der laufenden Konfiguration (Verhalten unverändert: Tasten, LEDs, Bank-Umschaltung), Leuchten der Leitungen, einen eigenen Graphen anlegen und aktivieren (Tasten und LEDs am Gerät), zurück auf „Standard“, Standard ändern und zurücksetzen, Wechsel per MCP. Ergebnis dokumentieren. Ergebnis: Standard bearbeiten und Leitungsleuchten bestätigt; eigener Graph per MCP aktiviert und zurück auf Standard; Zurücksetzen-Dialog vollständig bedienbar.
- [x] 7.3 `add-mcp-server`: Abnahme am Gerät (Aufgabe 9.3) zusammen mit 7.2, danach beide Änderungen archivieren und ADR-0034 auf „Accepted“ setzen.
