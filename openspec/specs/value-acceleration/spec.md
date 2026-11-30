# value-acceleration Specification

## Purpose

Beschreibt, wie absolute Encoderwerte optional beschleunigt werden: langsame
Drehung bleibt 1:1, schnelle Drehung verstärkt die Wertänderung über einen
virtuellen Wert. Die Beschleunigung ist je Control einschaltbar und wirkt nur
auf Fader-Ziele des Playback-Routers.

## Requirements

### Requirement: Beschleunigung nur auf Opt-in

Ein Playback-Ziel SHALL das optionale Feld `accelerated` tragen. Es MUST nur
bei `kind = "fader"` und nur für ein Control erlaubt sein, dessen Eintrag im
Geräteprofil `kind = "encoder"` hat. Ohne Angabe MUST `accelerated = false`
gelten. Physische Fader, relative Encoder und Controls ohne Playback-Ziel
MUST unverändert bleiben.

#### Scenario: Absoluter Encoder ist eingeschaltet

- **WHEN** ein Control im Profil `kind = "encoder"` hat und sein Fader-Ziel
  `accelerated = true` setzt
- **THEN** wird sein Wert beim Senden an den Executor beschleunigt

#### Scenario: Default ist aus

- **WHEN** ein Fader-Ziel kein `accelerated` angibt
- **THEN** wird der Rohwert unverändert gesendet

#### Scenario: Physischer Fader

- **WHEN** ein Control im Profil `kind = "fader"` hat und sein Playback-Ziel
  `accelerated = true` setzt
- **THEN** lehnt `ma2pi` die Konfiguration mit einer Meldung ab, die Control
  und Feld nennt

#### Scenario: Button-Ziel

- **WHEN** ein Playback-Ziel `kind = "button"` hat und `accelerated` setzt
- **THEN** lehnt `ma2pi` die Konfiguration ab

#### Scenario: Relativer Encoder

- **WHEN** ein relativer Encoder über die bestehende Encoder-Zuordnung
  verarbeitet wird
- **THEN** ändert die Wert-Beschleunigung sein Verhalten nicht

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

### Requirement: Klemmung und unveränderte Werte

Der virtuelle Wert MUST auf 0.0–1.0 begrenzt werden. Eine Differenz von 0 MUST
keinen neuen Wert und keinen Frame erzeugen. Ein Konfigurationswechsel MUST
alle virtuellen Werte verwerfen.

#### Scenario: Klemmung am Bereichsende

- **WHEN** die verstärkte Änderung über 1.0 hinausführt
- **THEN** sendet `ma2pi` höchstens 1.0; weitere positive Änderungen bleiben bei
  1.0, bis die Drehrichtung wechselt

#### Scenario: Unveränderter Rohwert

- **WHEN** ein Ereignis denselben Rohwert wie zuletzt liefert
- **THEN** sendet `ma2pi` keinen weiteren Frame und der virtuelle Wert bleibt
  unverändert

#### Scenario: Konfigurationswechsel

- **WHEN** eine neue Konfiguration angewendet wird
- **THEN** verwirft der Router alle virtuellen Werte und das nächste Ereignis
  setzt den virtuellen Wert wieder auf den Rohwert

### Requirement: Vollständiger Weg bei kräftiger Drehung

Der Multiplikator MUST mindestens 1.0 betragen, sodass eine Drehung über den
vollen Rohbereich `0..127` den vollen virtuellen Bereich `0.0..1.0` abdeckt. Bei
langsamer Rückdrehung auf den Anschlag `0` oder `127` aus einem inneren
virtuellen Wert MUST der Wert stetig mit der Differenz weiterlaufen statt
sprunghaft auf `0.0` oder `1.0` einzurasten.

#### Scenario: Kräftige Drehung nach oben

- **WHEN** der Rohwert in kleinen Schritten schnell von 0 bis 127 steigt
- **THEN** erreicht der gesendete Wert spätestens beim Rohwert 127 den Wert 1.0

#### Scenario: Kräftige Drehung nach unten

- **WHEN** der Rohwert in kleinen Schritten schnell von 127 bis 0 fällt
- **THEN** erreicht der gesendete Wert spätestens beim Rohwert 0 den Wert 0.0

#### Scenario: Kein Sprung bei langsamer Rückdrehung auf Rohwert 0

- **WHEN** der virtuelle Wert durch schnelles Hochdrehen früh `1.0` erreicht hat
  und anschließend langsam bis Rohwert `0` zurückgedreht wird
- **THEN** nähert sich der virtuelle Wert dem Anschlag `0.0` gleichmäßig ohne
  großen Endsprung im letzten Schritt

### Requirement: Ratenfenster

Die Rate MUST die Anzahl der Wertänderungen des Controls innerhalb der letzten
`window` Sekunden einschließlich des aktuellen Ereignisses sein. Unveränderte
Wiederholungen MUST nicht zählen. `window` MUST größer 0 sein; ein Verstoß MUST
die Konfiguration mit Angabe des Feldes ablehnen.

#### Scenario: Nur Änderungen zählen

- **WHEN** ein Control innerhalb von `window` zwei geänderte Werte und mehrere
  unveränderte Wiederholungen sendet
- **THEN** beträgt die Rate 2

#### Scenario: Fenster ist abgelaufen

- **WHEN** die letzte Wertänderung länger als `window` zurückliegt
- **THEN** beträgt die Rate 1 und der Multiplikator 1.0

#### Scenario: Ungültiges Fenster

- **WHEN** `window <= 0` konfiguriert ist
- **THEN** lehnt `ma2pi` die Konfiguration ab und nennt das Feld

### Requirement: Multiplikatorkurve

Die Konfiguration SHALL `[mapping.value_acceleration]` mit `curve`
(`none`, `linear`, `exponential`), `slow_rate`, `fast_rate` und
`max_multiplier` erlauben. Bei `rate <= slow_rate` MUST der Multiplikator 1.0
sein, bei `rate >= fast_rate` MUST er `max_multiplier` sein. `linear` verläuft
geradlinig zwischen den Endpunkten, `exponential` ist `max_multiplier` hoch dem
normierten Fortschritt, `none` ist immer 1.0.

#### Scenario: Lineare Kurve

- **WHEN** `curve = "linear"`, `slow_rate = 2`, `fast_rate = 10` und
  `max_multiplier = 8` gilt und die Rate 6 beträgt
- **THEN** ist der Multiplikator 4.5

#### Scenario: Exponentielle Kurve

- **WHEN** `curve = "exponential"` und dieselben Grenzen gelten und die Rate 6
  beträgt
- **THEN** ist der Multiplikator 8^(4/8), also etwa 2.83

#### Scenario: Keine Beschleunigung

- **WHEN** `curve = "none"` gilt
- **THEN** ist der Multiplikator unabhängig von der Rate 1.0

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

### Requirement: Kein Log-Aufkommen im Normalbetrieb

Die Beschleunigung SHALL Rohwert und virtuellen Wert nur auf Level `DEBUG`
protokollieren. Bei Level `INFO` MUST ein beschleunigter Wert keine Logzeile
erzeugen.

#### Scenario: Beschleunigter Wert bei Level INFO

- **WHEN** ein beschleunigtes Executor-Ziel Werte empfängt und das Log-Level
  `INFO` ist
- **THEN** entsteht keine Zeile mit Roh- oder virtuellem Wert

#### Scenario: Beschleunigter Wert bei Level DEBUG

- **WHEN** das Log-Level `DEBUG` ist
- **THEN** protokolliert der Router je Wert Rohwert und virtuellen Wert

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
