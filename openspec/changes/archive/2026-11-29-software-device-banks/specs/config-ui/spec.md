# Spec Delta

## MODIFIED Requirements

### Requirement: Bankauswahl im Editor

Die Gerätefläche SHALL die vom Gerät unterstützten Bänke anzeigen und eine Bank
zum Bearbeiten auswählen lassen. Die Auswahl MUST reiner Editorzustand sein und
weder das Gerät noch die MA-Page schalten. Ohne Software-Bänke MUST die
Oberfläche keine „aktive“ oder „zuletzt erkannte“ Bank anzeigen, da das Gerät
sie nicht meldet; mit Software-Bänken MUST sie die aktive Bank getrennt von der
Editorauswahl anzeigen.

#### Scenario: Bank 3 bearbeiten

- **WHEN** im Editor Bank 3 gewählt wird
- **THEN** zeigt die Fläche die Belegungen der Bank 3 und speichert Änderungen in deren Ebene

#### Scenario: Keine Hardwarewirkung

- **WHEN** im Editor die Bank gewechselt wird
- **THEN** werden weder MIDI-Daten an das Gerät noch ein Page-Befehl an die MA gesendet

#### Scenario: Aktive Bank neben der Editorauswahl

- **WHEN** ein Gerät mit Software-Bänken aktiv auf Bank 2 steht und im Editor Bank 4 gewählt ist
- **THEN** zeigt die Fläche „Bank 2“ als aktive Bank und bearbeitet weiter Bank 4

## ADDED Requirements

### Requirement: Aktive Bank im Live-Status

Der Status-Snapshot und das Bus-Event `bank` SHALL je Gerät mit Software-Bänken
die aktive und die angezeigte Bank liefern. Statusseite und Geräte-Tab MUST
dafür ein Badge „Bank n“ zeigen, und jeder Wechsel MUST einen Eintrag im
Aktivitäts-Log mit Gerät und neuer Bank erzeugen.

#### Scenario: Badge auf der Statusseite

- **WHEN** `midicraft-enc` Software-Bänke nutzt und die aktive Bank 3 ist
- **THEN** zeigt die Statusseite am Gerät ein Badge „Bank 3“

#### Scenario: Wechsel im Event-Stream

- **WHEN** die aktive Bank von 1 auf 2 wechselt
- **THEN** erhalten verbundene Clients ein `bank`-Event und das Badge zeigt ohne Neuladen „Bank 2“

#### Scenario: Gerät ohne Software-Bänke

- **WHEN** ein Gerät `software_banks` nicht nutzt
- **THEN** erscheint für dieses Gerät kein Bank-Badge

### Requirement: Editor für Software-Bänke und Umschaltung

Die kataloggetriebene Oberfläche SHALL `software_banks` und `hardware_bank` in
den Bank-Einstellungen sowie `[mapping.bank_select]` (Modifier und Zeilen aus
Control, Gerät, Bank) bearbeiten lassen. Die Geräteauswahl einer Zeile MUST nur
Geräte mit Software-Bänken anbieten. `refresh_interval_ms` MUST NOT mehr
bearbeitbar sein.

#### Scenario: Zeile anlegen

- **WHEN** der Bediener Modifier `ma`, Control `u1`, Gerät `midicraft-enc` und Bank 1 speichert
- **THEN** enthält die Konfiguration die entsprechende Zeile in `mapping.bank_select.assign`

#### Scenario: Auffrisch-Feld fehlt

- **WHEN** die LED-Feedback-Felder eines Midicraft-Profils angezeigt werden
- **THEN** ist `refresh_interval_ms` nicht bearbeitbar
