# Tasks

## 1. Graph und Feedback

- [x] 1.1 Knoten `bank.indicator` in `ma2pi/graph/nodes/effects.py` (Parameter `device`, Eingang `in` bool, Prüfung wie `bank.select`), Effekt `bank_indicator`, Senke `bank_indicator(owner, device, held)` in `graph/sinks.py` und `graph_bridge.py`. Prüfen: Knotentests (Halten, Loslassen, Tausch, ungültiges Gerät) und `nodes.fixture.json` neu erzeugt.
- [x] 1.2 `ExecutorFeedback.hold_bank_indicator(owner, device, held)` und gehaltenes Overlay (`until = None`) in `feedback/indicator.py`/`overlay.py`; Wechsel bei gehaltener Anzeige zeichnet die neue Spalte ohne Ablauf; `bank_indicator_ms = 0` schaltet ab; Halter zählen je Gerät. Prüfen: Tests in `tests/test_feedback_banks.py` für „Spalte bleibt sichtbar“, „Wechsel bei gehaltenem Modifier“, „Loslassen“, „Wechsel ohne Modifier“, „Anzeige aus“.
- [x] 1.3 `release_owners` und Graph-Tausch beenden die gehaltene Anzeige; `daemon.py` verdrahtet die Senke mit dem Feedback. Prüfen: Test „Graph-Tausch“.
- [x] 1.4 `add_bank_select` in `graph/standard.py`: je Gerät ein `bank.indicator` an `bank_modifier.held`, nur mit Modifier. Prüfen: Tests „Modifier und zwei Geräte“ und „Ohne Modifier“ in `tests/test_graph_templates.py` bzw. Standard-Graph-Tests.

## 2. Konfiguration und Doku

- [x] 2.1 `config.toml`: `asl_button_3` nach `[mapping.modifiers]`, aus `[mapping.keys]` entfernen, `bank_select` mit Modifier `asl_button_3` und Zeilen U1–U4 sowie `mc_row{1,2,3}_{1..5}`. Prüfen: `--check-config`, Golden-Dateien, Test „Nipple-Control per auto“.
- [x] 2.2 Test „Spaltentaste mit/ohne Modifier“ und „MA schaltet nicht mehr“ über die Mapping-Engine mit dem mitgelieferten Mapping. Prüfen: Tests grün.
- [x] 2.3 Wiring-Vorlage „Bank per Modifier + Taste“ um `bank.indicator` ergänzen. Prüfen: `web/src/lib/graph/templates.test.ts`, Web-Testsuite und Typprüfung.
- [x] 2.4 README, `docs/configuration.md`, ADR 0032 (kurzer Nachtrag: Nipple + Spaltentasten, gehaltene Anzeige). Prüfen: `tests/test_readme_examples.py` grün.

## 3. Auslieferung und Live-Test

- [ ] 3.1 Web-Build, komplette Testsuite, PR, Deploy auf den Pi. Prüfen: CI grün, Dienst startet ohne Fehler.
- [ ] 3.2 Live-Config per Patch umstellen (`mapping.modifiers`, `mapping.keys` ohne `asl_button_3`, `mapping.bank_select`). Prüfen: `GET /api/config` zeigt die neue Belegung.
- [ ] 3.3 Live-Test am ENC: Nipple halten → aktive Spalte leuchtet dauerhaft; Spaltentaste → Bank wechselt, Spalte wandert; Loslassen → Executor-LEDs; U1–U4 wie bisher; schnelle Tipps auf 101/102 ohne Verlust; Nipple allein und Nipple + Encoder wie vorher. Prüfen: Betreiber bestätigt, Ergebnis im Design unter „Live-Test“ notiert.

## Workflow follow-up

- `software-device-banks` zuerst archivieren, dann diesen Change nach bestätigtem Live-Test archivieren und Haupt-Specs prüfen.
