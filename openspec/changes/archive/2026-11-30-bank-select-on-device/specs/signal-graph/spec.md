# Spec Delta

## ADDED Requirements

### Requirement: Bank-Anzeige im Standard-Graph

Enthält `mapping.bank_select` einen `modifier`, MUST der Standard-Graph je Gerät
aus den `assign`-Zeilen einen Knoten `bank.indicator` mit diesem Gerät
enthalten, dessen Eingang am gehaltenen Zustand des Modifiers liegt. Ohne
`modifier` MUST kein Anzeige-Knoten entstehen.

#### Scenario: Modifier und zwei Geräte

- **WHEN** `bank_select` den Modifier `asl_button_3` und Zeilen für `midicraft-enc` und `midicraft-push` enthält
- **THEN** enthält der Standard-Graph zwei Knoten `bank.indicator`, je einen pro Gerät

#### Scenario: Ohne Modifier

- **WHEN** `bank_select` keinen Modifier hat
- **THEN** enthält der Standard-Graph keinen Knoten `bank.indicator`

#### Scenario: Modifier mit Hardkey
- **WHEN** der Modifier in `mapping.modifiers` einen Hardkey sendet und ein zweites Control (zum Beispiel die Cherry-Taste `target`) denselben Hardkey sendet
- **THEN** folgt `bank_modifier` als `input.hardkey` beiden Controls und beide schalten die Bank und halten die Anzeige
