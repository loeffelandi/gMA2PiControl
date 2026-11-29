# Design

## Context

Motivation siehe `proposal.md`. Stand der Oberfläche:

- `MappingPage.svelte` zeigt Geräteliste, Bankwahl, Lernknöpfe, eine Tabelle
  aller Controls mit „Bearbeiten“ (gleicher `AssignmentDialog` wie im
  Geräte-Tab), schreibgeschützte Bank-Einstellungen, die Liste „Einträge ohne
  verbundenes Gerät“ und `ScreenModeSection` mit Auflösung und Beschleunigung.
- `DevicesPage.svelte` zeigt Fläche oder (nur ohne Layout) Tabelle,
  Mehrfachauswahl, `LearnPanel`, `BankSettings`, `ScreenModeSection`
  (Gruppen `mapping.screen_mode`, `mapping.screen_encoders`) und zwei
  `SettingsPanel`: „ASL-LEDs“ (`led.mode`, `led.fine`, `led.nipple`,
  `led.channels`) und „Tasten-LEDs“ (`feedback`, `profile.led_feedback`).
- Die Screen-Encoder-Nummer je Encoder setzt der `AssignmentDialog` schon
  heute (`mapping.screen_encoders.<slot>`); die Encoder-Zuordnung in
  `ScreenModeSection` ist eine zweite Eingabe derselben Werte.
- `mapping.screen_mode.momentary`, `led.fine_control` und
  `led.nipple_control` sind veraltet und werden nicht angeboten (signal-graph,
  „Veraltete Bindungsfelder“). Der Modifier-Abschnitt hat damit keine
  editierbaren Felder mehr, nur Erklärtext.
- `compile_standard()` erzeugt feste Knoten-IDs für die LEDs (`led_mode`,
  `led_fine`, `led_nipple`); sie fehlen, solange keine LED-Ausgabe aktiv ist
  (`led_device()` ist `None`).
- `StandardView.svelte` lädt `GET /api/graph/standard` nur beim Öffnen und
  zeigt einen schreibgeschützten Inspektor.

## Goals / Non-Goals

**Goals:**

- Jedes Einstellungsfeld hat genau einen Ort (config-catalog, „Platzierung
  nach Scope und Szenario“).
- Die Oberfläche kennt keine Liste „welcher Knoten nutzt welches Feld“; die
  Zuordnung kommt vom Daemon.
- Bestehende Bausteine (Feldkomponenten, `SettingsForm`, `AssignmentDialog`,
  Gerätetabelle) werden verschoben, nicht neu geschrieben.

**Non-Goals:**

- Den Standard-Graphen strukturell editierbar machen (dafür gibt es
  „Zum Bearbeiten übernehmen“).
- Felder in übernommenen Graphen mit Konfigurationsfeldern koppeln: Dort sind
  es gewöhnliche Knotenparameter.
- Eine eigene Seite für verwaiste Einträge oder eine Suche über alle Geräte.

## Decisions

### 1. Feldzuordnung kommt aus `compile_standard`

`GET /api/graph/standard` liefert zusätzlich
`settings: { "<knoten-id>": ["led.note", "led.screen_color", …] }`. Die
Zuordnung steht als Konstante neben dem Builder (Knoten-ID → Feldpfade) und
wird nur für Knoten ausgegeben, die der kompilierte Graph enthält.

Ein Test prüft beide Richtungen: Jeder genannte Pfad steht im Katalog und ist
nicht veraltet, und jedes nicht veraltete Feld der Gruppen `led.mode`,
`led.fine` und `led.nipple` taucht bei genau einem Knoten auf. So kann ein
neues LED-Feld nicht stillschweigend ortlos werden.

*Alternative:* Zuordnung im Frontend (`layout.ts`). Verworfen, weil
Knoten-IDs und Parameterherkunft eine Eigenschaft der Kompilierung sind und
`software-device-banks` weitere Knoten (`bank_select`) ergänzt, die dann
ohne Frontend-Änderung mitkommen.

### 2. Katalog-Gruppe `led.output`

`led.enabled` und `led.device` wechseln von `led.mode` in eine neue Gruppe
`led.output`. Damit lässt sich die Platzierung über Gruppen ausdrücken:
`led.output` und `led.channels` bleiben im Geräte-Tab, `led.mode`,
`led.fine`, `led.nipple` gehen in die Standard-Szenarien. Pfade und
Konfigurationsformat ändern sich nicht.

### 3. Inspektor der Standard-Szenarien mit einem Formular

`StandardView` hält ein `SettingsForm` mit dem Draft `standard` über alle
Pfade aus `settings`. Der Inspektor rendert zum gewählten Knoten dessen
Teilmenge mit den vorhandenen Feldkomponenten, darunter „Speichern“ und
„Verwerfen“. Ein Wechsel des Knotens verwirft nichts; ein ungespeicherter
Entwurf meldet sich beim Verlassen des Tabs wie die übrigen Drafts
(`draftIds.wiring` bekommt `standard`).

Nach erfolgreichem Speichern und bei jeder neuen Konfigurationsgeneration lädt
`StandardView` den Graphen neu. Das deckt auch Änderungen aus dem Geräte-Tab
ab (neue Toggle-Taste erscheint als Knoten).

Gates: Sind die Standard-Szenarien aus, zeigt der Inspektor statt der Felder
den Hinweis mit Verweis auf den ersetzenden Graphen (`replacingGraphId`,
`WiringLink`). Ist die LED-Ausgabe aus, fehlen die LED-Knoten; die Ansicht
nennt das und verweist auf die Einstellungen des LED-Geräts.

*Alternative:* eigener Abschnitt „Standard-Szenarien“ neben der Fläche statt
im Inspektor. Verworfen, weil der Benutzer den Bezug Knoten ↔ Wert sehen soll
(Wunsch aus der Abnahme von Teil B).

### 4. Knoten ohne Feld verweisen in den Geräte-Tab

Für `input.control`-Knoten der Standard-Szenarien zeigt der Inspektor
„Kommt aus der Belegung von `<control>`“ und einen Knopf „Im Geräte-Tab
öffnen“, der den Geräte-Tab mit dem Gerät des Controls (aus `DeviceContext`),
bei Bank-Knoten der Bank, und dem Control ausgewählt öffnet; das Panel zeigt
dann direkt dessen Belegung. Das läuft über einen Kontext wie
`provideOpenWiring` (`provideOpenDevices`).

### 5. Geräte-Tab: Fläche oben, Auswahl-Panel unten

Aufbau von oben nach unten: Geräteliste (links, mit „Ohne Gerät“), Kopf mit
Bank, „Fläche / Liste“, „Lernen“ und „Einstellungen“, dann die Fläche, darunter
das Panel der Auswahl. Sonst nichts.

- **Panel statt Dialog:** Der Inhalt von `AssignmentDialog` wird ohne Modal in
  das Panel übernommen (Reiter „Control“). Darüber steht ein Satz aus dem
  gemeinsamen Zuweisungsmodell („Drücken: Executor 5, Taste 1, Page 1 · global,
  geerbt“). Speichern und Verwerfen bleiben explizit; ein Wechsel der Auswahl
  mit ungespeicherten Änderungen fragt nach.
- **Auswahl:** Klick wählt genau ein Control, eine Checkbox am Control (Zeile
  oder Zellenecke) erweitert in Klick-Reihenfolge und geht damit auch auf dem
  Tablet; Shift/Strg-Klick bleibt als Abkürzung. Eine Auswahlleiste zeigt
  Anzahl und Reihenfolge und leert die Auswahl. Rechtsklick (`contextmenu` mit `preventDefault`) und
  langes Drücken auf dem Tablet wählen ebenfalls aus.
- **Gruppeneinstellungen im Reiter „Control“:** Bei Attribut-Encodern
  `mapping.resolution` und `mapping.acceleration`, bei beschleunigten
  Wertencodern `mapping.value_acceleration`, jeweils als eingeklappter Block
  „gilt für alle …“ mit den vorhandenen Feldkomponenten (eigene Drafts).
- **Reiter „Feedback“:** Die Herkunft der LED wird in der Oberfläche aus
  vorhandenen Daten bestimmt: Executor-Ziel plus `feedback.enabled` und
  `led_feedback` des Profils ergibt Executor-Rückmeldung; ein `led.set`-Knoten
  eines aktiven Graphen oder der Standard-Szenarien mit Gerät und Note des
  Controls ergibt „aus der Verdrahtung“ mit Verweis; sonst „keine
  Rückmeldung“. Die Felder aus `feedback` und `profile.led_feedback` stehen
  dort als „gilt für alle Tasten von <Gerät>“ bzw. „für alle Geräte“.
- **Einstellungen am Gerät:** Ein Panel mit `BankSettings` und – nur beim
  LED-Gerät – `led.output` und `led.channels`, mit einem Satz, was die
  LED-Ausgabe schaltet und wo Modus-, Fine- und Nipple-LED eingestellt werden.
- **Ohne Gerät:** Die Liste verwaister Einträge aus `MappingPage` wird eine
  Komponente, die beim Eintrag „Ohne Gerät“ statt der Fläche erscheint;
  `mapping.screen_encoders`-Slots ohne Encoder gehören dazu.
- **Liste:** die bisherige Gerätetabelle mit Herkunft und „in dieser Bank
  nicht gebunden“; eine Zeile anklicken wählt aus wie auf der Fläche.

*Alternative:* Seitenpanel rechts neben der Fläche. Verworfen auf Wunsch des
Benutzers und weil die Fläche breite Geräte (Cherry) dann verkleinern müsste.

### 6. Ein Lernmodus

Der Schalter „Lernen“ startet `POST /api/learn/start` mit `kind: "any"` und
dem gewählten Gerät; nach jedem Ergebnis startet die Oberfläche die nächste
Sitzung, bis der Schalter aus ist, der Tab wechselt oder 15 s nichts kommt.

- Der Lerndienst bekommt die Lernart `any`: Das erste Ereignis entscheidet,
  ob die Sitzung als `key` oder `encoder` weiterläuft (Encoder-Fenster und
  Key-Up-Sperre wie bisher).
- **Bekanntes Control:** auswählen, Animation auf der Fläche, Panel öffnen.
- **Unbekannte Note** (MIDI, keine Bindung in der gewählten Bank): Die Fläche
  zeigt „Note 37 auf Kanal 2 – Feld anklicken“. Der Klick ruft
  `POST /api/device-learn/bind` (`device`, `bank`, `control`, `channel`,
  `note`) auf. Der Daemon prüft Kanal und Eindeutigkeit wie in der Sitzung
  und schreibt über `build_bank_patch`, der die Bankliste des Profils als
  Ganzes ersetzt – deshalb nicht als Patch aus der Oberfläche. Kein Umweg über
  eine geführte Sitzung.
- **Geführter Durchlauf:** bleibt (`/api/device-learn`), erreichbar als
  „Alle ungebundenen der Reihe nach“ im Lernmodus. Die Oberfläche ruft nach
  dem letzten Control selbst `finish` auf; „Speichern“ heißt „Fertig“.
- `LearnPanel` und `LearnStatusBar` gehen in einer Komponente für den
  Lernzustand im Kopf der Fläche auf.

*Alternative:* nur die Oberfläche vereinfachen und `key`/`encoder` per
Auswahl behalten. Verworfen, weil gerade die Vorauswahl der Lernart der
überflüssige Klick ist.

### 7. Navigation

`Page` verliert `mapping`. Eine Adresse `#/mapping` oder ein gespeicherter Tab
`mapping` wird auf `devices` abgebildet. `ScreenModeSection.svelte`,
`MappingPage.svelte` und ihre Tests entfallen; `WiringLink` bleibt.

### 8. Tests und ADR

`ParityMatrix.test.ts` verglich die Patches beider Tabs und entfällt; das
gemeinsame Zuweisungsmodell bleibt durch `assignment.test.ts` abgedeckt.
Neue Tests: Fläche und Liste erzeugen denselben Patch, Inspektor speichert und
lädt neu, Gates, Navigation, `settings` im Backend.

Ein neues ADR („Ein Zuweisungsort, Szenario-Parameter am Knoten“) hält die
Entscheidung fest; ADR-0025 erhält einen Hinweis „teilweise abgelöst“.

## Risks / Trade-offs

- [Benutzer sucht LED-Farben im Geräte-Tab] → Der Reiter „Feedback“ der
  ASL-Tasten und die Geräteeinstellungen nennen den neuen Ort mit Verweis.
- [Herkunft der LED im Reiter „Feedback“ falsch abgeleitet, z. B. bei
  Bank-Ebenen] → Test je Herkunft mit Fixtures; im Zweifel „keine
  Rückmeldung bekannt“ statt einer falschen Aussage.
- [Panel unter der Fläche liegt bei hohen Geräten außerhalb des Bildschirms]
  → Auswahl scrollt das Panel in den sichtbaren Bereich.
- [Ständig neu gestartete Lernsitzungen blockieren andere Lernwege] → Der
  Schalter belegt die eine Sitzung sichtbar; die Verdrahtung zeigt ihn als
  laufend.
- [LED-Werte bei ausgeschalteter LED-Ausgabe nicht bearbeitbar, weil die
  Knoten fehlen] → Hinweis in der Ansicht; ohne Ausgabe haben die Werte keine
  Wirkung. Vorbelegen geht weiter per TOML.
- [Zwei Wege zum Screen-Encoder fallen auf einen zusammen; Slots ohne Encoder
  sind nicht mehr editierbar] → Sie wirken ohnehin nicht und erscheinen in der
  Liste verwaister Einträge zum Entfernen.
- [Abhängigkeit zu `software-device-banks`] → Wer später archiviert, nimmt die
  `bank_select`-Felder in die Zuordnung aus Entscheidung 1 und den Bank-Editor
  in den Geräte-Tab; die Tasks nennen das als Prüfpunkt.
- [Delta auf `graph-editor` setzt das Archiv von `wiring-graph-editor`
  voraus] → Reihenfolge in den Tasks festgelegt.

## Migration Plan

Keine Konfigurationsmigration. Auslieferung mit dem üblichen Deploy
(Build, Offline-Check, `install.sh`, Neustart). Rückweg: vorherigen Stand
ausrollen. Die API-Erweiterung `settings` ist additiv und für ältere
Oberflächen unschädlich.

## Open Questions

- Soll die Wahl Fläche/Liste je Gerät über die Sitzung hinaus gespeichert
  werden (`localStorage`)? Ändert weder Specs noch Aufbau.
