# Spec Delta

## MODIFIED Requirements

### Requirement: MSC-Paketformat

Jedes MSC-Paket SHALL mit den 12 Bytes `47 4D 41 00 4D 53 43 00` beginnen,
danach die Gesamtlänge als UInt32 Little-Endian (einschließlich Header) und
danach das MSC-SysEx `F0 7F … F7`. Die Device-ID folgt `osc.msc.send`.
Command Format MUST `7F` (All) sein. Bei Executor-Zielen MUST die Form
Exec.Page gelten: Cue, Null-Byte, Executor, Punkt `2E`, Page. Cue-Nummern
MUST mit drei Nachkommastellen übertragen werden.

#### Scenario: Go Cue 35 Default-Executor

- **WHEN** ein MSC-Go auf Cue `35` ohne Executor gebaut wird und `send` `all` ist
- **THEN** ist das Paket `47 4D 41 00 4D 53 43 00 19 00 00 00 F0 7F 7F 02 7F 01 33 35 2E 30 30 30 F7` (Länge = Header + SysEx; das Handbuch nennt fälschlich `18` statt `19`)

#### Scenario: Fire Makro 1

- **WHEN** ein MSC-Fire auf Makro `1` gebaut wird und `send` `all` ist
- **THEN** ist das Paket `47 4D 41 00 4D 53 43 00 14 00 00 00 F0 7F 7F 02 7F 07 01 F7` (Länge korrekt `14`; Handbuch nennt fälschlich `13`)

#### Scenario: Go Cue 37.2 Executor 5 Page 1

- **WHEN** ein MSC-Go auf Cue `37.2`, Executor `5`, Page `1` gebaut wird
- **THEN** enthält das SysEx die Daten `33 37 2E 32 30 30 00 35 2E 31` nach dem Command-Byte

#### Scenario: Cue mit drei Nachkommastellen

- **WHEN** Cue `21.5` in ein MSC-Paket eingeht
- **THEN** wird die Cue-Zeichenkette als `21.500` übertragen

#### Scenario: Senden an ein Device

- **WHEN** `send` `device` ist, `device` `5` ist und ein MSC-Go ohne Executor gebaut wird
- **THEN** ist die Device-ID im SysEx `05` und das Command Format bleibt `7F`

#### Scenario: Senden an eine Group

- **WHEN** `send` `group` ist, `group` `1` ist und ein MSC-Go gebaut wird
- **THEN** ist die Device-ID im SysEx `70`

#### Scenario: Letzte Group

- **WHEN** `send` `group` ist und `group` `15` ist
- **THEN** ist die Device-ID im SysEx `7E`

## ADDED Requirements

### Requirement: MSC-Adresse zur Konsole

`osc.msc.send` SHALL `all`, `device` oder `group` sein, Default `all`.
`device` SHALL von 0 bis 111 reichen, Default 0. `group` SHALL von 1 bis
15 reichen, Default 1. Fehlende Schlüssel gelten als diese Defaults. Ein
Wert außerhalb oder ein anderer `send`-Wert MUST die Validierung mit
Feldpfad ablehnen.

#### Scenario: Fehlende Adresse

- **WHEN** `send`, `device` und `group` fehlen und ein MSC-Paket gebaut wird
- **THEN** ist die Device-ID `7F`

#### Scenario: Device zu groß

- **WHEN** `osc.msc.device` `112` ist
- **THEN** lehnt die Validierung mit Pfad `osc.msc.device` ab

#### Scenario: Group null

- **WHEN** `osc.msc.group` `0` ist
- **THEN** lehnt die Validierung mit Pfad `osc.msc.group` ab

#### Scenario: Unbekanntes Senden

- **WHEN** `osc.msc.send` `broadcast` ist
- **THEN** lehnt die Validierung mit Pfad `osc.msc.send` ab
