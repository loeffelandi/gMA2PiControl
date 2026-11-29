# Spec Delta

## ADDED Requirements

### Requirement: Moduszustände im Live-Status

Der Live-Status SHALL festen Screen-Modus, gehaltenen momentanen Modifier und
effektiven Modus getrennt anzeigen und den LED-Zustand aus dem effektiven Modus
ableiten: grün im Screen-Modus, rot im Attribut-Modus. Die Werte stammen aus
den Status-Signalen der aktiven Graphen.

#### Scenario: Momentaner Modus sichtbar

- **WHEN** der momentane Screen-Modifier gehalten wird, ohne den festen Modus zu ändern
- **THEN** zeigt die Oberfläche innerhalb einer Sekunde den effektiven Screen-Modus und nach dem Loslassen wieder den festen Modus

#### Scenario: Fester Modus sichtbar

- **WHEN** die Screen-Modus-Taste am Gerät gedrückt wird
- **THEN** zeigt die Oberfläche innerhalb einer Sekunde den neuen festen und effektiven Modus mit passendem LED-Zustand

### Requirement: Kataloggetriebene Einstellungsabschnitte

Die Oberfläche SHALL Einstellungsabschnitte aus dem Konfigurationskatalog
rendern. Ein katalogisiertes Feld MUST ohne seitenspezifischen Formularcode
erscheinen und Eingaben, Wertebereich, Auswahlwerte, Default, Hilfe und
erweiterte Felder aus dem Katalogeintrag übernehmen. Alle Abschnitte MUST
dieselben Feldkomponenten nutzen.

#### Scenario: Neues Feld ohne Oberflächenänderung

- **WHEN** das Backend ein neues katalogisiertes Feld derselben Gruppe ausliefert
- **THEN** erscheint es im zugehörigen Abschnitt und lässt sich speichern

#### Scenario: Unbekannter Feldtyp

- **WHEN** die Oberfläche einen katalogisierten Typ nicht kennt
- **THEN** zeigt sie das Feld schreibgeschützt mit Hinweis, statt es zu verbergen oder falsch zu speichern

### Requirement: Feldzustand, Validierung und Speichern

Ein Abschnitt SHALL geladene Werte, geänderte Werte und Speicherstatus
unterscheiden. Validierungsfehler MUST am betroffenen Feld erscheinen und die
bisherige Konfiguration MUST aktiv bleiben. Das Speichern MUST über den
bestehenden Konfigurationspfad mit Generation erfolgen; ein veralteter Entwurf
MUST als Konflikt behandelt werden.

#### Scenario: Feldbezogener Fehler

- **WHEN** das Backend einen ungültigen Farbindex oder eine unbekannte Control-Referenz ablehnt
- **THEN** erscheint die Meldung am Feld und die vorherige Konfiguration bleibt aktiv

#### Scenario: Veralteter Entwurf

- **WHEN** die Konfiguration zwischen Laden und Speichern an anderer Stelle geändert wurde
- **THEN** meldet das Speichern den Konflikt, ohne die neuere Konfiguration zu überschreiben

### Requirement: Vorschau von Farben und LED-Noten

Farbfelder MUST ihren Farbindex zusammen mit der aufgelösten Bezeichnung als
Vorschau zeigen. Notenfelder MUST die belegte LED-Funktion und Konflikte mit
anderen Funktionen einschließlich LED-Knoten der Graphen anzeigen. Die
Vorschau MUST ohne Hardwarezugriff auskommen.

#### Scenario: Farbindex anzeigen

- **WHEN** ein Feld einen Farbindex zwischen 0 und 127 trägt
- **THEN** zeigt die Oberfläche den Index, die Palettenbezeichnung sofern vorhanden und ein Farbfeld

#### Scenario: Notenkonflikt mit Graph

- **WHEN** eine Note der festen LED-Funktionen auch von einem LED-Knoten eines Graphen belegt wird
- **THEN** kennzeichnet die Oberfläche den Konflikt und nennt beide Verwender

#### Scenario: Kein Hardwarezugriff

- **WHEN** die Vorschau angezeigt oder ein Farbfeld geändert wird
- **THEN** wird kein LED-Frame an ein Gerät gesendet

### Requirement: Einfache Ansicht der Standard-Szenarien

Der Geräte-Tab SHALL die LED-Werte (Modus, Fine, Nipple, Kanäle, Gerät) und der
Mapping-Tab die Screen-Modus-Einstellungen (Toggle-Tasten, Screen-Encoder-
Ziele, Auflösung, Beschleunigung) als einfache Ansicht der Standard-Szenarien
anbieten. Sind die Standard-Szenarien abgeschaltet
(`standard_scenarios = "off"`), MUST der Abschnitt das anzeigen und die nun
wirkungslosen Felder als solche kennzeichnen statt sie editierbar anzubieten.

#### Scenario: Einfache Bearbeitung

- **WHEN** der Benutzer in der einfachen Ansicht die Modus-Farbe ändert und speichert
- **THEN** wirkt die Änderung ohne Dienstneustart auf die Modus-LED

#### Scenario: Standard-Szenarien abgeschaltet

- **WHEN** die Standard-Szenarien abgeschaltet sind
- **THEN** zeigt der Abschnitt den Hinweis „durch Graph ersetzt“ und keine editierbaren, wirkungslosen LED-Felder

#### Scenario: Gemeinsame Zuweisungen bleiben gemeinsam

- **WHEN** eine Taste im Mapping- oder Geräte-Tab als Screen-Modus-Taste belegt wird
- **THEN** zeigt der andere Tab dieselbe Belegung über denselben Schreibpfad
