# Spec Delta

## ADDED Requirements

### Requirement: Schlüssel der Szenarien

Die Konfiguration SHALL die Schlüssel `scenarios_dir` (Szenarienverzeichnis,
relativ) und `[scenario] active` (Kennung des aktiven Szenarios) kennen. Beide
MUST von Katalog und API wie die übrigen Schlüssel geführt werden:
`scenarios_dir` ist nicht per API änderbar, `scenario.active` ist über
`PUT /api/config` setzbar und wirkt ohne Dienstneustart. Fehlen beide, MUST die
Konfiguration wie bisher gelten.

#### Scenario: Aktives Szenario per Patch wechseln

- **WHEN** ein Patch `scenario.active` auf ein vorhandenes Szenario setzt
- **THEN** wird dieses nach den Regeln des atomaren Schreibens aktiv, mit neuer Generation und `config`-Ereignis

#### Scenario: Patch auf unbekanntes Szenario

- **WHEN** ein Patch `scenario.active` auf eine unbekannte Kennung setzt
- **THEN** wird er mit dem Schlüsselpfad abgelehnt und die gespeicherte Konfiguration bleibt unverändert

### Requirement: Szenariodateien im Dateisatz

Backup und Wiederherstellung SHALL das Szenarienverzeichnis einschließen:
Szenariodateien werden zusammen mit der Hauptdatei gesichert, bei der
Wiederherstellung gemeinsam und in der festgelegten Schreibreihenfolge
zurückgeschrieben, und nach der Wiederherstellung gilt die gesicherte Auswahl des
aktiven Szenarios. Ein Backup, das Szenariodateien enthält, MUST sich auch dann
vollständig wiederherstellen lassen, wenn das Verzeichnis inzwischen anders aussieht.

#### Scenario: Wiederherstellen nach Änderung

- **WHEN** ein Backup mit zwei Szenarien wiederhergestellt wird, nachdem eines gelöscht und ein anderes verändert wurde
- **THEN** bestehen wieder beide Szenarien mit dem gesicherten Inhalt und das gesicherte aktive Szenario ist aktiv

### Requirement: Patch-Routing in Szenariodateien

Ein Patch auf Szenarioabschnitte (`mapping`, `graph`, `graphs`, `led`) SHALL in
die Datei des aktiven Szenarios geschrieben werden, Patches auf andere
Abschnitte in die jeweils zuständige Datei. Ein Patch über mehrere Dateien MUST
nach der festgelegten Schreibreihenfolge atomar erfolgen: scheitert ein Schritt,
bleiben alle Dateien beim bisherigen Stand.

#### Scenario: Patch über mehrere Dateien

- **WHEN** ein Patch `mapping.keys.x` und `ma2.host` enthält und das Schreiben der zweiten Datei scheitert
- **THEN** bleibt auch die erste Datei im bisherigen Stand
