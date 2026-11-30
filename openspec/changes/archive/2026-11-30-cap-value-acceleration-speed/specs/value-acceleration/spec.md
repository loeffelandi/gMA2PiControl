# Spec Delta

## ADDED Requirements

### Requirement: Höchstgeschwindigkeit des virtuellen Werts

Bei eingeschalteter Beschleunigung MUST der virtuelle Wert pro Sekunde höchstens `max_speed` Faderanteile zurücklegen. Ein Schritt, dessen Rohdifferenz betragsmäßig größer ist, MUST diese Differenz vollständig übernehmen. Verstärkung über diesem Limit MUST verfallen und MUST nach dem Loslassen nicht nachlaufen.

#### Scenario: Schnelle Drehung bleibt unter der Höchstgeschwindigkeit

- **WHEN** ein beschleunigter Encoder vom Rohwert 0 aus viele kleine Schritte so schnell liefert, dass der unverminderte Faktor den Fader mehrfach über den vollen Bereich treiben würde, und die verstrichene Zeit mal `max_speed` kleiner als 1 ist
- **THEN** liegt der gesendete Wert unter 1.0 und der Zuwachs über die ganze Geste ist höchstens `max_speed` mal die verstrichene Zeit

#### Scenario: Weiterdrehen bewegt den Fader weiter

- **WHEN** der virtuelle Wert nach einer schnellen Drehung unter 1.0 liegt und der Rohwert in derselben Richtung weitersteigt
- **THEN** steigt der gesendete Wert weiter, bis er 1.0 erreicht

#### Scenario: Knopf ist schneller als die Höchstgeschwindigkeit

- **WHEN** die Rohdifferenz eines Schritts betragsmäßig größer ist als das, was `max_speed` in der seit dem letzten Schritt verstrichenen Zeit erlaubt
- **THEN** ändert sich der virtuelle Wert um mindestens diese Rohdifferenz

#### Scenario: Kein Nachlaufen

- **WHEN** eine schnelle Drehung aufhört und kein weiteres Wertereignis eintrifft
- **THEN** bleibt der virtuelle Wert auf dem zuletzt gesendeten Stand stehen

#### Scenario: Einzelner Schritt nach einer Pause

- **WHEN** nach einer Pause länger als `window` ein einzelner Rohwertsprung eintrifft
- **THEN** ist die Änderung des virtuellen Werts höchstens das Maximum aus dem Betrag der Rohdifferenz und `max_speed` mal `window`

## MODIFIED Requirements

### Requirement: Virtueller Wert aus Rohwertänderungen

Der Playback-Router SHALL je Gerät, Bank und beschleunigtem Control einen
virtuellen Wert führen. Das erste Wertereignis für dieses Tripel nach Start oder
Konfigurationswechsel MUST ihn auf den Rohwert setzen; jedes weitere Ereignis
desselben Tripels MUST die Differenz zum letzten Rohwert mit dem Multiplikator
verstärken und addieren, soweit die Höchstgeschwindigkeit das zulässt.

#### Scenario: Langsame Drehung bleibt 1:1

- **WHEN** aufeinanderfolgende Werte 0.0, 1/127 und 2/127 mit mehr als
  `window` Abstand eintreffen
- **THEN** sendet `ma2pi` 0.0, 1/127 und 2/127 ohne Verstärkung

#### Scenario: Schnelle Drehung wird verstärkt

- **WHEN** mehrere Wertänderungen innerhalb von `window` eintreffen und die
  Rohgeschwindigkeit unter `max_speed` liegt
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

### Requirement: Validierung der Beschleunigung

`max_multiplier` MUST mindestens 1, `slow_rate` mindestens 1, `fast_rate`
größer als `slow_rate` und `max_speed` größer als 0 sein. Verstöße MUST die
Konfiguration mit Angabe des Feldes ablehnen.

#### Scenario: Ungültige Multiplikatorgrenze

- **WHEN** `max_multiplier < 1` konfiguriert ist
- **THEN** lehnt `ma2pi` die Konfiguration ab und nennt `max_multiplier`

#### Scenario: Ungültige Raten

- **WHEN** `slow_rate < 1` oder `fast_rate <= slow_rate` konfiguriert ist
- **THEN** lehnt `ma2pi` die Konfiguration ab und nennt das fehlerhafte Feld

#### Scenario: Ungültige Höchstgeschwindigkeit

- **WHEN** `max_speed <= 0` konfiguriert ist
- **THEN** lehnt `ma2pi` die Konfiguration ab und nennt `max_speed`

### Requirement: Standardwerte

Ohne eigenen Abschnitt MUST `curve = "linear"`, `window = 0.12`,
`slow_rate = 2`, `fast_rate = 10`, `max_multiplier = 8.0` und
`max_speed = 2.0` gelten. Die Standardwerte MUST auch dann greifen, wenn ein
Control `accelerated = true` setzt, ohne dass `[mapping.value_acceleration]`
existiert.

#### Scenario: Nur das Control ist eingeschaltet

- **WHEN** ein Encoder-Ziel `accelerated = true` setzt und der Abschnitt
  `[mapping.value_acceleration]` fehlt
- **THEN** verwendet `ma2pi` die Standardwerte und beschleunigt das Control

#### Scenario: Abschnitt ohne einzelne Felder

- **WHEN** der Abschnitt nur `max_multiplier = 4` setzt
- **THEN** bleiben `curve`, `window`, `slow_rate`, `fast_rate` und `max_speed`
  auf ihren Standardwerten
