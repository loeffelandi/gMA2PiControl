# Spec Delta

## ADDED Requirements

### Requirement: Bank-Anzeige solange der Modifier gehalten wird

Hält ein Knoten `bank.indicator` die Anzeige eines Geräts mit Software-Bänken und
aktivem Feedback, SHALL `ma2pi` die LEDs der Layout-Spalte der aktiven Bank in
`bank_indicator_color` ohne Ablauf zeigen und die übrigen Feedback-LEDs
ausschalten. Wechselt die aktive Bank währenddessen, MUST die Anzeige auf die
neue Spalte wandern, ohne dass `bank_indicator_ms` einen Ablauf startet. Mit dem
Ende des Haltens MUST jede LED ihren aktuellen Executor-Zustand zeigen.

#### Scenario: Spalte bleibt sichtbar

- **WHEN** der Modifier gehalten wird, ohne dass die Bank wechselt, und 10 Sekunden vergehen
- **THEN** leuchtet die Spalte der aktiven Bank nach 10 Sekunden weiter

#### Scenario: Wechsel bei gehaltenem Modifier

- **WHEN** der Modifier gehalten wird, Bank 1 aktiv ist und eine Taste der Spalte 3 gedrückt wird
- **THEN** ist die aktive Bank 3, und die Anzeige springt von Spalte 1 auf Spalte 3 ohne Ablauf

#### Scenario: Loslassen

- **WHEN** der Modifier losgelassen wird
- **THEN** zeigen die LEDs wieder den Executor-Zustand der aktiven Bank

#### Scenario: Wechsel ohne Modifier

- **WHEN** die Bank per Web-UI auf 2 wechselt und kein Knoten die Anzeige hält
- **THEN** leuchtet die Spalte 2 für `bank_indicator_ms` und endet dann

#### Scenario: Anzeige aus

- **WHEN** `bank_indicator_ms = 0` ist und der Modifier gehalten wird
- **THEN** erscheint keine Bank-Anzeige

### Requirement: Grenzen der gehaltenen Anzeige

LEDs, die `[led]` oder ein LED-Knoten im Graph belegt, MUST bei der gehaltenen
Anzeige unberührt bleiben. `bank_indicator_ms = 0` MUST auch die gehaltene
Anzeige abschalten. Halten mehrere Knoten dasselbe Gerät, MUST die Anzeige bis
zum Ende des letzten Haltens bleiben.

#### Scenario: Graph-LED bleibt

- **WHEN** ein LED-Knoten eine Note des ENC belegt und der Modifier gehalten wird
- **THEN** behält diese LED den Zustand des Graphen

#### Scenario: Zwei Halter

- **WHEN** zwei Knoten dasselbe Gerät halten und einer loslässt
- **THEN** bleibt die Anzeige, bis auch der zweite loslässt
