# Spec Delta

## MODIFIED Requirements

### Requirement: MSC annehmen

Der Ausgang SHALL grandMA2-Ethernet-MSC als UDP lesen. Default-Port ist
`6005`, der erlaubte Bereich ist 6000 bis 6100. Kaputte Datagramme MUST
verworfen werden, ohne den Daemon zu stören.

#### Scenario: Go kommt an

- **WHEN** der Ausgang an ist und ein gültiges MSC-Go mit Device-ID All (`7F`) ankommt
- **THEN** wird das Go der Übersetzung zugeführt

#### Scenario: Fremdes UDP

- **WHEN** ein Datagramm kein grandMA2-Ethernet-MSC ist
- **THEN** wird es verworfen und der Ausgang läuft weiter

#### Scenario: Portwechsel

- **WHEN** `osc.out.port` geändert wird, während der Ausgang an ist
- **THEN** lauscht er danach nur noch auf dem neuen Port

## ADDED Requirements

### Requirement: MSC-Adresse des Pi

`osc.out.device` SHALL von 0 bis 111 reichen, Default 0. `osc.out.group`
SHALL von 1 bis 15 reichen, Default 1. Der Ausgang SHALL ein Datagramm
annehmen, wenn die Device-ID All (`7F`), die konfigurierte Device-ID oder
die Group-ID ist. Group 1 ist `70`, Group 15 ist `7E`. Jede andere
Device-ID MUST verworfen werden, und der Ausgang läuft weiter. Fehlende
Schlüssel gelten als die Defaults. Ein Wert außerhalb MUST die Validierung
mit Feldpfad ablehnen.

#### Scenario: Eigenes Device

- **WHEN** `device` `5` ist und ein MSC-Go mit Device-ID `05` ankommt
- **THEN** wird das Go der Übersetzung zugeführt

#### Scenario: Eigene Group

- **WHEN** `group` `2` ist und ein MSC-Go mit Device-ID `71` ankommt
- **THEN** wird das Go der Übersetzung zugeführt

#### Scenario: All bleibt gültig

- **WHEN** `device` `5` ist und ein MSC-Go mit Device-ID `7F` ankommt
- **THEN** wird das Go der Übersetzung zugeführt

#### Scenario: Fremdes Device

- **WHEN** `device` `0` und `group` `1` gelten und ein MSC-Go mit Device-ID `05` ankommt
- **THEN** entsteht kein OSC und der Ausgang läuft weiter

#### Scenario: Device zu groß

- **WHEN** `osc.out.device` `112` ist
- **THEN** lehnt die Validierung mit Pfad `osc.out.device` ab

#### Scenario: Group null

- **WHEN** `osc.out.group` `0` ist
- **THEN** lehnt die Validierung mit Pfad `osc.out.group` ab
