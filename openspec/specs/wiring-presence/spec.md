# wiring-presence Specification

## Purpose

Sitzungen von Browsern und MCP auf einem Verdrahtungsgraphen, damit die Fläche zeigt, wer denselben Graphen offen hat und was diese Sitzung zuletzt angefasst hat.

## Requirements

### Requirement: Sitzung ohne Konto

Ein offener Verdrahtungs-Tab und ein MCP-Schreibvorgang an einem Graphen MUST jeweils eine Sitzung anmelden. Eine Sitzung MUST eine Kennung, einen Anzeigenamen, eine Farbe und den Graphen nennen. Die Kennung MUST ohne Benutzerkonto entstehen. Der Daemon MUST einer anwesenden Sitzung eine Farbe aus einer festen Palette geben und zwei gleichzeitig anwesenden Sitzungen nicht dieselbe Farbe geben. Ein wiederkehrender Tab MUST Name und Farbe behalten, solange seine Kennung gleich bleibt.

#### Scenario: Tab öffnet einen Graphen

- **WHEN** ein Browser den Verdrahtungs-Tab auf einem Graphen öffnet
- **THEN** ist eine Sitzung für diesen Graphen sichtbar, mit Namen und Farbe, ohne Anmeldung

#### Scenario: Zwei Tabs

- **WHEN** zwei Browser denselben Graphen offen haben
- **THEN** haben ihre Sitzungen verschiedene Farben

#### Scenario: MCP schreibt

- **WHEN** ein MCP-Werkzeug einen Graphen speichert, aktiviert oder löscht
- **THEN** erscheint eine Sitzung mit dem Namen „MCP“ und dem Werkzeugnamen für diesen Graphen, und sie führt die Knoten und Leitungen dieses Schreibvorgangs mit

#### Scenario: Kein Geheimnis

- **WHEN** die Sitzungsliste gelesen oder über den Ereignisstrom gemeldet wird
- **THEN** enthält sie weder MCP-Token noch PIN noch MA-Passwort

### Requirement: Anzeige auf der Fläche

Die Fläche eines Graphen MUST die anderen Sitzungen zeigen, die denselben Graphen offen haben, mit Name und Farbe. Hat eine Sitzung zuletzt einen Knoten oder eine Leitung dieses Graphen angefasst, MUST die Fläche dieses Stück in ihrer Farbe kennzeichnen. Die eigene Sitzung MUST nicht als fremde Sitzung gezeichnet werden. Sitzungen anderer Graphen MUST auf dieser Fläche fehlen.

#### Scenario: Jemand ist auf demselben Graphen

- **WHEN** eine fremde Sitzung denselben Graphen offen hat und noch nichts angefasst hat
- **THEN** zeigt die Fläche ihren Namen und ihre Farbe, ohne einen Knoten zu markieren

#### Scenario: Zuletzt angefasster Knoten

- **WHEN** eine fremde Sitzung zuletzt einen Knoten dieses Graphen angefasst hat
- **THEN** ist dieser Knoten in der Farbe der Sitzung gekennzeichnet und der Name daneben lesbar

#### Scenario: Anderer Graph

- **WHEN** eine Sitzung einen anderen Graphen offen hat
- **THEN** erscheint sie auf der Fläche des offenen Graphen nicht

#### Scenario: Markierung außerhalb des Filters

- **WHEN** eine fremde Sitzung einen Knoten angefasst hat, den der Filter ausblendet
- **THEN** bleibt ihr Name sichtbar und der Knoten wird nicht eingeblendet

### Requirement: Sitzung läuft ab

Eine Sitzung, die sich nicht mehr meldet, MUST von jeder Fläche verschwinden. Ein geschlossener Tab und ein beendeter MCP-Schreibvorgang gelten als abgemeldet. Die Fläche MUST den Abgang ohne Neuladen der Seite zeigen.

#### Scenario: Tab zu

- **WHEN** ein Browser den Verdrahtungs-Tab schließt oder die Verbindung abbricht
- **THEN** verschwindet seine Sitzung auf den anderen Flächen

#### Scenario: MCP ist fertig

- **WHEN** der MCP-Schreibvorgang geendet ist und sich nicht erneut meldet
- **THEN** verschwindet die MCP-Sitzung auf den Flächen

### Requirement: Sitzung bleibt beim Arbeiten

Ein Wechsel des angefassten Stücks MUST dieselbe Sitzung sichtbar lassen. Ein Herzschlag, der nicht ankommt, MUST keine Fehlermeldung zeigen und die Sitzung sichtbar lassen. Der Wechsel auf einen anderen Graphen MUST die Sitzung danach nur noch auf diesem Graphen zeigen.

#### Scenario: Auswahl wechselt

- **WHEN** eine sichtbare Sitzung einen anderen Knoten desselben Graphen anfasst
- **THEN** bleibt sie auf den anderen Flächen sichtbar und die Markierung folgt dem neuen Knoten

#### Scenario: Herzschlag kommt nicht an

- **WHEN** eine sichtbare Sitzung ihren nächsten Herzschlag nicht zustellt
- **THEN** bleibt sie sichtbar und es erscheint keine Fehlermeldung

#### Scenario: Wechsel des Graphen

- **WHEN** der Tab von einem Graphen auf einen anderen wechselt
- **THEN** steht die Sitzung danach nur auf dem neuen Graphen
