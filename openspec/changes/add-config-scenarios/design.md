# Design

## Context

- Konfiguration: eine Hauptdatei (`/var/lib/ma2pi/config.toml`) plus optional ein
  Profilverzeichnis (`profiles_dir`, eine Datei je Profil). `ConfigStore` validiert
  einen Merge-Patch gegen den Ist-Stand (`validate`), schreibt atomar mit Backup
  und Generation (`apply`) und veröffentlicht ein `config`-Ereignis. Für Profile
  gibt es schon Routing in Dateien, eine Schreibreihenfolge bei mehreren Dateien
  und Backup/Wiederherstellung als Dateisatz (`device-profile-files`,
  `runtime-config`).
- Die Abschnitte, die zu „Belegung und Verdrahtung“ gehören, sind heute Teil der
  Hauptdatei: `[mapping]` (zwölf Unterschlüssel), `[graphs.*]`, `[graph]`, `[led]`.
  Die Laufzeit, die Oberfläche, MCP und der Validator lesen sie als
  `config.mapping`, `config.graphs`, `config.graph`, `config.led`.
- Das Standard-Szenario ist ein impliziter, schreibgeschützter Graph
  (`standard_scenarios = "on"`: eingebaute Logik erledigt Screen-Modus, LEDs und
  Bank-Umschaltung; der Graph wird nur angezeigt). Mit `"off"` und einer Kopie in
  `[graphs.<id>]` lässt es sich umbauen („Zum Bearbeiten übernehmen“).
- Praxisbefund: Ein eigener Graph, der Tasten des Standard-Szenarios übernimmt,
  sieht sie nie; entfernt man die Belegung, ist die Taste tot.
- Die Laufzeit kennt bereits den Tausch der Konfiguration ohne Neustart:
  gehaltene Tasten freigeben, Mapping tauschen ohne Replay, MIDI-Remotes
  abgleichen, Graph-Laufzeit neu laden, LEDs neu senden.

## Goals / Non-Goals

**Goals:**

- Ein Szenario ist eine austauschbare Einheit aus Belegung, Verdrahtung und
  Standard-Logik; genau eines wirkt.
- Alles unterhalb der Konfiguration (Engine, Graph-Laufzeit, Oberfläche, MCP)
  bleibt unverändert; es sieht weiter eine einzige wirksame Konfiguration.
- Bestehende Installationen laufen ohne Eingriff weiter; die Umwandlung ist
  optional, verlustfrei und mit Backup.

**Non-Goals:**

- Szenarien mit eigenen Geräten, Profilen, MA-Verbindung oder Netzwerk.
- Wechsel per Taste am Gerät, Zeitpläne, Szenario-Import und -Export.
- Das mitgelieferte Szenario in Graphenform vorzuhalten (siehe Entscheidung 4).
- Warnung bei doppelt übernommenen Tasten innerhalb eines Szenarios.

## Decisions

### 1. Eine Datei je Szenario in `scenarios_dir`

Wie bei Profilen: Verzeichnis relativ zur Hauptdatei (`scenarios.d/`), Dateiname =
Kennung, Abschnitte `[scenario]` (Titel) sowie `[mapping]`, `[graph]`,
`[graphs.<id>]`, `[led]`. Alles andere wird mit Dateiname abgelehnt.

*Alternativen:* Szenarien als Abschnitte in der Hauptdatei (`[scenarios.x.mapping]`)
macht die Datei groß, vermischt Hardware- und Szenario-Konfiguration und erschwert
das Routing; vollständige Konfigurationskopien je Szenario duplizieren Geräte,
Profile und Zugangsdaten. Die Dateiform folgt dem vorhandenen Muster und
nutzt dessen Prüfungen, Backups und Schreibreihenfolge.

### 2. Die wirksame Konfiguration bleibt eine einzige `AppConfig`

Der Loader liest die Hauptdatei und die Datei des aktiven Szenarios und fügt deren
Abschnitte in `config.mapping`, `config.graphs`, `config.graph` und `config.led`
ein. Zusätzlich trägt die Konfiguration die Liste der Szenarien (Kennung, Titel)
und die aktive Kennung. Der Rest des Systems merkt von Szenarien nichts. Ohne
`scenarios_dir` entsteht dasselbe Bild aus der Hauptdatei: ein implizites
Szenario `standard`.

*Alternative:* Szenarien als zusätzliche Ebene in der `AppConfig` mit Auswahl an
jedem Verwendungsort. Verworfen: berührt Engine, Validator, Oberfläche und MCP und
bringt keinen Nutzen.

### 3. Patches werden geroutet, nicht neu erfunden

`PUT /api/config` bleibt der einzige Schreibweg. Der Patch wird anhand der
Abschnittsnamen aufgeteilt: Szenarioabschnitte in die Datei des aktiven
Szenarios, der Rest wie bisher. Der Validator prüft den zusammengesetzten
Kandidaten; geschrieben wird atomar in der bestehenden Reihenfolge. `scenario.active`
im Patch ist der Wechsel. Anlegen, Kopieren, Titel, Löschen, Umwandeln und
„Standard wiederherstellen“ sind eigene Endpunkte unter `/api/scenarios`, die
intern denselben Schreibpfad nutzen (Backup, Generation, `config`-Ereignis).

### 4. Das Standard-Szenario ist ein normales Szenario mit eingebauter Logik an

Die mitgelieferte `standard.toml` enthält die bisherigen Belegungsabschnitte der
mitgelieferten `config.toml` und `standard_scenarios = "on"`. Damit bleibt das
Verhalten exakt wie heute. Bearbeitbar ist es auf zwei Wegen: Belegung und
eigene Graphen direkt wie bei jedem Szenario; die eingebaute Logik über
„Zum Bearbeiten übernehmen“, das jetzt innerhalb des Szenarios arbeitet
(Graph unter neuer Kennung speichern und `standard_scenarios = "off"` setzen, ein
Patch in dieselbe Szenariodatei).

*Alternative:* Standard-Szenario schon als sichtbare Graphen speichern. Verworfen
(Entscheidung des Auftraggebers): Der kompilierte Graph hängt von Geräten, Banken
und LED-Noten ab und wäre eine Momentaufnahme, die bei anderen Geräten nicht mehr
passt.

„Standard wiederherstellen“ liest die Vorgabe aus einer mit dem Paket
ausgelieferten Kopie (`ma2pi/defaults/standard.toml`) und ersetzt die
Szenariodatei, nach einem Backup. Passt die Vorgabe nicht zu den vorhandenen
Geräten (unbekannte Controls), lehnt die Validierung ab und nennt die Felder;
der Ist-Stand bleibt.

### 5. Aktivieren nutzt den vorhandenen Tausch

Der Wechsel ist ein Apply mit einem anderen Szenario als Kandidat. Die Laufzeit
gibt gehaltene Tasten und Ausgänge frei (wie beim Mapping-Tausch), baut Engine,
Graph-Laufzeit, Feedback-Ziele und MIDI-Remote-Abgleich neu auf und sendet LEDs
neu. Zustand, der nur im alten Szenario Sinn hat (Modifier, Graph-Zustände),
beginnt neu. Aktive Bänke bleiben, wenn die Bank im neuen Szenario existiert.
Der Abgleich der MIDI-Remotes in der MA läuft wie bei jeder Mapping-Änderung als
Folge des `config`-Ereignisses und kann einige Sekunden dauern.

### 6. Umwandlung bestehender Konfigurationen

Ein Endpunkt zerlegt die Hauptdatei: `scenarios_dir` anlegen, die Abschnitte
`[mapping]`, `[graph]`, `[graphs]`, `[led]` nach `standard.toml` verschieben,
`[scenario] active = "standard"` setzen. Schreiben in der festen Reihenfolge,
Backup zuvor, bei einem Fehler Rücknahme. Eine Probe vergleicht danach die
wirksame Konfiguration vor und nach der Umwandlung; nur bei Gleichheit gilt sie
als erfolgreich.

### 7. Begriffe

Das Wort „Standard-Szenarien“ bezeichnet in Oberfläche und Doku bisher die
eingebaute Logik. Um Verwechslungen zu vermeiden, heißt sie dort künftig
„Eingebaute Standard-Logik“; der Konfigurationsschlüssel
`graph.standard_scenarios` bleibt aus Kompatibilitätsgründen. „Szenario“ meint
nur noch die austauschbare Einheit.

### 8. MCP

Zwei Werkzeuge ergänzen die Liste: `scenario_list` (lesend, immer erlaubt) und
`scenario_activate` (nur mit `mcp.write`, mit `expected_generation`, im Journal).
Die Schreibgrenze des MCP bleibt auf Belegung und Graphen **des aktiven
Szenarios** beschränkt; `scenario.active` ist nur über das Aktivieren-Werkzeug
schreibbar. Antworten der Mapping- und Verdrahtungswerkzeuge nennen die Kennung
des aktiven Szenarios. Voraussetzung: `add-mcp-server` ist archiviert, denn die
Werkzeugliste dort ist auf sechzehn festgelegt.

## API-Vertrag

Alle schreibenden Aufrufe brauchen wie bisher `X-Ma2pi-Request: 1` (und PIN,
falls gesetzt). Alle Fehler: `{"error": "<code>", "detail": "<Text>"}`, bei
Feldfehlern `422 validation_error` mit `field`.

- `GET /api/scenarios` → `200 {"managed": bool, "active": "standard", "generation": n,
  "scenarios": [{"id": "standard", "title": "Standard"}]}`. `managed` ist `false`,
  solange kein `scenarios_dir` gesetzt ist; dann steht genau ein implizites Szenario
  `standard` in der Liste.
- Wechseln: `PUT /api/config` mit `{"scenario": {"active": "<id>"}}` (optional
  `If-Match`). Unbekannte Kennung: `422` mit `field: "scenario.active"`.
- `POST /api/scenarios` mit `{"id": "<kennung>", "title": "<Text>", "copy_from": "<id>"}`
  legt eine Kopie an (`copy_from` fehlt: Kopie des aktiven). `201` mit dem
  `GET`-Körper. Kennung doppelt oder ungültig: `422`/`409 scenario_exists`.
- `PATCH /api/scenarios/<id>` mit `{"title": "<Text>"}` → `200` (`GET`-Körper).
- `DELETE /api/scenarios/<id>` → `200` (`GET`-Körper). Aktives oder letztes
  Szenario: `409 scenario_active` beziehungsweise `409 scenario_last`.
- `POST /api/scenarios/standard/restore` → `200` (`GET`-Körper), danach `config`-Ereignis.
- `POST /api/scenarios/convert` → `200` (`GET`-Körper mit `managed: true`). Ist die
  Konfiguration schon umgewandelt: `409 scenarios_managed`.
- Jede erfolgreiche Änderung erhöht die Generation und sendet das `config`-Ereignis.
- `GET /api/config` enthält zusätzlich `scenario: {"active": "<id>"}` und
  `scenarios_dir` (nur lesbar).

## Risks / Trade-offs

- **Beobachtbare Verzögerung beim Wechsel:** Der MIDI-Remote-Abgleich schreibt per
  Telnet Zuweisungen in die MA (Messung am Pi: einige Sekunden bis zu einer halben
  Minute je nach Menge). → Oberfläche zeigt „Wechsel läuft“; Abgleich ist wie bisher
  eigenständig und wird nicht blockierend gemacht.
- **Zustandsverlust beim Wechsel:** Modifier und Graph-Zustände beginnen neu. →
  gewollt und im Spec festgehalten.
- **Standard wiederherstellen auf anderer Hardware:** Die ausgelieferte Vorgabe passt
  zur mitgelieferten Geräteausstattung. → Validierung lehnt ab und nennt Felder;
  es wird nie ein Teil geschrieben.
- **Schreibreihenfolge bei mehreren Dateien:** Nun kommen Szenariodateien hinzu. →
  bestehende Reihenfolge und Rücknahme erweitern, durch Tests mit Fehlern in jedem
  Schritt abgesichert.
- **Unterbrochener Wechsel durch Stromausfall:** Der Pi wird durch Ziehen des
  Steckers abgeschaltet. → Der Wechsel ist ein einziger atomarer Schreibvorgang
  (`[scenario] active` in der Hauptdatei); davor und danach ist die Konfiguration
  gültig.
- **Mehrere Clients:** Ein Wechsel durch einen Client ändert die Belegung unter dem
  anderen. → `config`-Ereignis lädt Editoren neu; Entwürfe werden mit Hinweis
  verworfen oder per Generation als veraltet erkannt.

## Migration Plan

1. Code ausrollen; Konfigurationen ohne `scenarios_dir` laufen unverändert.
2. Frische Installationen bekommen `scenarios.d/standard.toml` und
   `[scenario] active = "standard"`; `install.sh` überschreibt vorhandene
   Szenariodateien nie.
3. Bestehende Installationen wandeln optional über die Oberfläche um (Backup,
   verlustfrei).
4. Rückweg: Backup wiederherstellen; Szenariodateien liegen im Dateisatz.

## Open Questions

- Soll die Szenario-Auswahl zusätzlich als Text in der Statusseite stehen? Annahme:
  nur Kopfzeile und Einstellungen.
- Soll ein Szenario beim Start auf einer Taste des Geräts angezeigt werden
  (LED)? Annahme: nein, spätere Erweiterung.
