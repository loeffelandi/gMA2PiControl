# Tasks

## 1. Backend: Parameterherkunft und Katalog

- [x] 1.1 Katalog: `led.enabled` und `led.device` in die neue Gruppe `led.output` verschieben (Pfade unverändert). Test: Katalogtests grün, `GET /api/config/schema` nennt die Gruppe, `led.mode` enthält nur noch Note, Farben, Helligkeit.
- [x] 1.2 `ma2pi/graph/standard.py`: Zuordnung Knoten-ID → Feldpfade für `led_mode`, `led_fine`, `led_nipple`; `GET /api/graph/standard` liefert `settings` nur für vorhandene Knoten. Test: Antwort mit und ohne LED-Ausgabe, Toggle- und Modifier-Knoten ohne Eintrag, veraltete Bindungsfelder nicht enthalten.
- [x] 1.3 Vollständigkeitstest: Jeder Pfad aus `settings` steht im Katalog und ist nicht veraltet; jedes nicht veraltete Feld aus `led.mode`, `led.fine`, `led.nipple` gehört zu genau einem Knoten. Test scheitert, wenn ein neues LED-Feld ohne Knoten ergänzt wird (gegenprobe lokal).
- [x] 1.4 `docs/api.md`: `settings` bei `GET /api/graph/standard` beschreiben; Beispiel stimmt mit der Antwort des Tests aus 1.2 überein.

## 2. Verdrahtung: Parameter im Inspektor der Standard-Szenarien

- [x] 2.1 `web/src/lib/api.ts`: `GraphStandard.settings` typisieren; Test der Antwortform mit und ohne `settings`.
- [x] 2.2 `StandardView`: `SettingsForm` (Draft `standard`) über alle Pfade aus `settings`; Inspektor rendert zum gewählten Knoten dessen Felder mit den Feldkomponenten, Speichern und Verwerfen; nach dem Speichern und bei neuer Generation Graph neu laden. Test: Note der Fine-LED ändern speichert `led.fine_note`, Knoten zeigt den neuen Wert; Knotenwechsel behält den Entwurf.
- [x] 2.3 Gates im Inspektor: Standard-Szenarien aus → keine editierbaren Felder, Hinweis mit `WiringLink` zum ersetzenden Graphen; LED-Ausgabe aus → Hinweis auf „LED-Ausgabe“ im Geräte-Tab. Test je Fall.
- [x] 2.4 Knoten ohne Feld: `input.control`-Knoten nennen ihre Belegung und bieten „Im Geräte-Tab öffnen“ (Kontext `provideOpenDevices`, Gerät und Bank vorgewählt). Test: Klick öffnet den Geräte-Tab mit dem Gerät der Toggle-Taste.
- [x] 2.5 `App.svelte`: Draft `standard` zum Wiring-Tab in `draftIds`, damit ungespeicherte Inspektor-Werte beim Tabwechsel nachfragen. Test: Tabwechsel mit Entwurf zeigt die Nachfrage.
- [x] 2.6 Text der Ansicht anpassen („Struktur schreibgeschützt, Werte im Inspektor änderbar“) und README-Abschnitt „Wiring in the editor“ ergänzen; Schritte im Browser nachvollziehen.

## 3. Backend: Lernen

- [x] 3.1 Lerndienst: Lernart `any`, das erste Ereignis entscheidet zwischen `key` und `encoder`. Test: Taste zuerst, Encoder zuerst, Timeout; `docs/api.md` ergänzt.
- [x] 3.2 `POST /api/device-learn/bind` (`device`, `bank`, `control`, `channel`, `note`) über `build_bank_patch` mit Kanal- und Eindeutigkeitsprüfung. Test: Bindung gespeichert, falscher Kanal, Note vergeben (Meldung nennt Control), ungültige Konfiguration ohne Teiländerung; `docs/api.md` ergänzt.

## 4. Geräte-Tab: Auswahl-Panel

- [x] 4.1 Auswahl: Klick wählt ein Control, Shift/Strg-Klick erweitert in Klick-Reihenfolge, Rechtsklick und langes Drücken wählen ohne Browser-Menü; Zeilen der Liste wählen genauso. Test je Fall, Geräte- und Bankwechsel leeren die Auswahl.
- [x] 4.2 Panel unter der Fläche mit Satz „was das Control tut“ (aus dem Zuweisungsmodell) und Reiter „Control“ mit dem Inhalt des bisherigen `AssignmentDialog`; Mehrfachauswahl zeigt die verteilte Zuweisung; Auswahlwechsel mit Entwurf fragt nach; Auswahl scrollt das Panel ins Bild. Test: Satz für Executor-, Hardkey- und freies Control, Speichern erzeugt denselben Patch wie bisher der Dialog, verteilte Zuweisung 1–5.
- [x] 4.3 Gruppeneinstellungen im Reiter „Control“: Auflösung und Encoder-Beschleunigung bei Attribut-Encodern, Wert-Beschleunigung bei beschleunigten Wertencodern, jeweils „gilt für alle …“. Test: Kurve ändern schreibt `mapping.encoder_acceleration.curve`; Taste zeigt keine Encoder-Einstellungen.
- [x] 4.4 Reiter „Feedback“: Herkunft der LED (Executor-Rückmeldung, LED-Knoten eines Graphen oder der Standard-Szenarien mit Verweis, keine), Felder aus `feedback` und `profile.led_feedback` mit Geltungshinweis. Test je Herkunft mit Fixtures, Verweis öffnet den Knoten in der Verdrahtung.
- [x] 4.5 „Einstellungen“ am Gerät: `BankSettings`, beim LED-Gerät `led.output` und `led.channels` mit Erklärsatz. Unter der Fläche keine Einstellungsabschnitte mehr (`ScreenModeSection`, „ASL-LEDs“, „Tasten-LEDs“ entfernt). Test: Bankgröße speichern; keine Felder aus `led.mode`, `led.fine`, `led.nipple`, `mapping.screen_mode`, `mapping.screen_encoders` im Geräte-Tab.
- [x] 4.6 Umschalter „Fläche / Liste“ je Gerät mit Layout; Liste mit Herkunft und „in dieser Bank nicht gebunden“. Test: Umschalten, Gerät ohne Layout ohne Umschalter, Auswahl aus Liste und Fläche erzeugt denselben Patch.
- [x] 4.7 Eintrag „Ohne Gerät“ mit Anzahl in der Geräteliste; Liste verwaister Einträge aus `MappingPage` als Komponente, inklusive `mapping.screen_encoders`-Slots ohne Encoder. Test: Entfernen löscht den Eintrag, ohne verwaiste Einträge kein Listeneintrag.
- [x] 4.8 `settings/layout.ts`: Gruppentitel, Gates und Platzierung aufräumen; Test, dass jedes nicht veraltete Katalogfeld genau einen Ort hat (Control, Feedback, Geräteeinstellungen, Standard-Szenarien, Erweitert).
- [x] 4.9 Mehrfachauswahl per Checkbox (Listenzeile, Zellenecke, Kopf-Checkbox in der Liste) und Auswahlleiste mit Anzahl, Chips und „Auswahl leeren“; Hinweistext angepasst; Tests für Toggle-Reihenfolge, Entwurfsabfrage, Lernmodus-Bindung und Leiste.

## 5. Geräte-Tab: Lernmodus

- [x] 5.1 Schalter „Lernen“ im Kopf der Fläche (`kind: "any"`, Folgesitzungen bis aus, Tabwechsel oder 15 s Ruhe); bekanntes Control wird ausgewählt, animiert und im Panel geöffnet. Test mit gemocktem Lernergebnis für Taste und Encoder, Beenden in allen drei Fällen.
- [x] 5.2 Unbekannte Note: Hinweis „Note … auf Kanal … – Feld anklicken“, Klick ruft `bind` auf; falscher Kanal und vergebene Note zeigen die Meldung. Test je Fall.
  - Backend: `MidiManager.set_unbound_passthrough` liefert während Learn ungebundene Noten als `InputEvent` mit leerem Control + `note`/`channel`; `LearnResult` trägt sie; UI-Tests in `DevicesLearn.test.ts`.
- [x] 5.3 „Alle ungebundenen der Reihe nach“ im Lernmodus; nach dem letzten Control ruft die Oberfläche `finish` selbst auf, „Speichern“ heißt „Fertig“. `LearnPanel` und `LearnStatusBar` in einer Lernzustands-Komponente zusammenführen. Test: automatischer Abschluss, Abbrechen verwirft, eine Sitzung über Geräte-Tab und Verdrahtung hinweg.

## 6. Mapping-Tab entfernen

- [x] 6.1 `App.svelte`: Tab `mapping` entfernen, `#/mapping` und gespeicherte Auswahl auf `devices` abbilden; `MappingPage.svelte`, `ScreenModeSection.svelte` und ihre Tests löschen. Test: Navigation ohne „Mapping“, `#/mapping` öffnet Geräte.
- [x] 6.2 `ParityMatrix.test.ts` entfernen; Tests, die „beide Tabs“ prüfen, auf Geräte-Tab bzw. Fläche/Liste umstellen. `npm run test` und `npm run check` grün.
- [x] 6.3 Neues ADR „Ein Zuweisungsort, Szenario-Parameter am Knoten“, Hinweis „teilweise abgelöst“ in ADR-0025, ADR-README-Index. Verifizieren: Links lösen auf.
- [x] 6.4 `docs/acceptance-config-ui.md` und README auf Geräte-Tab und Verdrahtung umstellen; `rg -n "Mapping-Tab|Mapping-Seite" README.md docs/` findet nur noch historische Stellen (ADRs).

## 7. Integration und Abnahme

- [x] 7.1 Prüfpunkt `software-device-banks`: Ist es zuerst archiviert, `bank_select`-Felder in die Zuordnung aus 1.2 und den Bank-Editor in die Geräteeinstellungen aufnehmen; sonst in dessen Tasks vermerken. Ergebnis hier notieren.
  - **Ergebnis (2026-11-29):** `software-device-banks` ist **nicht** archiviert (offen: 6.3 Deploy, 6.4 Live-Test). Deshalb hier keine `bank_select`-Felder in `STANDARD_SETTINGS` und kein Bank-Editor in den Geräteeinstellungen. Vermerk in dessen Workflow follow-up: beim Archivieren `bank_select`-Knoten-Parameter in die Zuordnung aus 1.2 und den Bank-Editor in die Geräteeinstellungen von `retire-mapping-tab` aufnehmen.
- [x] 7.2 Vollständige Suite: `pytest -q`, in `web/` `npm run check`, `npm run test`, `npm run build`, `npm run check:offline`; svelte-autofixer für alle geänderten Svelte-Dateien; `openspec validate retire-mapping-tab --strict` fehlerfrei.
  - 2026-11-29: pytest 1483 passed / 2 skipped; npm check 0; npm test 624; build + check:offline ok; openspec validate --strict ok (INFO: graph-editor archive needs ADDED-only until synced); autofixer ohne Issues (nur `$effect`-Hinweise).
- [x] 7.3 Deploy und Abnahme auf dem Pi (Desktop und Tablet): „Lernen“ an, Taste drücken, Belegung im Panel ändern; unbekannte Midicraft-Note per Klick binden; Reiter „Feedback“ einer Midicraft- und einer ASL-Taste lesen; Taste als Screen-Modus-Taste belegen und in den Standard-Szenarien sehen; Nipple-LED-Farbe im Inspektor ändern und am ASL sehen; „Ohne Gerät“ aufräumen; Listenansicht der Cherry. Ergebnis dokumentieren.
  - **Ergebnis (2026-11-29):** Abnahme durch Betreiber bestätigt; Change zum Archivieren freigegeben.

## Workflow follow-up

- Erst umsetzen, wenn `wiring-graph-editor` archiviert ist (das Delta auf `graph-editor` braucht die Hauptspezifikation).
- Nach bestandener Abnahme archivieren.
