# Spec Delta

## Purpose

Szenarien sind komplette, austauschbare Belegungen und Verdrahtungen des Daemons.
Genau eines ist aktiv, das Standard-Szenario ist die mitgelieferte, bearbeitbare
Vorgabe, und ein Wechsel ersetzt die wirksame Konfiguration vollständig.

## ADDED Requirements

### Requirement: Szenarienverzeichnis ist explizit konfiguriert

Die Hauptkonfiguration SHALL optional ein Szenarienverzeichnis (`scenarios_dir`)
als relativen Pfad zum Verzeichnis der Hauptkonfiguration nennen. Fehlt der
Schlüssel, MUST die Konfiguration wie bisher nur aus der Hauptdatei gelesen
werden und genau ein implizites Szenario `standard` enthalten, das aus den
bisherigen Abschnitten der Hauptdatei besteht. Absolute Pfade, `..`-Segmente und
Pfade, die aus dem Konfigurationsverzeichnis herausführen, MUST von der
Validierung abgelehnt werden.

#### Scenario: Ohne Szenarienverzeichnis

- **WHEN** die Hauptkonfiguration keinen `scenarios_dir` enthält
- **THEN** wird kein weiteres Verzeichnis gelesen und das Verhalten ist wie vor dieser Änderung
- **AND** das implizite Szenario `standard` ist aktiv

#### Scenario: Pfad außerhalb des Konfigurationsverzeichnisses

- **WHEN** `scenarios_dir` ein absoluter Pfad ist oder `..` enthält
- **THEN** lehnt die Validierung die Konfiguration mit dem Schlüssel `scenarios_dir` ab

#### Scenario: Szenarienverzeichnis nicht per API änderbar

- **WHEN** ein API-Patch `scenarios_dir` setzen oder ändern will
- **THEN** wird der Schlüssel verworfen und die gespeicherte Konfiguration behält ihren bisherigen Wert

### Requirement: Eine Datei je Szenario

Jede `*.toml`-Datei im Szenarienverzeichnis SHALL genau ein Szenario definieren,
dessen Kennung dem Dateinamen ohne Endung entspricht (Kleinbuchstaben, Ziffern,
`_` und `-`). Die Datei MUST einen Abschnitt `[scenario]` mit einem Titel
enthalten und MAY die Abschnitte `[mapping]`, `[graph]`, `[graphs.<id>]` und
`[led]` enthalten. Jeder andere Abschnitt MUST abgelehnt werden, mit Dateiname
und Abschnittsname.

#### Scenario: Szenario aus Datei

- **WHEN** `scenarios.d/standard.toml` ein `[scenario]` mit Titel, ein `[mapping]` und ein `[led]` enthält
- **THEN** existiert das Szenario `standard` mit diesem Inhalt

#### Scenario: Fremder Abschnitt in der Szenariodatei

- **WHEN** eine Szenariodatei einen Abschnitt wie `[devices.x]` oder `[web]` enthält
- **THEN** lehnt die Validierung die Datei mit Dateiname und Abschnittsname ab

#### Scenario: Ungültige Kennung

- **WHEN** ein Dateiname Großbuchstaben, Leerzeichen oder Punkte vor der Endung enthält
- **THEN** lehnt die Validierung die Datei mit ihrem Namen ab

### Requirement: Genau ein aktives Szenario

Mit `scenarios_dir` SHALL `[scenario] active` in der Hauptdatei die Kennung des
aktiven Szenarios nennen. Eine unbekannte Kennung oder ein fehlender Schlüssel
bei vorhandenem Verzeichnis MUST von der Validierung abgelehnt werden. Die
Hauptdatei MUST bei gesetztem `scenarios_dir` keinen der Szenarioabschnitte
(`[mapping]`, `[graph]`, `[graphs.*]`, `[led]`) enthalten; sie wird mit dem
Schlüsselpfad abgelehnt.

#### Scenario: Aktives Szenario bildet die wirksame Konfiguration

- **WHEN** zwei Szenarien `standard` und `show` bestehen und `show` aktiv ist
- **THEN** gelten ausschließlich Belegung, Graphen und Standard-Logik aus `show`
- **AND** Tasten, die nur in `standard` belegt sind, lösen nichts aus

#### Scenario: Unbekanntes aktives Szenario

- **WHEN** `[scenario] active = "gibtsnicht"` gesetzt ist
- **THEN** lehnt die Validierung die Konfiguration mit dem Schlüsselpfad ab

#### Scenario: Szenarioabschnitt in der Hauptdatei

- **WHEN** `scenarios_dir` gesetzt ist und die Hauptdatei zusätzlich ein `[mapping]` enthält
- **THEN** lehnt die Validierung die Konfiguration mit dem Abschnitt `mapping` ab

### Requirement: Aktivieren ersetzt die wirksame Konfiguration vollständig

Das Aktivieren eines Szenarios SHALL atomar und ohne Dienstneustart erfolgen,
über denselben Weg wie jede andere Konfigurationsänderung (Generation,
`config`-Ereignis, Backup). Nichts aus dem bisherigen Szenario DARF weiter
wirken: gehaltene Tasten, Modifier, ausgelöste Taster, gehaltene Ausgänge und
Graph-Zustände des alten Szenarios MUST freigegeben werden. MIDI-Remotes der MA
und LEDs MUST an das neue Szenario angepasst werden.

#### Scenario: Wechsel gibt Ausgänge frei

- **WHEN** im aktiven Szenario eine Taste gehalten wird, die einen Executor-Taster drückt, und ein anderes Szenario aktiviert wird
- **THEN** wird der Taster freigegeben und die Taste wirkt nach dem Wechsel gemäß dem neuen Szenario

### Requirement: Wechsel ist alles oder nichts

Schlägt beim Aktivieren die Validierung oder das Anwenden fehl, MUST das
bisherige Szenario aktiv und unverändert bleiben. Aktive Bänke bleiben beim
Wechsel erhalten, soweit die Bank im neuen Szenario existiert, sonst gilt Bank 1.
Zwei Änderungen mit derselben Generation MUST sich nicht überschreiben.

#### Scenario: Bank im neuen Szenario nicht vorhanden

- **WHEN** das aktive Szenario Bank 5 zeigt und das neue Szenario nur vier Bänke hat
- **THEN** zeigt das Gerät nach dem Wechsel Bank 1

#### Scenario: Fehlgeschlagener Wechsel

- **WHEN** die Aktivierung an der Validierung oder beim Anwenden scheitert
- **THEN** bleibt das bisherige Szenario aktiv, `[scenario] active` ist unverändert und die Antwort nennt den Grund

#### Scenario: Gleichzeitiges Schreiben

- **WHEN** zwei Änderungen mit derselben Generation eintreffen, darunter eine Aktivierung
- **THEN** wird eine angewendet und die andere mit veralteter Generation abgelehnt

### Requirement: Szenarien verwalten

Die API SHALL Szenarien auflisten (Kennung, Titel, aktiv, Standard), anlegen,
kopieren, umbenennen (Titel) und löschen. Ein neues Szenario MUST aus einer Kopie
eines vorhandenen entstehen. Das aktive Szenario und das letzte verbleibende
MUST NOT gelöscht werden. Die Kennung eines Szenarios ist unveränderlich;
Umbenennen ändert nur den Titel.

#### Scenario: Kopieren

- **WHEN** ein Szenario `show` aus `standard` kopiert wird
- **THEN** besteht `show` mit gleichem Inhalt und eigenem Titel, und das aktive Szenario bleibt unverändert

#### Scenario: Aktives Szenario löschen

- **WHEN** das aktive Szenario gelöscht werden soll
- **THEN** wird die Anfrage mit Hinweis abgelehnt und nichts wird geändert

### Requirement: Bearbeiten wirkt auf das aktive Szenario

Änderungen an Belegung, Verdrahtung und Standard-Logik über `PUT /api/config`
SHALL in die Datei des aktiven Szenarios geschrieben werden; Änderungen an
Geräten, Profilen und übrigen Abschnitten in die Hauptdatei bzw. ihre
bisherigen Dateien. Ein Patch, der beide Arten enthält, MUST atomar gelten.
Szenarien, die nicht aktiv sind, bleiben unverändert.

#### Scenario: Belegung ändern

- **WHEN** im Geräte-Tab eine Taste neu belegt wird
- **THEN** ändert sich nur die Datei des aktiven Szenarios und kein anderes Szenario

#### Scenario: Gemischter Patch

- **WHEN** ein Patch sowohl `mapping` als auch `ma2.host` ändert
- **THEN** werden beide Dateien gemeinsam geschrieben oder keine

### Requirement: Standard-Szenario als gespeicherte Vorgabe

Das mitgelieferte Szenario `standard` SHALL als normales Szenario gespeichert
sein, bearbeitbar wie jedes andere. Es MUST einer frischen Installation fertig
beiliegen und sich nach Änderungen mit „Standard wiederherstellen“ auf die
mitgelieferte Vorgabe zurücksetzen lassen; dabei MUST ein Backup entstehen und
andere Szenarien bleiben unberührt. Die Vorgabe MUST dem bisherigen Verhalten der
Standard-Szenarien entsprechen.

#### Scenario: Frische Installation

- **WHEN** der Daemon mit der mitgelieferten Konfiguration startet
- **THEN** ist `standard` aktiv und Eingabefolgen erzeugen dieselben Wirkungen wie vor dieser Änderung

#### Scenario: Standard wiederherstellen

- **WHEN** das Szenario `standard` verändert wurde und „Standard wiederherstellen“ ausgeführt wird
- **THEN** entspricht es wieder der mitgelieferten Vorgabe, ein Backup der vorherigen Konfiguration existiert und andere Szenarien sind unverändert

#### Scenario: Standard bearbeitet und nicht aktiv

- **WHEN** ein anderes Szenario aktiv ist und `standard` bearbeitet wird
- **THEN** wirkt die Änderung erst, wenn `standard` aktiviert wird

### Requirement: Umwandlung bestehender Konfigurationen

Die API SHALL bestehende Konfigurationen ohne `scenarios_dir` auf Wunsch in die
Szenarienform umwandeln: das Verzeichnis anlegen, die Szenarioabschnitte in
`standard.toml` verschieben, `[scenario] active = "standard"` setzen. Die
Umwandlung MUST ein Backup anlegen, alles oder nichts ausführen und das
Verhalten unverändert lassen.

#### Scenario: Umwandlung ohne Verhaltensänderung

- **WHEN** eine Konfiguration mit Mapping, Graphen und LED-Einstellungen umgewandelt wird
- **THEN** erzeugt dieselbe Eingabefolge vor und nach der Umwandlung dieselben Wirkungen

#### Scenario: Umwandlung scheitert

- **WHEN** das Schreiben der Dateien teilweise scheitert
- **THEN** bleibt die alte Konfiguration vollständig erhalten

### Requirement: Oberfläche für Szenarien

Die Kopfzeile SHALL das aktive Szenario anzeigen und eine Auswahl zum Wechseln
bieten; die Einstellungen SHALL Anlegen, Kopieren, Titel ändern, Löschen und
„Standard wiederherstellen“ bieten. Vor einem Wechsel MUST die Oberfläche auf
ungespeicherte Änderungen hinweisen. Nach einem Wechsel oder nach einer
Änderung durch einen anderen Client (`config`-Ereignis) MUST die Oberfläche
Geräte-Tab und Editor neu laden. Reiter und Auswahl überleben ein Neuladen der
Seite.

#### Scenario: Wechsel mit ungespeicherten Änderungen

- **WHEN** der Editor ungespeicherte Änderungen hat und ein anderes Szenario gewählt wird
- **THEN** fragt die Oberfläche nach, bevor etwas verworfen oder gewechselt wird

#### Scenario: Wechsel durch anderen Client

- **WHEN** ein anderer Client das Szenario wechselt
- **THEN** zeigt die Kopfzeile nach dem `config`-Ereignis das neue Szenario und die Editoren laden dessen Inhalt

### Requirement: Szenarien über MCP

Der MCP-Zugang SHALL die Szenarien lesbar machen (Liste mit aktivem Szenario) und
das Aktivieren eines vorhandenen Szenarios erlauben, Letzteres nur bei
`mcp.write`, mit `expected_generation` und im Journal verzeichnet. Alle Mapping-
und Verdrahtungswerkzeuge MUST in ihrer Antwort die Kennung des aktiven
Szenarios nennen und nur dessen Inhalt lesen und schreiben. Anlegen, Kopieren,
Umbenennen, Löschen und „Standard wiederherstellen“ sind über MCP nicht
möglich.

#### Scenario: Aktivieren ohne Schreibschalter

- **WHEN** `mcp.write` aus ist und ein Agent ein Szenario aktivieren will
- **THEN** lehnt das Werkzeug mit Hinweis ab und nichts ändert sich

#### Scenario: Antwort nennt das Szenario

- **WHEN** ein Agent die Belegung einer Taste liest
- **THEN** enthält die Antwort die Kennung des aktiven Szenarios
