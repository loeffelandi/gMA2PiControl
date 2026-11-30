# Spec Delta

## ADDED Requirements

### Requirement: Mitgelieferte Bank-Umschaltung am Gerät

Die mitgelieferte `config.toml` SHALL `asl_button_3` in `[mapping.modifiers]` mit
`hardkey = "NIPPLE"` führen (nicht in `[mapping.keys]`), `[mapping.bank_select]`
`modifier = "asl_button_3"` setzen und für `midicraft-enc` die Zeilen
U1–U4 → Bank 1–4 sowie `mc_row1_n`, `mc_row2_n` und `mc_row3_n` → Bank n
(n = 1–5) enthalten. Die Konfigurationsprüfung MUST diese Datei annehmen und die
Nipple-LED MUST den Modifier weiter als NIPPLE-Taste erkennen.

#### Scenario: Gültige mitgelieferte Konfiguration

- **WHEN** die mitgelieferte `config.toml` mit `--check-config` geprüft wird
- **THEN** ist sie gültig, und `resolved_bindings` nennt `asl_button_3` als Nipple-Control

#### Scenario: Spaltentaste ohne Modifier

- **WHEN** ohne gehaltenen Modifier `mc_row3_2` gedrückt wird
- **THEN** läuft die Taste wie vor dieser Änderung in Playback-Router und Mapping, und die Bank ändert sich nicht

#### Scenario: Spaltentaste mit Modifier

- **WHEN** der Modifier gehalten und `mc_row2_4` gedrückt wird
- **THEN** ist die aktive Bank von `midicraft-enc` 4, und die Taste erreicht weder Playback-Router noch Mapping

#### Scenario: MA schaltet nicht mehr

- **WHEN** MA gehalten und U2 gedrückt wird
- **THEN** ändert sich die aktive Bank nicht
