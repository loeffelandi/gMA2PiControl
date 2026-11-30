# Spec Delta

## ADDED Requirements

### Requirement: OSC-Tab

Die Oberfläche SHALL einen Tab „OSC“ (`#/osc`) anbieten: Schalter `enabled`,
Lausch-Port, Schalter `msc.enabled`, MSC-Host und -Port, MSC-Art `cue` oder
`exec_page`, eine Auswahl QLab, Cue-Nummer oder beides, `allow_commands` und
nur Befehlszeilen. Ein festes Executor/Seite-Feld MUST NOT abgefragt werden.
Der Tab MUST NOT im Einstellungskatalog erscheinen. Speichern MUST über die
Konfigurations-API laufen.

#### Scenario: Tab sichtbar

- **WHEN** der Tab „OSC“ geöffnet wird
- **THEN** erscheint die OSC-Seite mit Schalter, Port, MSC-Ziel, Protokollen und Befehlszeilen

#### Scenario: Nicht im Katalog

- **WHEN** die Einstellungsseite den Feldkatalog lädt
- **THEN** enthält der Katalog keine Felder unter dem Pfad `osc.*`

#### Scenario: Protokoll speichern

- **WHEN** QLab gespeichert wird
- **THEN** enthält die geladene Konfiguration `protocols` mit `qlab`, ohne Executor, ohne Seite und ohne eine Zeile pro QLab-Befehl

#### Scenario: Befehlsschalter Hinweis

- **WHEN** eine Befehlszeile eingetragen ist und `allow_commands` aus ist
- **THEN** weist die Oberfläche darauf hin, dass die Zeile so abgelehnt wird
