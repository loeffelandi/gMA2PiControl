# Spec Delta

## ADDED Requirements

### Requirement: Parameterherkunft der Standard-Szenarien

`GET /api/graph/standard` SHALL zu jedem Knoten, dessen Parameter aus
katalogisierten Konfigurationsfeldern stammen, die Pfade dieser Felder nennen.
Die Zuordnung MUST beim Kompilieren entstehen und nur Felder nennen, die im
Katalog stehen und nicht veraltet sind. Knoten ohne solche Felder MUST fehlen.

#### Scenario: Nipple-LED

- **WHEN** die Standard-Szenarien mit eingeschalteter LED-Ausgabe abgefragt werden
- **THEN** nennt die Antwort für den Knoten der Nipple-LED Note, Farben und Helligkeiten aus `[led]` und für den Knoten der Modus-LED Note, beide Farben und Helligkeit

#### Scenario: Knoten aus Belegungen

- **WHEN** eine Toggle-Taste oder der momentane Modifier im Standard-Graphen erscheint
- **THEN** nennt die Antwort für diesen Knoten keine Felder, weil er aus einer Belegung und nicht aus einem Einstellungsfeld entsteht

#### Scenario: Veraltete Bindung

- **WHEN** `led.nipple_control` gesetzt ist
- **THEN** erscheint das Feld nicht in der Zuordnung, obwohl es die Eingänge der Nipple-LED bestimmt
