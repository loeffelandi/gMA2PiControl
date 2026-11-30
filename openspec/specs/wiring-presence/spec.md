# wiring-presence Specification

## Purpose

Sitzungen von Browsern und MCP auf einem Verdrahtungsgraphen, damit die Fläche zeigt, wer denselben Graphen offen hat und was diese Sitzung zuletzt angefasst hat.

## Requirements

### Requirement: Sitzung ohne Konto

Ein offener Verdrahtungs-Tab und ein MCP-Schreibvorgang MUST je eine Sitzung ohne Benutzerkonto anmelden. Eine Sitzung MUST Kennung, Anzeigenamen, Farbe und Graph nennen. Der Daemon MUST Browser `User 1`, `User 2` und MCP `MCP1`, `MCP2` nennen, einen mitgeschickten Namen verwerfen und gleichzeitigen Sitzungen derselben Art verschiedene Nummern sowie verschiedene Farben aus einer festen Palette geben. Nummer und Farbe MUST bleiben, solange die Sitzung lebt, und nach dem Abgang wieder frei sein.

#### Scenario: Tab öffnet einen Graphen

- **WHEN** ein Browser den Verdrahtungs-Tab auf einem Graphen öffnet und keine andere Browser-Sitzung lebt
- **THEN** ist eine Sitzung für diesen Graphen sichtbar, mit dem Namen `User 1` und einer Farbe, ohne Anmeldung und ohne Namensfeld

#### Scenario: Zwei Tabs

- **WHEN** ein zweiter Browser denselben Graphen öffnet, während der erste noch lebt
- **THEN** heißen die Sitzungen `User 1` und `User 2` und haben verschiedene Farben

#### Scenario: MCP schreibt

- **WHEN** ein MCP-Werkzeug einen Graphen speichert, aktiviert oder löscht und keine andere MCP-Sitzung lebt
- **THEN** erscheint eine Sitzung mit dem Namen `MCP1` für diesen Graphen, ohne den Werkzeugnamen, und sie führt die Knoten und Leitungen dieses Schreibvorgangs mit

#### Scenario: Mitgeschickter Name

- **WHEN** ein Browser einen Herzschlag mit einem eigenen Namen sendet
- **THEN** trägt die Sitzung den vergebenen Namen `User N` und nicht den mitgeschickten

#### Scenario: Nummer bleibt

- **WHEN** dieselbe Sitzung sich erneut meldet
- **THEN** behält sie Nummer und Farbe

#### Scenario: Nummer wird frei

- **WHEN** die Sitzung `User 1` abgegangen ist, `User 2` noch lebt und ein neuer Browser einen Graphen öffnet
- **THEN** heißt die neue Sitzung `User 1` und `User 2` behält den Namen

#### Scenario: Kein Geheimnis

- **WHEN** die Sitzungsliste gelesen oder über den Ereignisstrom gemeldet wird
- **THEN** enthält sie weder MCP-Token noch PIN noch MA-Passwort

### Requirement: Anzeige auf der Fläche

Die Fläche eines Graphen MUST dessen Sitzungen mit Name und Farbe listen, die eigene eingeschlossen, und nur solange noch eine andere Sitzung denselben Graphen offen hat. Allein MUST sie weder Liste noch Namensfeld zeigen. Eine fremde Berührung eines Knotens oder einer Leitung MUST dieses Stück in der Farbe der Sitzung kennzeichnen, mit dem Namen daneben. Die eigene Sitzung MUST dabei keine fremde Markierung bekommen. Sitzungen anderer Graphen MUST fehlen.

#### Scenario: Allein auf dem Graphen

- **WHEN** nur dieser Tab den Graphen offen hat
- **THEN** zeigt die Fläche weder eine Sitzungsliste noch ein Namensfeld

#### Scenario: Jemand ist auf demselben Graphen

- **WHEN** eine fremde Sitzung denselben Graphen offen hat und noch nichts angefasst hat
- **THEN** listet die Fläche die eigene Sitzung und die fremde mit Name und Farbe und markiert keinen Knoten

#### Scenario: Zuletzt angefasster Knoten

- **WHEN** eine fremde Sitzung zuletzt einen Knoten dieses Graphen angefasst hat
- **THEN** ist dieser Knoten in der Farbe der Sitzung gekennzeichnet und der Name daneben lesbar

#### Scenario: Anderer Graph

- **WHEN** eine Sitzung einen anderen Graphen offen hat
- **THEN** erscheint sie auf der Fläche des offenen Graphen nicht

#### Scenario: Markierung außerhalb des Filters

- **WHEN** eine fremde Sitzung einen Knoten angefasst hat, den der Filter ausblendet
- **THEN** bleibt ihr Name in der Liste sichtbar und der Knoten wird nicht eingeblendet

#### Scenario: Eigene Markierung

- **WHEN** dieser Tab einen Knoten anfasst und eine andere Sitzung denselben Graphen offen hat
- **THEN** steht der eigene Name in der Liste und der Knoten ist nicht als fremde Sitzung gekennzeichnet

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
