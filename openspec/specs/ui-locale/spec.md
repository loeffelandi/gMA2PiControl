# ui-locale Specification

## Purpose

Wählt die Sprache der Weboberfläche und der dafür bestimmten API-Texte zwischen
Deutsch und Englisch, standardmäßig nach der Browser-Sprache.

## Requirements

### Requirement: Unterstützte Sprachen

Die Oberfläche SHALL genau Deutsch (`de`) und Englisch (`en`) anbieten. Eine
andere angeforderte Sprache MUST wie eine fehlende Angabe behandelt werden.

#### Scenario: Unbekannte Sprache

- **WHEN** die angeforderte Sprache `fr` ist
- **THEN** verwenden Oberfläche und API Deutsch

### Requirement: Sprache ohne gespeicherte Wahl

Ohne gespeicherte Wahl SHALL die Oberfläche die erste Sprache der Browser-Liste
verwenden, deren Hauptteil `de` oder `en` ist. Eine regionale Variante MUST über
diesen Hauptteil zählen. Trifft keine Sprache zu, MUST Deutsch gelten.

#### Scenario: Englischer Browser

- **WHEN** keine Wahl gespeichert ist und die Browser-Liste mit `en-GB` beginnt
- **THEN** ist die Oberfläche Englisch und das Sprachattribut des Dokuments `en`

#### Scenario: Deutsch steht vor Englisch

- **WHEN** keine Wahl gespeichert ist und die Browser-Liste `de-AT`, dann `en-US` ist
- **THEN** ist die Oberfläche Deutsch

#### Scenario: Keine unterstützte Browser-Sprache

- **WHEN** keine Wahl gespeichert ist und die Browser-Liste nur `fr` und `it` enthält
- **THEN** ist die Oberfläche Deutsch

### Requirement: Gespeicherte Wahl hat Vorrang

Eine vom Benutzer gewählte unterstützte Sprache MUST in diesem Browser
gespeichert werden und die Browser-Sprache überstimmen, auch nach einem neuen
Laden. Ein gespeicherter Wert außerhalb von `de` und `en` MUST ignoriert werden.

#### Scenario: Gespeichertes Englisch bei deutschem Browser

- **WHEN** `en` gespeichert ist und der Browser Deutsch bevorzugt
- **THEN** ist die Oberfläche Englisch

#### Scenario: Wahl bleibt nach dem Neuladen

- **WHEN** der Benutzer Englisch wählt und die Oberfläche neu lädt
- **THEN** bleibt Englisch aktiv, auch wenn der Browser Deutsch bevorzugt

#### Scenario: Ungültiger gespeicherter Wert

- **WHEN** der gespeicherte Wert `fr` ist und der Browser `en` bevorzugt
- **THEN** gilt die Browser-Sprache und die Oberfläche ist Englisch

### Requirement: Sprachwähler

Die Oberfläche SHALL einen Sprachwähler in der Kopfzeile, auf der PIN-Sperre
und auf der Seite bei fehlender Verbindung zeigen. Die Optionen MUST „Deutsch“
und „English“ lauten. Eine Wahl MUST sofort gelten und das Sprachattribut des
Dokuments auf `de` oder `en` setzen.

#### Scenario: Umschalten in der Kopfzeile

- **WHEN** der Benutzer im Wähler „English“ wählt
- **THEN** wechseln Navigation und der Wähler sofort auf Englisch und das Sprachattribut ist `en`

#### Scenario: Wähler vor der Anmeldung

- **WHEN** die PIN-Sperre oder die Seite bei fehlender Verbindung sichtbar ist
- **THEN** ist der Wähler bedienbar und die gewählte Sprache gilt für diese Seite

#### Scenario: Optionsnamen bleiben

- **WHEN** die Oberfläche Englisch ist
- **THEN** heißen die beiden Optionen weiterhin „Deutsch“ und „English“

### Requirement: Produkttexte der Oberfläche

Jeder fest eingebaute, sichtbare Produkttext MUST auf Deutsch und Englisch
vorliegen. Dazu gehören Navigation, Schaltflächen, Hinweise, Leerzustände,
Oberflächen-Validierung und Toasts. Vom Benutzer geschriebene Namen MUST
unverändert bleiben.

#### Scenario: Navigation auf Englisch

- **WHEN** die aktive Sprache Englisch ist
- **THEN** heißen die Reiter Netzwerk, Geräte, Verdrahtung und Einstellungen „Network“, „Devices“, „Wiring“ und „Settings“, und die Abmelden-Schaltfläche heißt „Sign out“

#### Scenario: Navigation auf Deutsch

- **WHEN** die aktive Sprache Deutsch ist
- **THEN** heißen dieselben Reiter „Netzwerk“, „Geräte“, „Verdrahtung“ und „Einstellungen“, und die Schaltfläche heißt „Abmelden“

#### Scenario: Gruppenüberschrift

- **WHEN** die Gruppe `led.output` angezeigt wird
- **THEN** lautet ihre Überschrift auf Deutsch „LED-Ausgabe“ und auf Englisch „LED output“

#### Scenario: Benutzertext bleibt

- **WHEN** ein Graph den Titel „Foyer“ trägt und die Sprache Englisch ist
- **THEN** zeigt die Oberfläche den Titel weiterhin als „Foyer“

### Requirement: Katalog- und Fehlertexte der API

`GET /api/config/schema` und `GET /api/graph/nodes` SHALL Label und Hilfe in
der ersten unterstützten Sprache aus `Accept-Language` liefern, gelesen in der
Reihenfolge des Headers. Die `detail`-Texte der JSON-Fehler MUST derselben
Angabe folgen. Ohne Header oder ohne unterstützte Sprache MUST Deutsch gelten.
Der Fehlercode MUST unverändert bleiben.

#### Scenario: Katalog auf Englisch

- **WHEN** `GET /api/config/schema` mit `Accept-Language: en` abgerufen wird
- **THEN** lautet das Label von `led.enabled` „Enable the ASL LEDs“ und seine Hilfe ist nicht der deutsche Satz

#### Scenario: Katalog ohne Sprach-Header

- **WHEN** `GET /api/config/schema` ohne `Accept-Language` abgerufen wird
- **THEN** lautet das Label von `led.enabled` „LEDs am ASL schalten“

#### Scenario: Erste passende Sprache im Header

- **WHEN** der Header `fr, en;q=0.5` ist
- **THEN** liefert der Katalog Englisch

#### Scenario: PIN-Fehler

- **WHEN** eine falsche PIN mit `Accept-Language: en` gesendet wird
- **THEN** ist der Fehlercode `pin_invalid` und `detail` lautet „Wrong PIN“

#### Scenario: PIN-Sperre

- **WHEN** die PIN nach zu vielen Versuchen für 30 Sekunden gesperrt ist und der Header `en` ist
- **THEN** ist der Fehlercode `pin_locked` und `detail` lautet „Too many failed attempts – please wait 30 s“

#### Scenario: Dieselben Fehler auf Deutsch

- **WHEN** dieselben beiden Fälle ohne Sprach-Header eintreten
- **THEN** lauten die Details „PIN falsch“ und „Zu viele Fehlversuche – bitte 30 s warten“
