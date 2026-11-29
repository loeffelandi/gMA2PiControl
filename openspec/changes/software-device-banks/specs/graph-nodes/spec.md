# Spec Delta

## ADDED Requirements

### Requirement: Bank-Eingang

Der Knoten „Bank“ (`input.bank`) SHALL die aktive Bank eines Geräts liefern:
`bank` (number) und `changed` (pulse bei jedem Wechsel). Parameter ist das
Gerät. Nutzt das Gerät keine Software-Bänke oder ist es unbekannt, MUST `bank`
0 sein und die Konfiguration gültig bleiben. Nach Start und Tausch MUST `bank`
sofort den aktuellen Wert tragen, ohne `changed`-Impuls.

#### Scenario: Aktive Bank lesen

- **WHEN** `midicraft-enc` Software-Bänke nutzt und die aktive Bank 2 ist
- **THEN** liefert `bank` den Wert 2

#### Scenario: Wechsel erzeugt Impuls

- **WHEN** die aktive Bank von 2 auf 3 wechselt
- **THEN** liefert `changed` einen Impuls und `bank` wird 3

#### Scenario: Kein Impuls beim Start

- **WHEN** der Daemon startet oder die Konfiguration getauscht wird, während die aktive Bank 2 ist
- **THEN** ist `bank` 2 und `changed` liefert keinen Impuls

#### Scenario: Gerät ohne Software-Bänke

- **WHEN** das genannte Gerät `software_banks` nicht nutzt
- **THEN** bleibt `bank` 0 und die Validierung schlägt nicht fehl

### Requirement: Bank wählen

Der Knoten „Bank wählen“ (`bank.select`) SHALL bei einem Impuls am Eingang `in`
die aktive Bank des eingestellten Geräts auf die eingestellte Bank setzen.
Parameter sind Gerät und Bank; ungültige Werte MUST die Validierung mit Pfad
ablehnen. Der Knoten MUST der Wirkungsbremse unterliegen und nach Start und
Tausch nicht auslösen. Ein Impuls auf die bereits aktive Bank MUST wirkungslos
bleiben.

#### Scenario: Bank per Impuls setzen

- **WHEN** ein Knoten mit Gerät `midicraft-enc` und Bank 2 einen Impuls erhält
- **THEN** ist die aktive Bank von `midicraft-enc` 2

#### Scenario: Gleiche Bank

- **WHEN** die aktive Bank bereits 2 ist und der Knoten mit Bank 2 einen Impuls erhält
- **THEN** ändert sich nichts und es erscheint keine Bank-Anzeige

#### Scenario: Gerät ohne Software-Bänke

- **WHEN** der Knoten ein Gerät ohne `software_banks = true` nennt
- **THEN** lehnt die Validierung den Parameter `device` ab

#### Scenario: Bank außerhalb des Profils

- **WHEN** der Knoten Bank 17 oder eine im Profil nicht definierte Bank nennt
- **THEN** lehnt die Validierung den Parameter `bank` ab
