# Spec Delta

## MODIFIED Requirements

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

## ADDED Requirements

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
