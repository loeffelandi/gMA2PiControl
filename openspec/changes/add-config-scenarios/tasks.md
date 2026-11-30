# Tasks

## 1. Modell und Laden

- [x] 1.1 Schlüssel `scenarios_dir` und `[scenario] active` in Konfiguration, Katalog und API (`scenarios_dir` nicht per API änderbar); Pfadregeln wie bei `profiles_dir`. Test: Pfad absolut oder mit `..` abgelehnt; Patch auf `scenarios_dir` verworfen; Konfiguration ohne beide Schlüssel unverändert gültig.
- [x] 1.2 Szenariodateien lesen (`ma2pi/config/scenarios/`): Kennung aus Dateiname, `[scenario]` mit Titel, erlaubte Abschnitte `mapping`, `graph`, `graphs`, `led`, Fehler mit Dateiname und Abschnitt. Test: gültige Datei, fremder Abschnitt, ungültige Kennung, leeres Verzeichnis, Titel fehlt.
- [x] 1.3 Auflösung des aktiven Szenarios: wirksame `mapping`, `graphs`, `graph`, `led` aus der aktiven Datei; Szenarioabschnitte in der Hauptdatei bei gesetztem `scenarios_dir` abgelehnt; unbekanntes `active` abgelehnt; ohne `scenarios_dir` implizites Szenario `standard` aus der Hauptdatei. Test: zwei Szenarien, nur das aktive wirkt; Hauptdatei mit `[mapping]` abgelehnt; Altkonfiguration liefert dieselbe wirksame Konfiguration wie vorher (Golden).
- [x] 1.4 `AppConfig` trägt Szenarienliste und aktive Kennung; `redacted_config` und kanonische TOML-Form zeigen sie. Test: GET liefert Liste und aktives Szenario, Golden-Konfigurationstests angepasst.

## 2. Schreiben, Backup, Umwandlung

- [x] 2.1 Patch-Routing: Szenarioabschnitte in die Datei des aktiven Szenarios, Rest wie bisher; atomar über mehrere Dateien in der bestehenden Schreibreihenfolge. Test: Mapping-Patch ändert nur die aktive Datei; gemischter Patch; Fehler in jedem Schritt lässt alle Dateien unverändert.
- [x] 2.2 Backup und Wiederherstellung schließen das Szenarienverzeichnis und die aktive Auswahl ein. Test: Backup mit zwei Szenarien, danach eines gelöscht und eines verändert, Wiederherstellung stellt beide und die Auswahl her.
- [x] 2.3 Umwandlung einer Konfiguration ohne `scenarios_dir` (Endpunkt), mit Backup, alles oder nichts, Probe auf gleiche wirksame Konfiguration. Test: Eingabefolge vor und nach der Umwandlung gleiche Wirkungen; Fehler beim Schreiben der zweiten Datei lässt Altzustand; zweiter Aufruf liefert klare Ablehnung.

## 3. Verwalten und Aktivieren

- [x] 3.1 Endpunkte `GET /api/scenarios`, `POST /api/scenarios` (Kopie), `PATCH /api/scenarios/<id>` (Titel), `DELETE /api/scenarios/<id>`; aktives und letztes Szenario nicht löschbar; Kennung unveränderlich. Test: je Fall inklusive Ablehnungen und `config`-Ereignis.
- [x] 3.2 Aktivieren über `PUT /api/config` mit `scenario.active`: Laufzeit gibt gehaltene Tasten und Ausgänge frei, baut Engine, Graph-Laufzeit, Feedback-Ziele auf, gleicht MIDI-Remotes ab, sendet LEDs neu; Bänke bleiben, soweit vorhanden. Test: gehaltene Taste mit Executor-Taster wird beim Wechsel freigegeben; Modifier und Graph-Zustände beginnen neu; fehlgeschlagener Wechsel lässt `active` und Laufzeit unverändert; zwei gleichzeitige Änderungen, eine wird als veraltet abgelehnt.
- [x] 3.3 „Standard wiederherstellen“: Vorgabe aus `ma2pi/defaults/standard.toml` ersetzt die Szenariodatei `standard` nach Backup; unpassende Vorgabe (unbekannte Controls) mit Feldpfaden abgelehnt; andere Szenarien unberührt. Test: verändertes Standard-Szenario zurückgesetzt, Backup vorhanden, anderes Szenario unverändert, Ablehnung ohne Teilschreibung.
- [x] 3.4 „Zum Bearbeiten übernehmen“ arbeitet innerhalb des aktiven Szenarios (Graph unter neuer Kennung speichern und `standard_scenarios = "off"` in einer Szenariodatei, ein Patch). Test: Übernahme ohne Verhaltensänderung im Szenario; übernommener Graph liegt nur im aktiven Szenario.

## 4. Mitgelieferte Dateien

- [x] 4.1 `scenarios.d/standard.toml` aus den Belegungsabschnitten der mitgelieferten `config.toml` erzeugen, `config.toml` auf `scenarios_dir` und `[scenario] active` umstellen, Paketkopie `ma2pi/defaults/standard.toml` (in `pyproject.toml` eingebunden). Test: Golden: frische Konfiguration verhält sich wie vor der Änderung (bestehende Mapping-, Graph- und Feedback-Tests bleiben ohne Änderung grün); Paketkopie gleich der ausgelieferten Datei.
- [x] 4.2 `deploy/install.sh` legt das Szenarienverzeichnis an und überschreibt vorhandene Szenariodateien nie (wie Profildateien), Hinweis bei Abweichung. Test: Skript-Prüfung (Shell-Test) mit vorhandener und fehlender Datei.

## 5. Oberfläche

- [x] 5.1 Kopfzeile: aktives Szenario mit Auswahl (nur bei mehr als einem Szenario), Sperre während des Wechsels, Rückfrage bei ungespeicherten Entwürfen, Neuladen von Geräte-Tab und Editor nach `config`-Ereignis. Test: Wechsel ohne Entwurf; Wechsel mit Entwurf abgebrochen und bestätigt; Wechsel durch anderen Client lädt neu.
- [x] 5.2 Einstellungen: Abschnitt „Szenarien“ (Liste, Kopieren, Titel ändern, Löschen mit Bestätigung, „Standard wiederherstellen“ mit Bestätigung, Umwandlung bei Konfiguration ohne Szenarien mit Erklärung). Test: jede Aktion, aktives Szenario nicht löschbar mit Hinweis, Umwandlung sichtbar nur ohne Verzeichnis.
- [x] 5.3 Begriffe: „Standard-Szenarien“ (eingebaute Logik) in Oberfläche und Beschriftungen zu „Eingebaute Standard-Logik“ ändern; Schlüssel bleiben. Test: bestehende Oberflächentests angepasst, kein Text „Standard-Szenarien“ für die Logik.
- [x] 5.4 Fehler beim Wechsel, Kopieren, Löschen und Wiederherstellen als bleibende Meldung (Teil des Meldungssystems der Oberfläche). Test: Fehlerantwort erzeugt eine Meldung, die nicht von selbst verschwindet.

## 6. MCP

- [ ] 6.1 Werkzeuge `scenario_list` (lesend) und `scenario_activate` (nur `mcp.write`, `expected_generation`, Journal); Registry und Werkzeugliste von sechzehn auf achtzehn, Spec `mcp-server` nach Archivierung von `add-mcp-server` anpassen. Test: Liste mit aktivem Szenario; Aktivieren ohne Schreibschalter abgelehnt; veraltete Generation abgelehnt; Journal enthält Kennung.
- [ ] 6.2 Mapping- und Verdrahtungswerkzeuge nennen das aktive Szenario in der Antwort; Schreibgrenze erlaubt `scenario.active` nur über `scenario_activate`. Test: Antwort enthält Kennung; Patch auf `scenario` in `mapping_assign` abgelehnt.

## 7. Dokumentation

- [ ] 7.1 `docs/configuration.md` (Schlüssel, Dateiform, Umwandlung, Wiederherstellen), `docs/api.md` (Endpunkte), `docs/mcp.md` (Werkzeuge), README; ADR (Entscheidungen 1 bis 4 und 7, Status Proposed). Verifizieren: dokumentierte Defaults und Regeln stimmen mit dem Spec überein.

## 8. Integration und Abnahme

- [ ] 8.1 Volle Suite: `pytest -q`, in `web/` `npm run check`, `npm run test`, `npm run check:offline`, `npm run build`; `openspec validate add-config-scenarios --strict` fehlerfrei.
- [ ] 8.2 Abnahme auf dem Pi: Umwandlung der laufenden Konfiguration (Backup prüfen, Verhalten unverändert), zweites Szenario durch Kopieren anlegen und dort eine Taste anders belegen, Wechsel hin und zurück (Tasten und LEDs am Gerät, MIDI-Remotes in der MA), „Standard wiederherstellen“, Wechsel per MCP. Ergebnis dokumentieren.
