# Spec Delta

## ADDED Requirements

### Requirement: Schlüssel der Software-Bänke

`[mapping.device_banks.<device>]` SHALL `software_banks` (Bool, Default
`false`) und `hardware_bank` (Banknummer, Default erste Bank des Profils)
akzeptieren. `software_banks = true` MUST ein Profil mit mindestens zwei Bänken
verlangen; `hardware_bank` MUST im Profil existieren. Verstöße MUST mit Gerät
und Feld abgelehnt werden.

#### Scenario: Gültige Software-Bänke

- **WHEN** das ENC-Profil 16 Bänke hat und `software_banks = true`, `hardware_bank = 1` gesetzt sind
- **THEN** ist die Konfiguration gültig

#### Scenario: Profil ohne Bänke

- **WHEN** `software_banks = true` für ein Gerät gesetzt ist, dessen Profil keine Bänke definiert
- **THEN** lehnt `--check-config` ab und nennt `software_banks`

#### Scenario: hardware_bank außerhalb des Profils

- **WHEN** `hardware_bank = 5` gesetzt ist und das Profil nur die Bänke 1–4 definiert
- **THEN** lehnt `--check-config` ab und nennt `hardware_bank`

### Requirement: Schlüssel der Bank-Umschaltung

`[mapping.bank_select]` SHALL `modifier` (Control aus `[mapping.modifiers]`
oder leer, Default leer) und `assign` (Array of Tables mit `control`, `device`,
`bank`) akzeptieren. Die Prüfung MUST unbekannte Controls und Modifier, Geräte
ohne `software_banks`, Bänke außerhalb des Profils, doppelte
`(control, device)`-Zeilen und einen Modifier, der zugleich als `control`
vorkommt, mit Feldpfad ablehnen.

#### Scenario: Gültige Umschaltung

- **WHEN** `modifier = "ma"` und vier Zeilen `u1`–`u4` → `midicraft-enc` Bank 1–4 gesetzt sind
- **THEN** ist die Konfiguration gültig

#### Scenario: Gerät ohne Software-Bänke

- **WHEN** eine Zeile ein Gerät ohne `software_banks = true` nennt
- **THEN** lehnt `--check-config` ab und nennt `mapping.bank_select.assign[<i>].device`

#### Scenario: Doppelte Zeile

- **WHEN** zwei Zeilen `u1` → `midicraft-enc` enthalten
- **THEN** lehnt `--check-config` ab und nennt beide Zeilen

### Requirement: Schlüssel der Bank-Anzeige

`[feedback]` SHALL `bank_indicator_ms` (ganze Zahl 0–10000, Default 2000) und
`bank_indicator_color` (Palettenname, Default `magenta`) akzeptieren. Werte
außerhalb des Bereichs und unbekannte Farbnamen MUST mit Feldpfad abgelehnt
werden.

#### Scenario: Ungültige Farbe

- **WHEN** `bank_indicator_color = "foo"` gesetzt ist
- **THEN** lehnt `--check-config` ab und nennt `feedback.bank_indicator_color`

#### Scenario: Ungültige Dauer

- **WHEN** `bank_indicator_ms = 20000` gesetzt ist
- **THEN** lehnt `--check-config` ab und nennt `feedback.bank_indicator_ms`

### Requirement: Veraltetes refresh_interval_ms

`[profiles.<id>.led_feedback] refresh_interval_ms` SHALL weiter gelesen und
auf seinen bisherigen Bereich geprüft, aber nicht mehr angewendet werden. Beim
Laden MUST `ma2pi` je Profil höchstens eine Warnung protokollieren. Der Katalog
MUST das Feld als veraltet kennzeichnen, und beim nächsten Speichern des
Profils MUST es entfallen.

#### Scenario: Alte Konfiguration auf dem Pi

- **WHEN** ein Profil `refresh_interval_ms = 1500` enthält
- **THEN** startet der Daemon, protokolliert eine Warnung und sendet keine Auffrisch-Frames

#### Scenario: Speichern entfernt den Schlüssel

- **WHEN** das Profil über die Oberfläche gespeichert wird
- **THEN** enthält die geschriebene Datei `refresh_interval_ms` nicht mehr
