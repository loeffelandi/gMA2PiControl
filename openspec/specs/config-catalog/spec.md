# config-catalog Specification

## Purpose

Beschreibt alle in der Weboberfläche editierbaren Konfigurationsfelder und alle
Knotenparameter der Verdrahtungsgraphen maschinenlesbar, damit Formulare,
Wertebereiche und Hilfe aus einer Quelle entstehen und neue Einstellungen ohne
eigene Oberflächenarbeit verfügbar werden.

## Requirements

### Requirement: Veröffentlichter Konfigurationskatalog

Der Daemon SHALL unter `GET /api/config/schema` einen Katalog aller
editierbaren Konfigurationsfelder ausliefern. Jeder Eintrag MUST Pfad, Gruppe,
Scope (`device`, `mapping` oder `global`), Typ, Default, Label und Hilfe
enthalten. Geheimnisse wie das MA2-Passwort, die PIN oder das MCP-Token MUST
NOT im Katalog erscheinen.

#### Scenario: Katalog abrufen

- **WHEN** die Oberfläche `GET /api/config/schema` aufruft
- **THEN** erhält sie je Feld Pfad, Gruppe, Scope, Typ, Default, Label und Hilfe

#### Scenario: Geheimnis bleibt verborgen

- **WHEN** das MA2-Passwort, die PIN oder das MCP-Token gesetzt ist
- **THEN** enthält die Antwort weder Feld noch Wert

#### Scenario: Neues Feld ist enthalten

- **WHEN** die Konfiguration um ein editierbares Feld erweitert wird
- **THEN** erscheint es genau einmal im Katalog, ohne dass die Oberfläche angepasst wurde

### Requirement: MCP-Schalter im Katalog

Der Katalog SHALL die Felder `mcp.write` und `mcp.allow_commands` in der
Gruppe `mcp` mit Scope `global`, Typ `boolean`, Default `false`, Label und
Hilfe beschreiben. Das MCP-Token MUST NOT im Katalog erscheinen.

#### Scenario: Schalter sichtbar

- **WHEN** `GET /api/config/schema` abgerufen wird
- **THEN** enthält der Katalog genau je einen Eintrag `mcp.write` und `mcp.allow_commands` mit Scope `global`

#### Scenario: Token fehlt im Katalog

- **WHEN** der Katalog gegen die Konfigurationsfelder geprüft wird
- **THEN** ist `mcp.token` nicht enthalten und steht in der Ausnahmeliste der Geheimnisse

### Requirement: Gemeinsame Grenzen mit der Validierung

Wertebereich, Auswahlwerte und Defaults im Katalog SHALL aus denselben
Konstanten stammen wie die Konfigurationsvalidierung. Ein Katalogwert außerhalb
des akzeptierten Bereichs oder ein Default, den die Validierung ablehnt, MUST
durch einen automatisierten Test scheitern. Der Katalog MUST `min`, `max`,
`step` und `enum` so angeben, wie sie geprüft werden.

#### Scenario: Grenzwert wird akzeptiert

- **WHEN** ein Feld auf seinen im Katalog genannten Minimalwert gesetzt wird
- **THEN** akzeptiert die Validierung den Wert

#### Scenario: Wert unter dem Minimum

- **WHEN** ein Feld einen Wert unterhalb des Katalog-Minimums erhält
- **THEN** lehnt die Validierung ihn ab und nennt den gültigen Bereich

#### Scenario: Default ist gültig

- **WHEN** ein Feld ohne eigenen Eintrag geladen wird
- **THEN** entspricht der wirksame Wert dem Katalog-Default und wird akzeptiert

### Requirement: Feldtypen und Referenzen

Der Katalog SHALL die Typen `integer`, `number`, `boolean`, `text`, `enum`,
`color-index`, `control-ref`, `note`, `note-list`, `path`, `led-level` und
`device-ref` verwenden. Ein
`control-ref` MUST gegen die vorhandenen Controls aufgelöst werden. Eine
unauflösbare Referenz MUST als Feldfehler mit Pfad und Referenz erscheinen,
und die bisherige Konfiguration bleibt aktiv.

#### Scenario: Control-Referenz wird aufgelöst

- **WHEN** ein Feld auf ein vorhandenes Control verweist
- **THEN** zeigt die Oberfläche dessen Namen und die Referenz wird gespeichert

#### Scenario: Unbekanntes Control

- **WHEN** ein Feld auf ein Control verweist, das nicht mehr existiert
- **THEN** meldet die Oberfläche einen Feldfehler mit Pfad und Referenz

### Requirement: Parameter von Graphknoten verwenden dieselben Felder

Knotenparameter der Verdrahtungsgraphen SHALL mit denselben Feldbeschreibungen
und Typen wie die Konfigurationsfelder angegeben werden, einschließlich
Wertebereich, Default, Hilfe und Sichtbarkeitsbedingung, und MUST von denselben
Grenzen geprüft werden. Ein neuer Feldtyp steht damit Formularen und
Knotenparametern gleichzeitig zur Verfügung.

#### Scenario: Gleiche Grenze

- **WHEN** ein Knotenparameter einen Farbindex trägt
- **THEN** gilt derselbe Bereich 0–127 wie im Konfigurationsfeld `[led]`

#### Scenario: Neuer Feldtyp

- **WHEN** ein Feldtyp im Katalog ergänzt wird
- **THEN** steht er Formularen und Knotenparametern ohne zweite Beschreibung zur Verfügung

### Requirement: Bedingte Sichtbarkeit

Ein Feld MAY eine Sichtbarkeitsbedingung auf andere Felder tragen. Ein
ausgeblendetes Feld MUST seinen gespeicherten Wert behalten und MUST NOT
stillschweigend auf den Default zurückfallen. Ein Formular MUST nur die
sichtbaren Felder als änderbar anbieten.

#### Scenario: Feld wird wieder eingeblendet

- **WHEN** ein Feld wegen einer Bedingung ausgeblendet und die Bedingung später wieder erfüllt ist
- **THEN** erscheint der zuvor gespeicherte Wert unverändert

### Requirement: Neustart-, Experten- und Veraltet-Kennzeichnung

Felder, deren Änderung einen Dienstneustart benötigt, MUST als
`restart_required` gekennzeichnet sein, selten benötigte als `advanced` und
nur noch zur Abwärtskompatibilität gelesene als `deprecated`. Die Oberfläche
MUST erweiterte Felder eingeklappt anzeigen, neustartpflichtige vor dem
Speichern benennen und veraltete Felder nicht zur Eingabe anbieten.

#### Scenario: Neustartpflichtiges Feld

- **WHEN** ein Feld wie die Web-Bind-Adresse geändert wird
- **THEN** weist die Oberfläche auf den erforderlichen Dienstneustart hin

#### Scenario: Veraltetes Feld

- **WHEN** ein Feld als `deprecated` im Katalog steht
- **THEN** bleibt es gültig, wird aber in keinem Formular zur Eingabe angeboten

### Requirement: Vollständige Abdeckung

Der Katalog SHALL jedes editierbare Feld aus `config.toml` genau einmal
beschreiben. Bewusst nicht katalogisierte Felder MUST in einer begründeten
Ausnahmeliste stehen. Ein automatisierter Test MUST fehlende, doppelte und
veraltete Pfade erkennen.

#### Scenario: Jedes Feld genau einmal

- **WHEN** der Katalog gegen die Konfigurationsfelder geprüft wird
- **THEN** enthält er jedes editierbare Feld genau einmal

#### Scenario: Veralteter Pfad

- **WHEN** ein Katalogeintrag auf ein nicht mehr vorhandenes Feld zeigt
- **THEN** scheitert der Test mit Angabe des Pfades

### Requirement: Gerätebezug von LED-Feldern

Felder, deren Darstellung von einem Gerät abhängt (Farbe, Helligkeit,
LED-Note), SHALL im Katalog angeben, woher das Gerät kommt: aus einem
Knotenparameter, aus dem `[led]`-Gerät oder aus dem Profil im Pfad.

#### Scenario: Gerätebezug eines LED-Knotens

- **WHEN** der Knotenkatalog den Parameter `color_on` des Knotens „LED“ beschreibt
- **THEN** hat er den Typ `color-index` und nennt den Parameter `device` als Gerätebezug

#### Scenario: Gerätebezug eines `[led]`-Felds

- **WHEN** der Katalog `led.nipple_idle_color` beschreibt
- **THEN** nennt er das `[led]`-Gerät als Gerätebezug

### Requirement: LED-Angaben je Gerät

`GET /api/devices` SHALL je Gerät mit LEDs das Protokoll, die Palette (Name,
Index, Anzeigefarbe), die LED-Noten, die Art der Helligkeit (`percent` oder
`steps`) und die Kennzeichnung als `[led]`-Gerät liefern. Die Palette MUST
dieselben Indizes nennen, die die LED-Ausgabe sendet, einschließlich
Überschreibungen im Profil. Geräte ohne LEDs MUST `led = null` haben.

#### Scenario: ASL mit überschriebener Farbe

- **WHEN** das ASL-Profil `colors = { green = 8 }` setzt
- **THEN** nennt die Palette des ASL für Grün den Index 8 und die Helligkeitsart `percent`

#### Scenario: Midicraft

- **WHEN** ein Gerät das Protokoll `midicraft-v2` hat
- **THEN** nennt die Palette die 15 Farben mit ihrer Position als Index und die Helligkeitsart `steps`

#### Scenario: Gerät ohne LEDs

- **WHEN** ein Gerät weder LED-Rückmeldung hat noch das `[led]`-Gerät ist
- **THEN** ist `led` in der Antwort `null`

### Requirement: Platzierung nach Scope und Szenario

Jedes Feld MUST genau einen Scope besitzen. Felder, die die Standard-Szenarien
einem Knoten zuordnen, erscheinen im Inspektor dieses Knotens; übrige Felder
mit Scope `device` oder `mapping` im Geräte-Tab, und zwar bei den Controls, für
die sie gelten, oder in den Geräteeinstellungen; Scope `global` in einem
gemeinsamen Abschnitt. Jedes nicht veraltete Feld MUST einen dieser Orte haben.

#### Scenario: LED-Ausgabe gehört zum Gerät

- **WHEN** `led.enabled`, `led.device` oder ein Feld aus `[led.channels]` im Katalog geführt wird
- **THEN** erscheint es in den Geräteeinstellungen des LED-Geräts und nicht in der Verdrahtung

#### Scenario: Szenario-Parameter gehört zum Knoten

- **WHEN** ein Feld wie `led.nipple_note` von den Standard-Szenarien einem Knoten zugeordnet wird
- **THEN** erscheint es im Inspektor dieses Knotens und nicht im Geräte-Tab

#### Scenario: Auflösung gehört zum Encoder

- **WHEN** ein Feld aus `[mapping.encoder_resolution]` im Katalog geführt wird
- **THEN** erscheint es im Reiter „Control“ jedes Attribut-Encoders, gekennzeichnet als für alle Attribut-Encoder geltend

#### Scenario: Executor-Rückmeldung gehört zur Taste

- **WHEN** ein Feld aus `[feedback]` oder `led_feedback` eines Profils im Katalog geführt wird
- **THEN** erscheint es im Reiter „Feedback“ der Controls mit LED, gekennzeichnet als für das Gerät oder alle Geräte geltend
