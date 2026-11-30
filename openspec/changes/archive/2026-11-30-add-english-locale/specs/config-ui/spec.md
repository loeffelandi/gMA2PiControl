# Spec Delta

## MODIFIED Requirements

### Requirement: Vorschau von Farben und LED-Noten

Farbfelder MUST die gewählte Farbe als Farbfeld mit Namen in der aktiven
Sprache zeigen; der Farbindex MUST nur als Detail (Tooltip) erscheinen.
Notenfelder MUST die belegte LED-Funktion und Konflikte mit anderen Funktionen
einschließlich LED-Knoten der Graphen anzeigen. Die Vorschau MUST ohne
Hardwarezugriff auskommen.

#### Scenario: Farbindex anzeigen

- **WHEN** ein Feld einen Farbindex zwischen 0 und 127 trägt und die Sprache Deutsch ist
- **THEN** zeigt die Oberfläche ein Farbfeld und den Palettennamen; liegt der Index nicht in der Palette, nennt sie die Farbe in Worten („Dunkelgrün“), bei Geräten ohne Farbvorschau „eigene Farbe“; der Index steht im Tooltip

#### Scenario: Farbindex auf Englisch

- **WHEN** ein ASL-Feld den Index 8 trägt, der keiner Palettenfarbe entspricht, und die Sprache Englisch ist
- **THEN** zeigt das Feld „Dark green“ und der Index steht im Tooltip

#### Scenario: Keine Farbvorschau auf Englisch

- **WHEN** ein Gerät ohne Farbvorschau einen Farbindex zeigt und die Sprache Englisch ist
- **THEN** nennt das Feld „custom color“ und der Index steht im Tooltip

#### Scenario: Notenkonflikt mit Graph

- **WHEN** eine Note der festen LED-Funktionen auch von einem LED-Knoten eines Graphen belegt wird
- **THEN** kennzeichnet die Oberfläche den Konflikt und nennt beide Verwender

#### Scenario: Kein Hardwarezugriff

- **WHEN** die Vorschau angezeigt oder ein Farbfeld geändert wird
- **THEN** wird kein LED-Frame an ein Gerät gesendet

### Requirement: Farbwahl aus der Gerätepalette

Ein Farbfeld SHALL die benannten Farben der Palette des Geräts anbieten, das
das Feld betrifft, jeweils als Farbfeld mit Namen in der aktiven Sprache.
Gespeichert MUST der Index werden, den das Gerät für diese Farbe verwendet.
Beim ASL MUST zusätzlich jede Farbe 0–127 wählbar sein. Ist kein Gerät bekannt,
MUST das Feld eine Indexeingabe anbieten.

#### Scenario: Farbe am ASL wählen

- **WHEN** im Inspektor eines LED-Knotens für das ASL bei deutscher Oberfläche die Farbe „Grün“ gewählt wird
- **THEN** speichert der Knoten den Index, den das ASL-Profil für Grün verwendet, und das Feld zeigt „Grün“

#### Scenario: Dieselbe Farbe auf Englisch

- **WHEN** dieselbe Farbe bei englischer Oberfläche gewählt wird
- **THEN** zeigt das Feld „Green“ und speichert denselben Index

#### Scenario: Eigene Farbe

- **WHEN** ein ASL-Feld den Index 8 trägt, der keiner Palettenfarbe entspricht, und die Sprache Deutsch ist
- **THEN** zeigt das Feld ein Farbfeld mit dem abgeleiteten Namen „Dunkelgrün“ und behält den Wert, bis eine andere Farbe gewählt wird

#### Scenario: Standardfarben mit Namen

- **WHEN** ein ASL-Feld einen Index trägt, der wie eine Palettenfarbe aussieht (Index 116 wie Orange, 123 wie Rosa) oder einer abgeleiteten Farbe entspricht (121), und die Sprache Deutsch ist
- **THEN** zeigt das Feld deren Namen („Orange“, „Rosa“, „Hellorange“) statt „eigene Farbe“

#### Scenario: Dieselben Standardfarben auf Englisch

- **WHEN** dieselben Indizes 116, 123 und 121 bei englischer Oberfläche angezeigt werden
- **THEN** zeigt das Feld „Orange“, „Pink“ und „Light orange“ statt „custom color“

#### Scenario: Midicraft-Palette

- **WHEN** ein LED-Knoten ein Midicraft-Gerät steuert
- **THEN** bietet das Farbfeld genau die 15 Palettenfarben an und keine weiteren Indizes

### Requirement: Helligkeit verständlich

Helligkeitsfelder SHALL beim ASL einen Prozentwert mit Schieberegler zeigen
und bei Geräten mit Stufen (Midicraft) die Auswahl in der aktiven Sprache:
Deutsch „aus“, „gedimmt“, „hell“, Englisch „off“, „dimmed“, „bright“.
Gespeichert MUST weiter der Wert 0–127 werden.

#### Scenario: Prozent am ASL

- **WHEN** ein Helligkeitsfeld des ASL auf 50 % gestellt wird
- **THEN** speichert es 64 und zeigt 50 %

#### Scenario: Stufen bei Midicraft

- **WHEN** ein LED-Knoten eines Midicraft-Geräts auf Deutsch „gedimmt“ erhält
- **THEN** speichert er einen Wert unter 64 und das Feld zeigt „gedimmt“

#### Scenario: Dieselbe Stufe auf Englisch

- **WHEN** dieselbe Stufe bei englischer Oberfläche angezeigt wird
- **THEN** zeigt das Feld „dimmed“ und der gespeicherte Wert bleibt unter 64
