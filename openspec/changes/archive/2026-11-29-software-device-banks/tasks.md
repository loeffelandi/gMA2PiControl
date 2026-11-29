# Tasks

## 1. Konfiguration und Katalog

- [x] 1.1 `software_banks` und `hardware_bank` in `config/mapping/model.py` und `device_banks.py` parsen und prüfen (Profil mit mindestens zwei Bänken, `hardware_bank` im Profil). Prüfen: Tests für die Szenarien aus „Schlüssel der Software-Bänke“ in `tests/test_config.py`.
- [x] 1.2 `[mapping.bank_select]` (Modifier, `assign`-Zeilen) in Mapping-Modell, Parser und Checks einführen. Prüfen: Tests für gültig, Gerät ohne Software-Bänke, doppelte Zeile, Modifier als Control, jeweils mit Feldpfad.
- [x] 1.3 `[feedback] bank_indicator_ms` und `bank_indicator_color` parsen und in den Katalog aufnehmen. Prüfen: Tests für ungültige Farbe und Dauer; Katalogtest kennt beide Felder.
- [x] 1.4 `refresh_interval_ms` als veraltet behandeln: lesen, Bereich prüfen, einmal je Profil warnen, im Katalog `deprecated`, beim Serialisieren weglassen. Prüfen: Test „Alte Konfiguration auf dem Pi“ startet mit Warnung; Golden-Datei ohne den Schlüssel.
- [x] 1.5 README-Abschnitte zu `[mapping.device_banks]`, `[mapping.bank_select]`, `[feedback]` und `led_feedback` sowie `docs/api.md` ergänzen bzw. das Auffrischen streichen. Prüfen: `tests/test_readme_examples.py` und `tests/test_config_golden.py` grün.

## 2. Bank-Zustand und Umschreiben der Eingaben

- [x] 2.1 `ma2pi/banks.py` mit `BankState` (`shown`, `active` je Gerät, Listener, Reload- und Reopen-Regeln aus „Bank-Zustand über Neuladen und Wiederverbinden“) anlegen. Prüfen: Unit-Tests für Start, Reload mit gültiger/entfallener Bank und Wiedereinstecken.
- [x] 2.2 `midi_input` liefert für Software-Geräte Kanal und Note; `BankState.retag` ordnet über `shown` zu, setzt `event.bank = active` und erkennt Hardware-Wechsel. Prüfen: Tests „Ereignis trägt die aktive Bank“, „Hardware-Bankwechsel erkannt“, „Software-Wechsel bleibt bei Eingaben bestehen“, „Unbekannte Note auf anderem Kanal“.
- [x] 2.3 Umschreiben in `pipeline.process_input` nach Learn und Shutdown-Filter, vor `dispatch`; Daemon verdrahtet `BankState` mit Config-Reload und Geräte-Generationen. Prüfen: Pipeline-Test mit Graph-Control-Filter auf Bank 3 und Test „Release nach dem Umschalten“.

## 3. Graph: Knoten und Standard-Szenario

- [x] 3.1 Quelle `input.bank` in `graph/nodes/sources.py` (bank, changed; kein Impuls nach Start und Tausch), gespeist vom Bank-Listener nach Ende einer Auswertung. Prüfen: Knotentests aus „Bank-Eingang“; `GET /api/graph/nodes` enthält den Typ.
- [x] 3.2 Effekt `bank.select` in `graph/nodes/effects.py`, `GraphSinks.bank_select`, `GraphBridge` → `BankState`; Validierung von Gerät und Bank; gleiche Bank ohne Wirkung. Prüfen: Knotentests aus „Bank wählen“ inklusive Wirkungsbremse.
- [x] 3.3 `compile_standard` übersetzt `[mapping.bank_select]` nach Design D3 (mit und ohne Modifier, mehrere Geräte je Taste). Prüfen: Tests aus dem geänderten Requirement „Standard-Szenarien als impliziter Graph“ (Bank-Umschaltung mit Modifier, Taste ohne Modifier, Modifier losgelassen, leerer Modifier, zwei Geräte) und `tests/golden/standard_graph.json` aktualisiert.
- [x] 3.4 Übernahme: `GET /api/graph/standard` liefert die neuen Knoten; mit `standard_scenarios = "off"` bleibt das Verhalten gleich. Prüfen: bestehender Übernahme-Test um eine Bank-Umschaltung erweitert.

## 4. Feedback ohne Auffrischen

- [x] 4.1 `build_feedback_targets` für Software-Geräte: Noten von `shown`, Ziele von `active`; Bank-Listener setzt Ziele und Poll-Blöcke neu und stößt den Poller sofort an; Wechsel von `shown` verwirft den LED-Cache des Geräts. Prüfen: Tests aus dem geänderten Requirement „LEDs aller Bänke“.
- [x] 4.2 Auffrischen entfernen (`_refresh_out`, `_queue_refresh`, `_refresh_intervals` samt Tests); `_desired` als Soll-Zustand einführen. Prüfen: keine Verwendung von `refresh_interval_ms` mehr außerhalb des Parsers; `tests/test_feedback.py` grün.
- [x] 4.3 Bank-Anzeige: Spalte aus dem Layout, nur Feedback-eigene Noten (ohne `[led]` und Graph-LEDs), Dauer und Farbe aus `[feedback]`, Wiederherstellung aus `_desired`. Prüfen: Tests aus „Bank-Anzeige auf den LEDs“.
- [x] 4.4 Playback-Router sendet `Page <n>` beim Wechsel auf eine Bank mit MA-Page und setzt `_last_bank`. Prüfen: Tests „Software-Bank schaltet MA-Page beim Wechsel“ und „Kein erneutes Senden“.

## 5. Beobachtung und Web-UI

- [x] 5.1 Status-Snapshot `banks`, Bus-Event `bank` und Aktivitäts-Log `bank-change`; `docs/api.md` ergänzen. Prüfen: Snapshot- und Event-Tests.
- [x] 5.2 Svelte-Skills lesen; Badge „Bank n“ auf Statusseite und Geräte-Tab, aktive Bank neben der Editorauswahl in der Gerätefläche. Prüfen: `svelte-autofixer` ohne Befunde, Tests in `StatusPage.test.ts` und `DevicesPage.test.ts`.
- [x] 5.3 Editor für `software_banks`, `hardware_bank` und `[mapping.bank_select]` (Geräteauswahl nur Software-Geräte); `refresh_interval_ms` nicht mehr bearbeitbar. Prüfen: Web-Tests und Typprüfung grün (Befehle aus `web/package.json`).

## 6. Auslieferung und Live-Test

- [x] 6.1 `config.toml`: ENC mit `software_banks = true`, `bank_size = 10`, `[mapping.bank_select]` mit `modifier = "ma"` und U1–U4 → Bank 1–4; `refresh_interval_ms` aus `profiles.d/midicraft-enc.toml` entfernen. Prüfen: `--check-config` grün, Golden-Dateien aktualisiert.
- [x] 6.2 Gesamte Testsuite und Web-Build. Prüfen: `.venv/bin/python -m pytest -q` und die Web-Scripts grün.
- [x] 6.3 Deploy auf den Pi mit der bisherigen Konfiguration. Prüfen: Dienst startet, genau eine Warnung zu `refresh_interval_ms`.
  - **Ergebnis (2026-11-29):** Deploy und Dienststart durch Betreiber bestätigt.
- [x] 6.4 Live-Test am ENC (Hardware-Bank 1): MA + U2 schaltet Bank 2, Executor-LEDs folgen ohne spürbaren Verzug, Spalte 2 leuchtet kurz magenta, Badge zeigt „Bank 2“, U1 ohne MA wirkt wie bisher; physischer Bankwechsel mit bekannter Note setzt die Bank. Prüfen: Betreiber bestätigt, Ergebnis im Design notiert.
  - **Ergebnis (2026-11-29):** Live-Test durch Betreiber bestätigt; Change zum Archivieren freigegeben.

## Workflow follow-up

- `wiring-graph-editor` enthält die Vorlage „Bank per Modifier + Taste“; dort umsetzen, sobald der Editor gebaut wird.
- Nach dem Live-Test archivieren und die Haupt-Specs `device-banks`, `mapping-engine`, `executor-feedback`, `graph-nodes`, `signal-graph`, `runtime-config` und `config-ui` prüfen.
- **Gegen `retire-mapping-tab` (Prüfpunkt 7.1, 2026-11-29):** Beim Archivieren (oder sobald `retire-mapping-tab` die Geräteeinstellungen hat) die `bank_select`-Parameter in die Knotenzuordnung von `GET /api/graph/standard` (`STANDARD_SETTINGS` / Inspektor der Standard-Szenarien) und den Bank-Editor (`[mapping.bank_select]`) in die Geräteeinstellungen des Geräte-Tabs aufnehmen — nicht im Mapping-Tab, der entfällt.
