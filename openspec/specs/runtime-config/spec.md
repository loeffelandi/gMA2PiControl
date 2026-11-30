# runtime-config Specification

## Purpose
Wendet validierte Konfigurationsänderungen im laufenden Betrieb atomar an, ohne
den Daemon oder die systemd-Unit neu zu starten, und schützt dabei gehaltene
Tasten, laufende Encoder-Deltas und die MA2-Session vor inkonsistenten
Zwischenzuständen.

## Requirements

### Requirement: Validierung vor dem Anwenden

Jede Konfigurationsänderung SHALL vor dem Schreiben, vor dem Einfrieren der
Eingaben und vor dem Anwenden validiert und bei geänderten MA2-Zugangsdaten
getestet werden. Während des Verbindungstests MUST die aktive
Eingabeverarbeitung weiterlaufen; bei Fehlern bleibt die laufende Session ohne
Unterbrechung unverändert.

#### Scenario: Ungültige Änderung wird abgelehnt

- **WHEN** eine Änderung mit Wheel 11 oder einer unbekannten Hardkey-Referenz angewendet werden soll
- **THEN** antwortet die API mit einem Validierungsfehler und die bisherige Konfiguration bleibt vollständig aktiv

#### Scenario: Gültige Änderung wird angenommen

- **WHEN** eine schemakonforme Änderung angewendet wird
- **THEN** wird sie validiert, gespeichert und als neue aktive Generation gemeldet

#### Scenario: Fehlgeschlagener Verbindungstest blockiert keine Eingaben

- **WHEN** ein Apply mit unerreichbarem MA2-Host geprüft wird, während Tasten
  oder Encoder bedient werden
- **THEN** laufen die Live-Eingaben auf der bestehenden Session ohne Pause weiter

### Requirement: Atomares Schreiben und Backup

Die Konfiguration SHALL in eine temporäre Datei im Zielverzeichnis geschrieben,
synchronisiert und anschließend atomar ersetzt werden. Vor jedem Ersetzen MUST
die bisherige Datei als Backup erhalten bleiben. Ein Abbruch während des
Schreibens darf weder eine halbe Datei noch einen Verlust der alten
Konfiguration verursachen; Kommentare und Formatierung MUST mit `tomlkit`
erhalten bleiben.

#### Scenario: Abbruch vor dem Ersetzen

- **WHEN** der Prozess zwischen temporärer Datei und atomarem Ersetzen beendet wird
- **THEN** ist die bisherige Konfiguration unverändert und vollständig lesbar

#### Scenario: Kommentare bleiben erhalten

- **WHEN** eine Konfiguration mit Kommentaren über die API geändert wird
- **THEN** enthält die gespeicherte Datei weiterhin die Kommentare an den unveränderten Stellen

#### Scenario: Backup der Vorgängerversion

- **WHEN** eine neue Konfiguration erfolgreich ersetzt wurde
- **THEN** liegt die vorherige Version als Backup vor und ist über die Oberfläche wiederherstellbar

### Requirement: Freigabe gehaltener Tasten vor dem Tausch

Unmittelbar vor dem Aktivieren einer getesteten Konfiguration SHALL der Daemon
`MappingEngine` und `PlaybackRouter` einfrieren, alle gehaltenen Hardkeys,
Encoder-Klicks und Playback-Buttons umgekehrt freigeben, offene Encoder-Deltas
verwerfen und die Release-Frames unter der bisherigen Konfiguration absenden,
bevor `apply_config` oder `reconnect` läuft.

#### Scenario: Apply bei gehaltener MA-Taste

- **WHEN** MA und Store (oder ein Executor-Button) gehalten werden und eine neue
  Konfiguration aktiviert wird
- **THEN** werden die Release-Frames in umgekehrter Reihenfolge noch vor dem
  Konfigurations- beziehungsweise Session-Wechsel abgesetzt

#### Scenario: Offener Encoder-Delta

- **WHEN** beim Apply noch ein akkumulierter Encoder-Delta aussteht
- **THEN** wird dieser Delta verworfen und nicht mit der neuen Auflösung oder dem neuen Ziel gesendet

### Requirement: Mapping-Tausch ohne Replay

Nach erfolgreichem Apply SHALL jedes neu eintreffende Eingabeereignis das neue
Mapping verwenden. Bereits gesendete Frames MUST NOT rückgängig gemacht oder
nachträglich wiederholt werden; es findet kein Replay alter Presses statt.

#### Scenario: Taste wird neu zugewiesen

- **WHEN** die Fix-Taste von „Fix“ auf „Store“ umgemappt und die Konfiguration angewendet wird
- **THEN** sendet der nächste Tastendruck „Store“ und nicht erneut „Fix“

#### Scenario: Kein Replay nach dem Tausch

- **WHEN** vor dem Apply eine Taste gedrückt war und danach eine andere Taste gedrückt wird
- **THEN** wird nur die neue Taste gesendet und die alte nicht erneut ausgelöst

### Requirement: Zugangsdaten ändern und Reconnect

Änderungen an Host, Port, Pfad, Benutzername oder Passwort SHALL vor dem Apply
durch einen erfolgreichen Verbindungstest bestätigt werden. Bei Erfolg MUST die
alte Session sauber geschlossen und eine neue aufgebaut werden; bei Fehler MUST
das Apply abgelehnt werden und die alte Konfiguration aktiv bleiben. Reine
Mapping-Änderungen dürfen die bestehende Session nicht unterbrechen.

#### Scenario: Neuer Host mit gültigen Daten

- **WHEN** der Host geändert wird und der Verbindungstest erfolgreich ist
- **THEN** wird die alte Session geschlossen, die neue Konfiguration aktiviert und eine Session zum neuen Host aufgebaut

#### Scenario: Falsches Passwort beim Apply

- **WHEN** ein neues Passwort den Verbindungstest nicht besteht
- **THEN** wird das Apply abgelehnt und die bisherige Konfiguration und Session bleiben unverändert

#### Scenario: Nur Mapping geändert

- **WHEN** ausschließlich Tasten- oder Encoder-Mapping geändert wird
- **THEN** bleibt die bestehende MA2-Session verbunden und wird nicht neu aufgebaut

### Requirement: Ein Apply gleichzeitig

Es SHALL höchstens ein Apply gleichzeitig laufen. Ein zweiter Aufruf während
eines laufenden Apply MUST abgelehnt oder bis zum Abschluss zurückgestellt
werden. Nach erfolgreichem Apply MUST die API eine neue Konfigurationsgeneration
melden.

#### Scenario: Zwei gleichzeitige Apply-Aufrufe

- **WHEN** zwei Clients nahezu gleichzeitig eine Änderung anwenden wollen
- **THEN** wird genau eine Änderung übernommen und der zweite Aufruf erhält eine eindeutige Ablehnung oder wartet auf den Abschluss

#### Scenario: Generation steigt

- **WHEN** ein Apply erfolgreich abgeschlossen ist
- **THEN** ist die gemeldete Konfigurationsgeneration um eins höher als vorher

### Requirement: Kein Dienstneustart

Ein Apply SHALL den Daemon-Prozess und die systemd-Unit weiterlaufen lassen. Die
Prozess-ID MUST unverändert bleiben und der Dienst MUST NOT neu gestartet
werden.

#### Scenario: Mapping-Änderung ohne Neustart

- **WHEN** eine Mapping-Änderung angewendet wird
- **THEN** bleibt die Prozess-ID gleich, die Unit läuft weiter und die Änderung ist sofort aktiv

#### Scenario: Kein systemd-Eingriff

- **WHEN** ein Apply über die Oberfläche ausgelöst wird
- **THEN** erscheint im Journal kein neuer Dienststart und die Laufzeit der Unit wird nicht zurückgesetzt

### Requirement: Verbindungsfehler nach erfolgreichem Apply

Scheitert die Verbindung nach einem erfolgreichen Apply, MUST die neue
Konfiguration aktiv bleiben, der Fehler im Status sichtbar sein und der normale
Reconnect mit Backoff greifen. Ein automatisches Zurückrollen auf die alte
Konfiguration darf nicht stattfinden, weil die Zugangsdaten zuvor getestet
wurden.

#### Scenario: onPC nach Apply nicht erreichbar

- **WHEN** die Konfiguration erfolgreich angewendet wurde und die onPC danach ausfällt
- **THEN** bleibt die neue Konfiguration aktiv, die Oberfläche zeigt „getrennt“ und der Daemon versucht den Reconnect mit Backoff

#### Scenario: Wiederherstellung über Backup

- **WHEN** der Benutzer nach einem fehlgeschlagenen Verbindungsaufbau ein älteres Backup wiederherstellt
- **THEN** wird dieses validiert, angewendet und der Verbindungsaufbau mit den alten Daten erneut versucht

### Requirement: Hilfsdienste folgen der aktiven Konfiguration

Nach einem erfolgreichen Apply SHALL jeder Hilfsdienst ohne Neustart mit der
neuen Konfiguration arbeiten: Eingabegeräte, Executor-Feedback, beide
Learn-Modi, `[led]`, `logging.level`, `keepalive_interval` und `[osc]`. Wird
`led.enabled` umgeschaltet oder ändern sich `[led]`-Werte, MUST die ASL-LED-
Ausgabe zur Laufzeit aktiviert, deaktiviert (`DISABLE` senden) oder aktualisiert
werden.

#### Scenario: Learn-Sitzung nach Apply

- **WHEN** eine Konfiguration angewendet wird und danach eine Learn-Sitzung
  eine Eingabe auflöst
- **THEN** verwendet die Auflösung die neue Konfiguration

#### Scenario: LED zur Laufzeit aktiviert

- **WHEN** der Daemon mit `led.enabled = false` gestartet wurde und ein Apply
  `led.enabled = true` setzt und das Gerät vorhanden ist
- **THEN** aktiviert die LED-Ausgabe den Modus innerhalb eines Prüfintervalls
  ohne Neustart

#### Scenario: LED zur Laufzeit deaktiviert

- **WHEN** die LED-Ausgabe aktiv ist und ein Apply `led.enabled = false` setzt
- **THEN** sendet sie die Abschaltsequenz (`DISABLE`) und der Client nutzt keine
  Modus-LED mehr

#### Scenario: Geänderte LED-, Log- und Keepalive-Einstellungen

- **WHEN** ein Apply Farben/Noten in `[led]`, `logging.level` oder
  `keepalive_interval` ändert
- **THEN** werden LED-Anzeige, Root-Logger und Keepalive-Takt ohne Neustart
  aktualisiert

#### Scenario: OSC folgt dem Apply

- **WHEN** ein Apply `[osc]` ändert
- **THEN** arbeitet der Empfänger ohne Neustart mit der neuen Konfiguration

### Requirement: Vollständiger Shutdown

Beim Beenden des Daemons SHALL jeder gestartete Hintergrund-Task einschließlich
des Geräte-Learn-Tasks (vor `engine.cleanup()`) abgebrochen und erwartet sowie
alle offenen Event-Stream-Verbindungen geschlossen werden. Ein Task MUST NOT
nach der Rückkehr von `run_daemon()` weiterlaufen.

#### Scenario: Stop-Signal beendet alle Tasks

- **WHEN** der Daemon `SIGTERM` erhält
- **THEN** sind alle `ma2pi-*`-Tasks beendet, bevor `run_daemon()` mit `0`
  zurückkehrt

### Requirement: Endliche Zahlenwerte, Bank-Hardkeys und konsistente Dateipfade

Die Validierung SHALL `NaN` und `±Infinity` ablehnen und Bank-Hardkeys im
LUA-Modus gegen `[hardkeys]` prüfen. `ConfigStore` MUST beim Start von
`/etc/ma2pi/config.toml` migrieren, abweichende `--config`-Dateinamen stützen,
Passwortänderungen bei Schreibfehlern zurückrollen und gleichsekündige Backups
chronologisch rotieren.

#### Scenario: `NaN` oder `inf` wird abgelehnt

- **WHEN** eine Konfiguration `nan` oder `inf` enthält
- **THEN** lehnt die Validierung sie unter Nennung des Feldes ab

#### Scenario: Mehrere Backups in derselben Sekunde

- **WHEN** in derselben Sekunde mehrere Änderungen gespeichert werden
- **THEN** behält `rotate_backups` die neuesten Stände und löscht die ältesten

### Requirement: Sauberer Resolver-Lebenszyklus, Sende-Timeout und Quote-Redaction

`ScreenHelper` SHALL laufende asynchrone Namensauflösungen referenzieren, den
zuletzt angeforderten Screen koaleszieren und offene Auflösungen in `close()`
abbrechen, ohne geschlossene Sockets neu zu öffnen. Der Event-Stream MUST
blockierende WebSocket-Schreibvorgänge zeitlich begrenzen beziehungsweise bei
gesetztem `dropped`-Signal abbrechen, und die Log-Redaction MUST auch maskierte
Anführungszeichen (`\"`, `\'`) innerhalb geheimer Werte vollständig schwärzen.

#### Scenario: ScreenHelper wird während laufender DNS-Auflösung geschlossen

- **WHEN** `ScreenHelper.close()` aufgerufen wird, während `getaddrinfo` noch
  läuft
- **THEN** wird die Auflösung abgebrochen und es bleibt kein offener UDP-Socket
  zurück

### Requirement: Backup und Wiederherstellung als Dateisatz

Besteht die Konfiguration aus Hauptdatei und Profildateien, SHALL jedes Backup
alle Dateien als zusammengehörigen Satz enthalten. Eine Wiederherstellung MUST
den gesamten Satz ersetzen und Profildateien entfernen, die im Backup nicht
enthalten sind. Ein Backup aus einer einzelnen Datei MUST weiterhin
wiederherstellbar bleiben.

#### Scenario: Backup eines Dateisatzes

- **WHEN** eine Änderung an einer Profildatei angewendet wird
- **THEN** liegt der vollständige vorherige Satz aus Hauptdatei und allen Profildateien als ein Backup vor

#### Scenario: Wiederherstellung ersetzt den Satz

- **WHEN** ein Backup wiederhergestellt wird, das eine Profildatei weniger enthält als der aktive Satz
- **THEN** ist danach genau der Satz des Backups aktiv, und die überzählige Profildatei ist entfernt, nachdem der vorherige Satz gesichert wurde

#### Scenario: Altes Einzeldatei-Backup

- **WHEN** ein vor der Aufteilung erstelltes Einzeldatei-Backup wiederhergestellt wird
- **THEN** wird es validiert und aktiviert, ohne dass doppelte Profil-Definitionen entstehen

### Requirement: Schreibreihenfolge bei mehreren Dateien

Ändert ein Apply mehrere Dateien, MUST jede Datei einzeln atomar ersetzt werden,
Profildateien vor der Hauptdatei, und vorher MUST der vollständige alte Satz als
Backup vorliegen. Bleibt nach einem Abbruch ein ungültiger Zwischenstand, MUST
der Start ihn mit Dateinamen melden, und das letzte gute Backup MUST
wiederherstellbar bleiben.

#### Scenario: Abbruch zwischen zwei Dateien

- **WHEN** der Prozess nach dem Ersetzen einer Profildatei und vor dem Ersetzen der Hauptdatei beendet wird
- **THEN** ist jede einzelne Datei vollständig lesbar, und das Backup des alten Satzes liegt vor

#### Scenario: Ungültiger Zwischenstand beim Start

- **WHEN** der Daemon nach einem solchen Abbruch eine Konfiguration mit Querverweis-Fehler findet
- **THEN** meldet er den Fehler mit Dateiname und startet nicht mit teilweise angewendeten Daten

#### Scenario: Nur eine Datei betroffen

- **WHEN** ein Apply nur die Hauptdatei ändert
- **THEN** werden die Profildateien nicht neu geschrieben

### Requirement: Schlüssel der Software-Bänke

`[mapping.device_banks.<device>]` SHALL `software_banks` (Bool, Default
`false`) und `hardware_bank` (Banknummer, Default erste Bank des Profils)
akzeptieren. `software_banks = true` MUST ein Profil mit mindestens zwei Bänken
verlangen; `hardware_bank` MUST im Profil existieren. Verstöße MUST mit Gerät
und Feld abgelehnt werden.

#### Scenario: Gültige Software-Bänke

- **WHEN** das ENC-Profil 16 Bänke hat und `software_banks = true`, `hardware_bank = 1` gesetzt sind
- **THEN** ist die Konfiguration gültig

#### Scenario: Profil ohne Bänke

- **WHEN** `software_banks = true` für ein Gerät gesetzt ist, dessen Profil keine Bänke definiert
- **THEN** lehnt `--check-config` ab und nennt `software_banks`

#### Scenario: hardware_bank außerhalb des Profils

- **WHEN** `hardware_bank = 5` gesetzt ist und das Profil nur die Bänke 1–4 definiert
- **THEN** lehnt `--check-config` ab und nennt `hardware_bank`

### Requirement: Schlüssel der Bank-Umschaltung

`[mapping.bank_select]` SHALL `modifier` (Control aus `[mapping.modifiers]`
oder leer, Default leer) und `assign` (Array of Tables mit `control`, `device`,
`bank`) akzeptieren. Die Prüfung MUST unbekannte Controls und Modifier, Geräte
ohne `software_banks`, Bänke außerhalb des Profils, doppelte
`(control, device)`-Zeilen und einen Modifier, der zugleich als `control`
vorkommt, mit Feldpfad ablehnen.

#### Scenario: Gültige Umschaltung

- **WHEN** `modifier = "ma"` und vier Zeilen `u1`–`u4` → `midicraft-enc` Bank 1–4 gesetzt sind
- **THEN** ist die Konfiguration gültig

#### Scenario: Gerät ohne Software-Bänke

- **WHEN** eine Zeile ein Gerät ohne `software_banks = true` nennt
- **THEN** lehnt `--check-config` ab und nennt `mapping.bank_select.assign[<i>].device`

#### Scenario: Doppelte Zeile

- **WHEN** zwei Zeilen `u1` → `midicraft-enc` enthalten
- **THEN** lehnt `--check-config` ab und nennt beide Zeilen

### Requirement: Schlüssel der Bank-Anzeige

`[feedback]` SHALL `bank_indicator_ms` (ganze Zahl 0–10000, Default 2000) und
`bank_indicator_color` (Palettenname, Default `magenta`) akzeptieren. Werte
außerhalb des Bereichs und unbekannte Farbnamen MUST mit Feldpfad abgelehnt
werden.

#### Scenario: Ungültige Farbe

- **WHEN** `bank_indicator_color = "foo"` gesetzt ist
- **THEN** lehnt `--check-config` ab und nennt `feedback.bank_indicator_color`

#### Scenario: Ungültige Dauer

- **WHEN** `bank_indicator_ms = 20000` gesetzt ist
- **THEN** lehnt `--check-config` ab und nennt `feedback.bank_indicator_ms`

### Requirement: Veraltetes refresh_interval_ms

`[profiles.<id>.led_feedback] refresh_interval_ms` SHALL weiter gelesen und
auf seinen bisherigen Bereich geprüft, aber nicht mehr angewendet werden. Beim
Laden MUST `ma2pi` je Profil höchstens eine Warnung protokollieren. Der Katalog
MUST das Feld als veraltet kennzeichnen, und beim nächsten Speichern des
Profils MUST es entfallen.

#### Scenario: Alte Konfiguration auf dem Pi

- **WHEN** ein Profil `refresh_interval_ms = 1500` enthält
- **THEN** startet der Daemon, protokolliert eine Warnung und sendet keine Auffrisch-Frames

#### Scenario: Speichern entfernt den Schlüssel

- **WHEN** das Profil über die Oberfläche gespeichert wird
- **THEN** enthält die geschriebene Datei `refresh_interval_ms` nicht mehr

### Requirement: Mitgelieferte Bank-Umschaltung am Gerät

Die mitgelieferte `config.toml` SHALL `asl_button_3` in `[mapping.modifiers]` mit
`hardkey = "NIPPLE"` führen (nicht in `[mapping.keys]`), `[mapping.bank_select]`
`modifier = "asl_button_3"` setzen und für `midicraft-enc` die Zeilen
U1–U4 → Bank 1–4 sowie `mc_row1_n`, `mc_row2_n` und `mc_row3_n` → Bank n
(n = 1–5) enthalten. Die Konfigurationsprüfung MUST diese Datei annehmen und die
Nipple-LED MUST den Modifier weiter als NIPPLE-Taste erkennen.

#### Scenario: Gültige mitgelieferte Konfiguration

- **WHEN** die mitgelieferte `config.toml` mit `--check-config` geprüft wird
- **THEN** ist sie gültig, und `resolved_bindings` nennt `asl_button_3` als Nipple-Control

#### Scenario: Spaltentaste ohne Modifier

- **WHEN** ohne gehaltenen Modifier `mc_row3_2` gedrückt wird
- **THEN** läuft die Taste wie vor dieser Änderung in Playback-Router und Mapping, und die Bank ändert sich nicht

#### Scenario: Spaltentaste mit Modifier

- **WHEN** der Modifier gehalten und `mc_row2_4` gedrückt wird
- **THEN** ist die aktive Bank von `midicraft-enc` 4, und die Taste erreicht weder Playback-Router noch Mapping

#### Scenario: MA schaltet nicht mehr

- **WHEN** MA gehalten und U2 gedrückt wird
- **THEN** ändert sich die aktive Bank nicht

### Requirement: Abschnitt MCP

Die Konfiguration SHALL den Abschnitt `[mcp]` mit `write` (Bool, Default
`false`), `allow_commands` (Bool, Default `false`) und `token` (leer oder
mindestens 16 Zeichen) akzeptieren. Änderungen an `[mcp]` MUST ohne
Dienstneustart wirken. Ein Token kürzer als 16 Zeichen MUST mit Feldpfad
abgelehnt werden.

#### Scenario: Defaults

- **WHEN** `[mcp]` fehlt
- **THEN** gilt `write = false`, `allow_commands = false` und kein Token; Lesewerkzeuge funktionieren, Schreibwerkzeuge lehnen ab

#### Scenario: Schreiben einschalten

- **WHEN** `mcp.write = true` gesetzt und angewendet wird
- **THEN** akzeptieren die Schreibwerkzeuge gültige Aufrufe ohne Dienstneustart

#### Scenario: Befehle ohne Schreiben

- **WHEN** `mcp.allow_commands = true` und `mcp.write = false` gelten
- **THEN** ist die Konfiguration gültig und Schreibwerkzeuge lehnen weiterhin ab

#### Scenario: Token zu kurz

- **WHEN** `mcp.token` mit weniger als 16 Zeichen gesetzt wird
- **THEN** lehnt die Validierung mit Pfad `mcp.token` ab

#### Scenario: Token leer

- **WHEN** `mcp.token = ""` gesetzt wird
- **THEN** ist die Konfiguration gültig und kein Token verlangt

### Requirement: Aktivierungsfehler bleiben ein fehlgeschlagenes Apply

Nach dem Tausch der Konfiguration SHALL jeder registrierte Aktivierungsschritt
und die Übernahme in die laufende MA-Session ausgeführt werden, auch wenn ein
früherer Schritt fehlschlägt. Schlägt mindestens einer fehl, MUST der
Apply-Aufruf mit einem Fehler enden und MUST NOT die neue Konfiguration als
erfolgreich angewendet melden.

#### Scenario: Ein Schritt fehlschlägt, der nächste läuft

- **WHEN** beim Aktivieren ein Aktivierungsschritt fehlschlägt und ein weiterer
  registriert ist
- **THEN** wird der weitere Schritt ausgeführt und der Apply-Aufruf meldet
  einen Fehler

#### Scenario: MA-Session übernimmt die Konfiguration nicht

- **WHEN** die Konfiguration getauscht ist und die Übernahme in die laufende
  MA-Session fehlschlägt
- **THEN** meldet der Apply-Aufruf einen Fehler und nicht einen erfolgreichen
  Apply

### Requirement: Passwort-Kopien rotieren getrennt

Zeitgestempelte Kopien der Passwortdatei im Backup-Verzeichnis SHALL in einem
eigenen Kontingent rotieren. Sie MUST NOT die Zahl der wiederherstellbaren
Konfigurations-Backups verringern und MUST NOT in der Backup-Liste der
Oberfläche erscheinen.

#### Scenario: Passwort-Kopie verdrängt kein Konfigurations-Backup

- **WHEN** das Kontingent der Konfigurations-Backups voll ist, eine
  Passwort-Kopie im selben Verzeichnis liegt und eine weitere Konfiguration
  gesichert wird
- **THEN** bleibt die Zahl der wiederherstellbaren Konfigurations-Backups
  gleich und die Passwort-Kopie belegt keinen dieser Plätze

#### Scenario: Alte Passwort-Kopien fallen heraus

- **WHEN** mehr Passwort-Kopien vorliegen, als ihr Kontingent erlaubt
- **THEN** werden die ältesten Passwort-Kopien gelöscht und kein
  Konfigurations-Backup


### Requirement: Abschnitt OSC

Die Konfiguration SHALL `[osc]` akzeptieren: `enabled` (Bool, Default
`false`), `bind` (Default `0.0.0.0`), `port` (Default `8000`),
`allow_commands` (Default `false`), optional `[osc.msc]` (`enabled` Default
`false`, `host` nullable, `port` 6000–6100, Default `6004`, `mode` `cue`
oder `exec_page`, `protocols` aus `qlab` und `cue`) und `[[osc.routes]]`.
Unbekannte Schlüssel MUST abgelehnt werden. Fehlt `[osc]`, bleibt der
Empfänger aus.

#### Scenario: MSC aus

- **WHEN** `osc.msc.enabled = false` und eine MSC-Zeile konfiguriert ist
- **THEN** ist die Konfiguration gültig und es wird kein MSC-Paket gesendet

#### Scenario: Defaults

- **WHEN** `[osc]` fehlt
- **THEN** gilt `enabled = false`, Port `8000`, Bind `0.0.0.0`, `allow_commands = false` und kein Lauschen

#### Scenario: MSC-Port ungültig

- **WHEN** `osc.msc.port = 5999` gesetzt wird
- **THEN** lehnt die Validierung mit Pfad `osc.msc.port` ab

#### Scenario: Unbekannter Schlüssel

- **WHEN** unter `[osc]` ein unbekannter Schlüssel steht
- **THEN** lehnt die Validierung ab

#### Scenario: Leere Zuordnungsliste

- **WHEN** `enabled = true` und `[[osc.routes]]` leer ist
- **THEN** ist die Konfiguration gültig und der Empfänger lauscht, sendet aber nichts

### Requirement: OSC folgt der aktiven Konfiguration

Nach einem erfolgreichen Apply SHALL der OSC-Empfänger ohne Neustart der neuen
Konfiguration folgen: `enabled`, Bind, Port, MSC-Ziel und die Zuordnungsliste.
Ein Wechsel von Bind oder Port MUST den Socket schließen und neu öffnen.

#### Scenario: OSC zur Laufzeit eingeschaltet

- **WHEN** der Daemon mit `osc.enabled = false` gestartet wurde und ein Apply
  `osc.enabled = true` setzt
- **THEN** lauscht der Empfänger auf dem konfigurierten Port ohne Neustart

#### Scenario: OSC-Zuordnungen nach Apply

- **WHEN** ein Apply die Liste `[[osc.routes]]` ändert, während der Empfänger an ist
- **THEN** verwenden nachfolgende OSC-Nachrichten die neue Liste ohne Neustart

#### Scenario: Portwechsel ohne Neustart

- **WHEN** ein Apply `osc.port` ändert, während der Empfänger an ist
- **THEN** lauscht er danach nur noch auf dem neuen Port


### Requirement: Abschnitt osc.out

Die Konfiguration SHALL `[osc.out]` akzeptieren: `enabled` (Default
`false`), `port` (Default `6005`, nur 6000–6100), `mode` (`cue`,
`exec_page` oder `addresses`), `protocols` aus `qlab` und `cue`, `[[osc.out.targets]]` mit
`host` und `port` (1–65535, Broadcast-Host erlaubt) und
`[[osc.out.messages]]` mit `executor` (`Seite.Executor`, etwa `11.2`) und
`address` (beginnt mit `/`). Unbekannte Schlüssel und ein doppelter
Executor MUST abgelehnt werden.

#### Scenario: Defaults

- **WHEN** `[osc.out]` fehlt
- **THEN** gilt `enabled = false`, Port `6005`, `mode = cue` und keine Ziele

#### Scenario: Lauschport ungültig

- **WHEN** `osc.out.port = 53000` gesetzt wird
- **THEN** lehnt die Validierung mit Pfad `osc.out.port` ab

#### Scenario: Broadcast-Ziel gültig

- **WHEN** ein Ziel `host = 255.255.255.255` und `port = 53000` gesetzt wird
- **THEN** ist die Konfiguration gültig

#### Scenario: Adresse ohne Schrägstrich

- **WHEN** eine freie Adresse nicht mit `/` beginnt
- **THEN** lehnt die Validierung ab

#### Scenario: Unbekannter Schlüssel

- **WHEN** unter `[osc.out]` ein unbekannter Schlüssel steht
- **THEN** lehnt die Validierung ab

### Requirement: Ausgang folgt dem Apply

Nach einem Apply SHALL der Ausgang ohne Neustart lauschen, schweigen oder die
neuen Ziele und freien Adressen verwenden.

#### Scenario: Zur Laufzeit eingeschaltet

- **WHEN** der Daemon mit ausgeschaltetem Ausgang läuft und ein Apply ihn einschaltet
- **THEN** lauscht er auf dem konfigurierten Port, ohne dass der Dienst neu startet

#### Scenario: Ziel nach Apply

- **WHEN** ein Apply die Zielliste ändert
- **THEN** verwendet die nächste Übersetzung nur noch die neue Liste
