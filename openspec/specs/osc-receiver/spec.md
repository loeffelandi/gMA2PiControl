# osc-receiver Specification

## Purpose

Empfängt OSC über UDP, ordnet Adressen frei zu und setzt sie in grandMA2-
Ethernet-MSC (Unicast) oder in Befehlszeilen über die bestehende Web-Remote-
Sitzung um. QLab und ein allgemeines Cue-Schema sind Protokolle: der Cue kommt
aus der Nachricht und geht an ein Exec.Page.

## Requirements

### Requirement: Empfänger aus und an

Der OSC-Empfänger SHALL standardmäßig ausgeschaltet sein. Mit `enabled = true`
MUST er auf dem konfigurierten Bind und Port UDP-Datagramme annehmen. Mit
`enabled = false` MUST er keinen Socket halten und keine Nachrichten verarbeiten.

#### Scenario: Standard aus

- **WHEN** `[osc]` fehlt oder `enabled` nicht gesetzt ist
- **THEN** ist der Empfänger aus und lauscht nicht

#### Scenario: Einschalten ohne Neustart

- **WHEN** `osc.enabled` von `false` auf `true` angewendet wird
- **THEN** lauscht der Empfänger auf dem konfigurierten Port, ohne den Daemon neu zu starten

#### Scenario: Ausschalten ohne Neustart

- **WHEN** `osc.enabled` von `true` auf `false` angewendet wird
- **THEN** schließt der Empfänger den Socket und verarbeitet keine weiteren Datagramme

### Requirement: Lauschen

Der Empfänger SHALL auf UDP lauschen. Default-Port ist `8000`, Default-Bind ist
`0.0.0.0`. Ein Wechsel von Port oder Bind MUST den Socket schließen und neu
öffnen, ohne den Daemon neu zu starten.

#### Scenario: Default-Port

- **WHEN** der Empfänger mit Defaults eingeschaltet wird
- **THEN** lauscht er auf Port `8000` an allen Schnittstellen

#### Scenario: Portwechsel

- **WHEN** `osc.port` geändert und angewendet wird, während der Empfänger an ist
- **THEN** lauscht er danach nur noch auf dem neuen Port

### Requirement: OSC 1.0 parsen

Der Empfänger SHALL OSC 1.0 inklusive Bundles aus dem Datagramm lesen. Kaputte
Pakete und unbekannte Adressen MUST verworfen werden, ohne den Daemon zu
stören. Bei einem Stoß MUST die Verarbeitung begrenzt und Überschuss verworfen
werden.

#### Scenario: Einzelne Nachricht

- **WHEN** ein gültiges OSC-1.0-Datagramm mit einer bekannten Adresse ankommt
- **THEN** wird die Nachricht der Zuordnung zugeführt

#### Scenario: Bundle

- **WHEN** ein gültiges Bundle mit mehreren Nachrichten ankommt
- **THEN** werden die enthaltenen Nachrichten in Reihenfolge einzeln verarbeitet

#### Scenario: Kaputtes Paket

- **WHEN** ein Datagramm kein gültiges OSC ist
- **THEN** wird es verworfen und der Empfänger läuft weiter

#### Scenario: Unbekannte Adresse

- **WHEN** eine gültige OSC-Adresse ankommt, die keine Zuordnung trifft
- **THEN** wird sie verworfen und nichts an die onPC gesendet

### Requirement: Zuordnung erste passende Zeile

Jede Zeile in `[[osc.routes]]` SHALL ein Muster und ein Ziel haben. Das erste
passende Muster in Listenreihenfolge MUST gewinnen. Muster unterstützen
benannte Pfadstücke `{name}` und `*` für ein Pfadstück ohne Namen. Platzhalter
`{name}` und Argumente `$1`, `$2`, … MUST in Cue, Page, Executor, Zeit, Fader,
Wert, Makro und Befehlszeile einsetzbar sein.

#### Scenario: Erste Zeile gewinnt

- **WHEN** zwei Zeilen dasselbe Muster haben und eine passende Nachricht ankommt
- **THEN** wird nur die erste Zeile ausgeführt

#### Scenario: Benannter Platzhalter

- **WHEN** das Muster `/cue/{cue}/start` die Adresse `/cue/21.5/start` trifft
- **THEN** steht `{cue}` in den Zielwerten als `21.5`

#### Scenario: Stern-Pfadstück

- **WHEN** das Muster `/workspace/*/cue/{cue}/start` die Adresse `/workspace/hamlet/cue/3/start` trifft
- **THEN** steht `{cue}` als `3` und die Zeile gilt als Treffer

#### Scenario: Argument-Platzhalter

- **WHEN** eine Zeile `$1` in der Befehlszeile nutzt und OSC ein String-Argument sendet
- **THEN** wird `$1` durch dieses Argument ersetzt

### Requirement: Ethernet-MSC Unicast

Eine Zuordnung mit Ziel `msc` SHALL ein grandMA2-Ethernet-MSC-Paket per UDP-
Unicast senden. Broadcast MUST NOT verwendet werden. Fehlt der MSC-Host, MUST
derselbe Host wie die MA-Verbindung gelten. Der Port MUST zwischen `6000` und
`6100` liegen (Default `6004`).

#### Scenario: Unicast an MA-Host

- **WHEN** eine MSC-Zuordnung ausgelöst wird und kein eigener MSC-Host gesetzt ist
- **THEN** geht das UDP-Paket an den Host der MA-Verbindung auf dem konfigurierten MSC-Port

#### Scenario: Eigener MSC-Host

- **WHEN** `osc.msc.host` gesetzt ist und eine MSC-Zuordnung ausgelöst wird
- **THEN** geht das Paket an diesen Host, nicht an einen Broadcast

#### Scenario: Port außerhalb des Bereichs

- **WHEN** `osc.msc.port` außerhalb von `6000`–`6100` gesetzt wird
- **THEN** lehnt die Validierung mit Feldpfad ab

### Requirement: MSC-Paketformat

Jedes MSC-Paket SHALL mit den 12 Bytes `47 4D 41 00 4D 53 43 00` beginnen,
danach die Gesamtlänge als UInt32 Little-Endian (einschließlich Header) und
danach das MSC-SysEx `F0 7F … F7`. Device-ID MUST `7F` sein, Command Format
MUST `7F` (All) sein. Bei Executor-Zielen MUST die Form Exec.Page gelten: Cue,
Null-Byte, Executor, Punkt `2E`, Page. Cue-Nummern MUST mit drei Nachkommastellen
übertragen werden.

#### Scenario: Go Cue 35 Default-Executor

- **WHEN** ein MSC-Go auf Cue `35` ohne Executor gebaut wird
- **THEN** ist das Paket `47 4D 41 00 4D 53 43 00 19 00 00 00 F0 7F 7F 02 7F 01 33 35 2E 30 30 30 F7` (Länge = Header + SysEx; das Handbuch nennt fälschlich `18` statt `19`)

#### Scenario: Fire Makro 1

- **WHEN** ein MSC-Fire auf Makro `1` gebaut wird
- **THEN** ist das Paket `47 4D 41 00 4D 53 43 00 14 00 00 00 F0 7F 7F 02 7F 07 01 F7` (Länge korrekt `14`; Handbuch nennt fälschlich `13`)

#### Scenario: Go Cue 37.2 Executor 5 Page 1

- **WHEN** ein MSC-Go auf Cue `37.2`, Executor `5`, Page `1` gebaut wird
- **THEN** enthält das SysEx die Daten `33 37 2E 32 30 30 00 35 2E 31` nach dem Command-Byte

#### Scenario: Cue mit drei Nachkommastellen

- **WHEN** Cue `21.5` in ein MSC-Paket eingeht
- **THEN** wird die Cue-Zeichenkette als `21.500` übertragen

### Requirement: MSC-Kommandos

MSC-Zuordnungen SHALL genau die sieben Kommandos unterstützen, die grandMA2
auswertet: Go, Stop, Resume, Timed Go, Set, Fire und Go Off. Andere Kommando-
Namen MUST bei der Validierung abgelehnt werden.

#### Scenario: Go ausgelöst

- **WHEN** eine Zeile `via = "msc"` und `command = "go"` mit Cue und Executor trifft
- **THEN** wird ein Ethernet-MSC-Go an die onPC gesendet

#### Scenario: Pause als Stop

- **WHEN** das QLab-Protokoll Pause abbildet
- **THEN** ist das MSC-Kommando Stop

#### Scenario: Unbekanntes Kommando

- **WHEN** eine Zeile `command = "all_off"` speichert
- **THEN** lehnt die Validierung ab

### Requirement: Web-Remote-Befehlszeile

Eine Zuordnung mit Ziel `command` SHALL die aufgelöste Befehlszeile über die
bestehende Web-Remote-Send-Queue senden. Freie Befehlszeilen MUST nur bei
`allow_commands = true` gesendet werden. Bei `allow_commands = false` MUST die
Zeile speicherbar bleiben und MUST NOT gesendet werden. MSC-Zuordnungen brauchen
diesen Schalter nicht.

#### Scenario: Befehl mit Schalter an

- **WHEN** `allow_commands = true` gilt und `/cmd` mit Argument `Go Executor 1.5` trifft
- **THEN** geht `Go Executor 1.5` als Web-Remote-Kommando raus

#### Scenario: Befehl mit Schalter aus

- **WHEN** `allow_commands = false` gilt und dieselbe Zuordnung trifft
- **THEN** wird kein Kommando gesendet und die Konfiguration bleibt gültig

#### Scenario: MSC ohne Schalter

- **WHEN** `allow_commands = false` gilt und eine MSC-Go-Zuordnung trifft
- **THEN** wird das Ethernet-MSC-Paket trotzdem gesendet

### Requirement: Dry-Run

Im Dry-Run MUST der Empfänger weiter parsen und zuordnen, aber weder MSC-UDP
noch Web-Remote-Kommandos senden. Jede ausgelöste Aktion MUST protokolliert
werden.

#### Scenario: Dry-Run ohne Senden

- **WHEN** der Daemon im Dry-Run läuft und eine gültige MSC- und eine Command-Zuordnung treffen
- **THEN** erscheinen beide Aktionen im Log und es geht weder UDP noch ein Kommando-Frame raus

### Requirement: Aktivitätslog

Jede ausgelöste Zuordnung SHALL im Aktivitätslog mit Quelle `osc` erscheinen,
einschließlich Adresse und gewähltem Zielweg.

#### Scenario: Treffer sichtbar

- **WHEN** eine MSC-Zuordnung ausgelöst wird
- **THEN** enthält das Aktivitätslog einen Eintrag mit Quelle `osc` und dem MSC-Ziel

### Requirement: MSC-Schalter

Solange `osc.msc.enabled` aus ist, MUST kein MSC-Paket gesendet werden.
Befehlszeilen MUST davon unberührt bleiben.

#### Scenario: MSC aus

- **WHEN** `osc.msc.enabled` aus ist und `/cue/35/start` ankommt
- **THEN** geht kein MSC-Paket raus

### Requirement: Protokolle

`osc.msc.protocols` SHALL `qlab` und `cue` akzeptieren. `osc.msc.mode` SHALL
`cue` oder `exec_page` sein. Die Cue-Nummer MUST aus der OSC-Nachricht kommen.
Im Modus `cue` MUST das Paket keinen Executor enthalten. Im Modus `exec_page`
MUST ein Adresssegment `exec.page` (Beispiel `/exec/5.1/cue/12/start`) als
Exec.Page ins Paket. Befehlszeilen bleiben explizite `via = command`-Zeilen.
Pixera, disguise und Resolume MUST NOT als Protokoll mitgeliefert werden.

#### Scenario: QLab startet den Cue aus der Nachricht

- **WHEN** `enabled` an ist, `mode` `cue` ist, `protocols` `qlab` enthält und `/cue/35/start` ankommt
- **THEN** geht MSC Go nur für Cue 35 raus, ohne Executor und ohne Seite

#### Scenario: Exec.Page aus der Adresse

- **WHEN** `enabled` an ist, `mode` `exec_page` ist und `/exec/5.1/cue/35/start` ankommt
- **THEN** geht MSC Go für Cue 35 an Executor 5, Seite 1

#### Scenario: QLab Pause

- **WHEN** die QLab-Übersetzung Pause abbildet
- **THEN** ist das MSC-Kommando Stop

#### Scenario: Cue-Nummer

- **WHEN** `protocols` `cue` enthält und `/cue/12/go` ankommt
- **THEN** geht MSC Go nur für Cue 12 raus, ohne Executor und ohne Seite

#### Scenario: Befehlszeile bleibt explizit

- **WHEN** eine Zeile `/cmd` mit `via = command` und Text `$1` konfiguriert ist
- **THEN** löst nur diese Zeile den Befehl aus, nicht ein MSC-Protokoll

#### Scenario: Keine erfundenen Medienserver

- **WHEN** die Protokolle angeboten werden
- **THEN** erscheinen weder Pixera noch disguise noch Resolume
