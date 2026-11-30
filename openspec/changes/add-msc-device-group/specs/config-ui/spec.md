# Spec Delta

## ADDED Requirements

### Requirement: MSC-Adresse im Tab

Die OSC-Seite SHALL im MSC-Bereich des Eingangs Senden an (`all`, `device`,
`group`), Device und Group zeigen und im MSC-Bereich des Ausgangs Device
und Group. Speichern MUST über die Konfigurations-API laufen. Ein Hinweis
MUST sagen, dass All angenommen wird und eine andere Device-ID verworfen
wird.

#### Scenario: Adresse zur Konsole speichern

- **WHEN** im Eingang Senden an `device`, Device `5` und Group `2` gespeichert werden
- **THEN** enthält `osc.msc` diese drei Werte

#### Scenario: Adresse des Pi speichern

- **WHEN** im Ausgang Device `2` und Group `3` gespeichert werden
- **THEN** enthält `osc.out` Device `2` und Group `3`

#### Scenario: Hinweis zur Device-ID

- **WHEN** der MSC-Bereich des Ausgangs geöffnet wird
- **THEN** nennt der Hinweis, dass All angenommen und eine fremde Device-ID verworfen wird
