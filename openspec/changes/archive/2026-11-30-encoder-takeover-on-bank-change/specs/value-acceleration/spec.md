# Spec Delta

## MODIFIED Requirements

### Requirement: Virtueller Wert aus Rohwertänderungen

Der Playback-Router SHALL je Gerät, Bank und beschleunigtem Control einen
virtuellen Wert führen. Das erste Wertereignis für dieses Tripel nach Start oder
Konfigurationswechsel MUST ihn auf den Rohwert setzen; jedes weitere Ereignis
desselben Tripels MUST die Differenz zum letzten Rohwert mit dem Multiplikator
verstärken und addieren.

#### Scenario: Langsame Drehung bleibt 1:1

- **WHEN** aufeinanderfolgende Werte 0.0, 1/127 und 2/127 mit mehr als
  `window` Abstand eintreffen
- **THEN** sendet `ma2pi` 0.0, 1/127 und 2/127 ohne Verstärkung

#### Scenario: Schnelle Drehung wird verstärkt

- **WHEN** mehrere Wertänderungen innerhalb von `window` eintreffen
- **THEN** ist die Änderung des gesendeten Werts größer als die Rohwertänderung

#### Scenario: Erster Wert nach dem Start

- **WHEN** das erste Wertereignis den Rohwert 0.4 liefert
- **THEN** sendet `ma2pi` 0.4 und verwendet ihn als Ausgangspunkt

#### Scenario: Kurze schnelle Bewegung

- **WHEN** der Rohwert nur um wenige Schritte steigt und die Drehung dann stoppt
- **THEN** bleibt der virtuelle Wert auf dem verstärkten Zwischenwert stehen und
  wird nicht zurückgesetzt

#### Scenario: Getrennter Zustand je Gerät und Bank

- **WHEN** dasselbe logische Control auf einer anderen Bank oder einem zweiten
  Gerät bewegt wird
- **THEN** beeinflusst der letzte Rohwert der ersten Bank den neuen Wert nicht

## ADDED Requirements

### Requirement: Bankwechsel setzt den virtuellen Wert aus der Web-Remote

Ein Wechsel der aktiven Bank SHALL den virtuellen Wert eines beschleunigten
Encoders auf den Faderwert setzen, den die Web-Remote für sein Executor-Ziel
meldet, und den letzten Rohwert auf die aktuelle Rohposition. Dabei MUST kein
Wert gesendet werden. Kurve, Fenster und Multiplikator MUST unverändert bleiben.

#### Scenario: Übernommener Wert

- **WHEN** die aktive Bank wechselt, die Web-Remote für das Ziel `fader.v` 0.35
  meldet und der Rohwert 0.9 ist
- **THEN** wird der virtuelle Wert 0.35, 0.9 der letzte Rohwert, und es entsteht
  kein gesendeter Wert

#### Scenario: Drehverhalten nach der Übernahme

- **WHEN** nach dieser Übernahme mehrere Rohänderungen innerhalb von `window`
  eintreffen
- **THEN** ist die Änderung größer als die Rohdifferenz und startet bei 0.35
