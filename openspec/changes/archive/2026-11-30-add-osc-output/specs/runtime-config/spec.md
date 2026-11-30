# Spec Delta

## ADDED Requirements

### Requirement: Abschnitt osc.out

Die Konfiguration SHALL `[osc.out]` akzeptieren: `enabled` (Default
`false`), `port` (Default `6005`, nur 6000–6100), `mode` (`cue` oder
`exec_page`), `protocols` aus `qlab` und `cue`, `[[osc.out.targets]]` mit
`host` und `port` (1–65535, Broadcast-Host erlaubt) und
`[[osc.out.messages]]` mit `executor` (`Seite.Executor`, etwa `11.2`) und
`address` (beginnt mit `/`). Unbekannte Schlüssel und ein doppelter
Executor MUST abgelehnt werden.

#### Scenario: Defaults

- **WHEN** `[osc.out]` fehlt
- **THEN** gilt `enabled = false`, Port `6005`, `mode = cue` und keine Ziele

#### Scenario: Lauschport ungültig

- **WHEN** `osc.out.port = 53000` gesetzt wird
- **THEN** lehnt die Validierung mit Pfad `osc.out.port` ab

#### Scenario: Broadcast-Ziel gültig

- **WHEN** ein Ziel `host = 255.255.255.255` und `port = 53000` gesetzt wird
- **THEN** ist die Konfiguration gültig

#### Scenario: Adresse ohne Schrägstrich

- **WHEN** eine freie Adresse nicht mit `/` beginnt
- **THEN** lehnt die Validierung ab

#### Scenario: Unbekannter Schlüssel

- **WHEN** unter `[osc.out]` ein unbekannter Schlüssel steht
- **THEN** lehnt die Validierung ab

### Requirement: Ausgang folgt dem Apply

Nach einem Apply SHALL der Ausgang ohne Neustart lauschen, schweigen oder die
neuen Ziele und freien Adressen verwenden.

#### Scenario: Zur Laufzeit eingeschaltet

- **WHEN** der Daemon mit ausgeschaltetem Ausgang läuft und ein Apply ihn einschaltet
- **THEN** lauscht er auf dem konfigurierten Port, ohne dass der Dienst neu startet

#### Scenario: Ziel nach Apply

- **WHEN** ein Apply die Zielliste ändert
- **THEN** verwendet die nächste Übersetzung nur noch die neue Liste
