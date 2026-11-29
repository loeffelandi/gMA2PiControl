# Spec Delta

## MODIFIED Requirements

### Requirement: Vorschau von Farben und LED-Noten

Farbfelder MUST die gewählte Farbe als Farbfeld mit Namen zeigen; der
Farbindex MUST nur als Detail (Tooltip) erscheinen. Notenfelder MUST die
belegte LED-Funktion und Konflikte mit anderen Funktionen einschließlich
LED-Knoten der Graphen anzeigen. Die Vorschau MUST ohne Hardwarezugriff
auskommen.

#### Scenario: Farbindex anzeigen

- **WHEN** ein Feld einen Farbindex zwischen 0 und 127 trägt
- **THEN** zeigt die Oberfläche ein Farbfeld und den Palettennamen; liegt der Index nicht in der Palette, nennt sie die Farbe in Worten („Dunkelgrün“), bei Geräten ohne Farbvorschau „eigene Farbe“; der Index steht im Tooltip

#### Scenario: Notenkonflikt mit Graph

- **WHEN** eine Note der festen LED-Funktionen auch von einem LED-Knoten eines Graphen belegt wird
- **THEN** kennzeichnet die Oberfläche den Konflikt und nennt beide Verwender

#### Scenario: Kein Hardwarezugriff

- **WHEN** die Vorschau angezeigt oder ein Farbfeld geändert wird
- **THEN** wird kein LED-Frame an ein Gerät gesendet

## ADDED Requirements

### Requirement: Farbwahl aus der Gerätepalette

Ein Farbfeld SHALL die benannten Farben der Palette des Geräts anbieten, das
das Feld betrifft, jeweils als Farbfeld mit deutschem Namen. Gespeichert MUST
der Index werden, den das Gerät für diese Farbe verwendet. Beim ASL MUST
zusätzlich jede Farbe 0–127 wählbar sein. Ist kein Gerät bekannt, MUST das
Feld eine Indexeingabe anbieten.

#### Scenario: Farbe am ASL wählen

- **WHEN** im Inspektor eines LED-Knotens für das ASL die Farbe „Grün“ gewählt wird
- **THEN** speichert der Knoten den Index, den das ASL-Profil für Grün verwendet, und das Feld zeigt „Grün“

#### Scenario: Eigene Farbe

- **WHEN** ein ASL-Feld den Index 8 trägt, der keiner Palettenfarbe entspricht
- **THEN** zeigt das Feld ein Farbfeld mit dem abgeleiteten Namen „Dunkelgrün“ und behält den Wert, bis eine andere Farbe gewählt wird

#### Scenario: Standardfarben mit Namen

- **WHEN** ein ASL-Feld einen Index trägt, der wie eine Palettenfarbe aussieht (Index 116 wie Orange, 123 wie Rosa) oder einer abgeleiteten Farbe entspricht (121)
- **THEN** zeigt das Feld deren Namen („Orange“, „Rosa“, „Hellorange“) statt „eigene Farbe“

#### Scenario: Midicraft-Palette

- **WHEN** ein LED-Knoten ein Midicraft-Gerät steuert
- **THEN** bietet das Farbfeld genau die 15 Palettenfarben an und keine weiteren Indizes

### Requirement: Helligkeit verständlich

Helligkeitsfelder SHALL beim ASL einen Prozentwert mit Schieberegler zeigen
und bei Geräten mit Stufen (Midicraft) die Auswahl „aus“, „gedimmt“, „hell“.
Gespeichert MUST weiter der Wert 0–127 werden.

#### Scenario: Prozent am ASL

- **WHEN** ein Helligkeitsfeld des ASL auf 50 % gestellt wird
- **THEN** speichert es 64 und zeigt 50 %

#### Scenario: Stufen bei Midicraft

- **WHEN** ein LED-Knoten eines Midicraft-Geräts „gedimmt“ erhält
- **THEN** speichert er einen Wert unter 64 und das Feld zeigt „gedimmt“

### Requirement: LED nach Taste wählen

Notenfelder einer LED SHALL die Tasten des Geräts zur Wahl anbieten, deren
Note eine LED hat, benannt nach Label und Control. Gespeichert MUST die Note
werden. Eine Note ohne passende Taste MUST als „Note n“ erhalten bleiben.

#### Scenario: Nipple-LED wählen

- **WHEN** im LED-Knoten des ASL die LED der Taste `asl_button_3` gewählt wird
- **THEN** speichert der Knoten Note 11 und das Feld zeigt die Taste mit ihrem Label

### Requirement: Geräteauswahl in Feldern

Felder, die ein Gerät nennen, SHALL die konfigurierten Geräte als Auswahl
anbieten; LED-Felder MUST nur Geräte mit LEDs anbieten. Ein optionales
Gerätefeld MUST „automatisch“ bzw. „jedes Gerät“ als Wahl haben.

#### Scenario: LED-Gerät wählen

- **WHEN** im Inspektor eines LED-Knotens das Gerät gewählt wird
- **THEN** stehen nur Geräte mit LEDs zur Wahl und Farb-, Helligkeits- und Notenfeld folgen dem gewählten Gerät
