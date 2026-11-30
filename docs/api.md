# gMA2PiControl JSON-API

Die Oberfläche spricht ausschließlich über diese API mit dem Daemon. Alle
Antworten sind JSON; die WebSocket-Verbindung liefert Live-Ereignisse. Die
Referenz beschreibt den Stand dieser Änderung und deckt alle registrierten
Handler ab.

Basis: `http://<pi-adresse>:8080`

## Schreibende Aufrufe

`POST`, `PUT`, `PATCH` und `DELETE` unter `/api/` benötigen:

```http
Content-Type: application/json
X-Ma2pi-Request: 1
```

Einfache Formular-POSTs werden mit `415` oder `403` abgelehnt. Oberfläche und
API können zusätzlich durch eine PIN geschützt werden; die PIN ist
standardmäßig nicht gesetzt. Nur `/api/health`, `/api/version` und die
Auth-Endpunkte sind ohne PIN erreichbar. Die PIN ist ein LAN-Schutz, keine
Internet-Absicherung.

## MCP

`POST /mcp` ist der MCP-Endpunkt für KI-Agenten (Verdrahtung und Belegung lesen,
prüfen, optional speichern). Er gehört nicht zur `/api/`-Fläche: Token, `Content-Type`
und `Origin` prüft die Route selbst; `X-Ma2pi-Request` ist nicht nötig. Details,
Werkzeuge und Schalter: [mcp.md](mcp.md).

## PIN-Anmeldung

Ist eine PIN konfiguriert, zeigt die Oberfläche eine Sperrseite. Nach
erfolgreicher Anmeldung setzt der Daemon ein `HttpOnly`-Cookie (`ma2pi_pin`);
die Session liegt im Speicher und endet beim Dienstneustart. Ohne PIN bleibt
die API offen und die Oberfläche zeigt einen Warnbanner.

### `GET /api/auth/status`

```json
{ "pin_enabled": false, "pin_set": false, "authenticated": true }
```

### `POST /api/auth/login`

```json
{ "pin": "<PIN>" }
```

Bei Erfolg `{"ok": true}` und ein Session-Cookie. Bei falscher PIN `401`
(`pin_invalid`).

### `POST /api/auth/logout`

Löscht die Session und das Cookie.

Alle anderen `/api/`-Pfade liefern ohne gültige PIN `401` mit
`{"error": "pin_required"}`.

## Konfigurations-Patches

`PUT /api/config`, `POST /api/config/validate` und die Wiederherstellung
arbeiten mit einem JSON-Merge-Patch nach RFC 7386:

* Ein Objekt wird rekursiv zusammengeführt.
* `null` entfernt den Schlüssel.
* Arrays werden vollständig ersetzt.

Unveränderte Bereiche und ihre TOML-Kommentare bleiben erhalten. Das Passwort
wird nie gelesen; es kann nur als `ma2.password` geschrieben werden.

## Endpunkte

### `GET /api/health`

```json
{ "status": "ok" }
```

### `GET /api/version`

```json
{ "api": "1", "package": "0.1.0", "ui": "1764...-79463" }
```

Die Oberfläche vergleicht `api` mit ihrer erwarteten Version und zeigt bei einem
Mismatch einen Hinweis. `ui` ist ein Build-Stempel aus `web/dist/index.html`.

### `GET /api/status`

```json
{
  "connected": true,
  "authenticated": true,
  "session": 7,
  "queue_depth": 0,
  "rate": 25.0,
  "screen_mode": false,
  "screen_modifier_held": false,
  "screen_encoder_active": false,
  "bindings": { "momentary": "ma", "fine": "asl_button_2", "nipple": "asl_button_3" },
  "banks": { "midicraft-enc": { "active": 2, "shown": 1 } },
  "frames_sent": 142,
  "last_frame_types": ["keyname", "encoder"],
  "reconnects": 0,
  "last_error": null,
  "generation": 3,
  "busy": false,
  "power": { "enabled": true, "available": true, "combo": true, "state": "idle",
             "confirm_remaining": null, "error": null },
  "activity": {
    "devices": {
      "cherry": { "rx": 120, "tx": 0, "last_rx": 1790000000.12, "last_tx": null },
      "midicraft": { "rx": 34, "tx": 12, "last_rx": 1790000000.9, "last_tx": 1790000000.88 }
    },
    "log": [
      { "seq": 210, "ts": 1790000000.91, "direction": "tx",
        "device": "ma2", "kind": "playbackButton",
        "summary": "playbackButton · page current · executor 1 · button 1" }
    ]
  }
}
```

`screen_mode` ist der feste Screen-Modus, `screen_modifier_held` der gehaltene
momentane Modifier (`mapping.screen_mode.momentary`) und `screen_encoder_active`
der effektive Modus (`screen_mode` oder `screen_modifier_held`); die Modus-LED
folgt dem effektiven Modus. `bindings` nennt je Bindung den aufgelösten Control
(`auto` → Control, `none` → `null`): `momentary`, `fine` (`led.fine_control`) und
`nipple` (`led.nipple_control`). Der Katalog verweist über `binding` darauf.

`banks` nennt je Gerät mit `software_banks = true` die aktive Bank (`active`, mit
der das Mapping arbeitet) und die am Gerät angezeigte (`shown`, Kanal und Noten);
Geräte ohne Software-Bänke fehlen, ohne solche Geräte ist es `{}`.

`power` entspricht `GET /api/power` (siehe unten); `state` ist `idle`, `holding`
(MA + Off gehalten, wartet auf Please) oder `shutting_down`.

`generation` steigt nach jedem erfolgreichen Apply. `busy` ist `true`, während
ein Apply läuft. Zugangsdaten sind nie enthalten.

`activity` zählt RX (vom Gerät gelesen) und TX (zum Gerät geschrieben) seit dem
Prozessstart. Zeitstempel sind Sekunden seit der Epoche. `log` ist ein Ring der
letzten 100 Ereignisse mit monotoner `seq`; Summary-Texte enthalten keine
Kommandotexte oder Zugangsdaten. Frames an onPC erscheinen nur im Log unter der
Kennung `ma2` und zählen nicht als Gerät. Jeder Bankwechsel steht als Eintrag der Art
`bank-change` unter dem Gerät im Log (ohne den Zähler zu erhöhen). Wiederkehrende Polling-Frames
(`playbacksRequest`) werden nicht protokolliert, damit echte Eingaben im Ring
bleiben.

### `GET /api/events` (WebSocket)

Beim Verbinden wird ein `status`-Ereignis gesendet. Danach folgen:

| `type` | Bedeutung |
| --- | --- |
| `status` | Laufzeitstatus, etwa einmal pro Sekunde; enthält den vollständigen Aktivitäts-Ring als Resync |
| `activity` | Neue RX-/TX-Aktivität und aktuelle Zähler, gebündelt höchstens alle 250 ms; höchstens 100 Einträge pro Event |
| `learn` | Learn-Sitzung gestartet, erfasst, abgebrochen oder abgelaufen |
| `device_learn` | Geführte Bank-Learn-Sitzung gestartet, fortgeschritten, pausiert, abgebrochen oder gespeichert |
| `bank` | Aktive Bank eines Geräts mit Software-Bänken wechselte (`device`, `active`, `shown`, `source`: `graph`, `hardware`, `reload` oder `device`) |
| `config` | Konfiguration wurde angewendet (`generation`) |
| `backup` | Backup wurde angelegt |
| `backup_restored` | Backup wurde wiederhergestellt (`id`, `generation`) |
| `graph_signals` | Geänderte Knotenausgänge eines beobachteten Graphen (siehe Signal-Graphen), höchstens zehnmal pro Sekunde |
| `network` | Netzwerkänderung gestartet, bestätigt, zurückgerollt oder fehlgeschlagen (`pending`, `last_result`) |

Beispiel:

```json
{ "type": "learn", "data": {
  "kind": "key", "status": "captured", "control": "fix",
  "device": "cherry", "raw": "KEY_HOME", "direction": 0,
  "detents": 0, "elapsed": 0.42, "timed_out": false
} }
```

```json
{ "type": "activity", "data": {
  "devices": {
    "cherry": { "rx": 121, "tx": 0, "last_rx": 1790000000.95, "last_tx": null }
  },
  "entries": [
    { "seq": 211, "ts": 1790000000.95, "direction": "rx",
      "device": "cherry", "kind": "key",
      "summary": "ch_pg_plus · value 1 · note 42 · bank 1" }
  ]
} }
```

Clients deduplizieren `entries` über `seq` und begrenzen ihren Log-Stand auf 100
Zeilen. Ein `status`-Snapshot ersetzt den lokalen Stand vollständig.

Die Oberfläche verbindet sich nach einer Unterbrechung automatisch neu.

### `GET /api/config`

Liefert die aktive Konfiguration ohne Passwortmaterial. Die Antwort trägt die
aktuelle Konfigurations-Generation als `ETag` (z. B. `"4"`); die Oberfläche
schickt sie beim Schreiben als `If-Match` zurück. Statt `password_file`
und `password_env` erscheint `password_set`:

```json
{
  "schema_version": 1,
  "ma2": {
    "host": "192.168.0.10",
    "port": 80,
    "path": "/?ma=1",
    "username": "ma2pi",
    "password_set": true
  },
  "web": {
    "bind": "0.0.0.0",
    "port": 8080,
    "pin_enabled": true,
    "pin_set": true
  },
  "devices": { "...": {} },
  "profiles": { "...": {} },
  "mapping": {
    "keys": { "fix": { "hardkey": "Fix" } },
    "encoders": [ { "id": 1, "slot": 1 } ]
  }
}
```

### `PUT /api/config`

Validiert, speichert und wendet einen Merge-Patch an. Das Passwort ist optional
und write-only:

```bash
curl -X PUT http://pi:8080/api/config \
  -H 'Content-Type: application/json' \
  -H 'X-Ma2pi-Request: 1' \
  -d '{
    "ma2": { "host": "192.168.0.10", "password": "geheim" },
    "mapping": { "keys": { "fix": { "hardkey": "Store" } } }
  }'
```

Erfolg (`200`):

```json
{ "generation": 4, "config": { "ma2": { "host": "192.168.0.10", "password_set": true } } }
```

Bei geänderten Zugangsdaten wird vorher ein Verbindungstest ausgeführt. Reine
Mapping-Änderungen lassen die laufende Session bestehen.

**Szenario wechseln.** `{"scenario": {"active": "<id>"}}` aktiviert ein
vorhandenes Szenario (optional mit `If-Match`). Die wirksame Belegung und
Verdrahtung kommen danach nur noch aus dieser Datei. Gehaltene Tasten und
Ausgänge des bisherigen Szenarios werden freigegeben, Engine, Graph-Laufzeit,
Feedback-Ziele, MIDI-Remotes und LEDs werden neu aufgebaut. Eine unbekannte
Kennung liefert `422` mit `field: "scenario.active"`; `active` und die Laufzeit
bleiben unverändert. Zwei gleichzeitige Änderungen mit derselben Generation:
eine gilt, die andere ist `412 stale_config`.

**Veraltete Entwürfe (`If-Match`).** Ein `PUT` darf die Generation, auf der der
Client aufgebaut hat, als `If-Match: "<generation>"` mitschicken. Hat sich die
Konfiguration inzwischen geändert, antwortet der Daemon mit `412 stale_config`
und der aktuellen Generation, ohne etwas zu schreiben:

```json
{ "error": "stale_config", "detail": "Konfiguration wurde inzwischen geändert", "generation": 5 }
```

Ein unlesbarer Header ergibt `400 invalid_if_match`. Ohne `If-Match` schreibt der
Aufruf wie bisher bedingungslos; erfolgreiche Antworten tragen die neue
Generation zusätzlich als `ETag`. Der WebSocket meldet jede Änderung mit einem
`config`-Ereignis (`{"generation": n}`); beide Tabs der Oberfläche teilen
dadurch einen Stand.

**Feldfehler.** Ein `422 validation_error` nennt in `field` den Pfad des
fehlerhaften Wertes (z. B. `mapping.playbacks.fix.executor`); die Oberfläche
zeigt die Meldung am betroffenen Eingabefeld.

### `POST /api/config/validate`

Prüft denselben Patch ohne zu schreiben:

```json
{ "valid": true }
```

### `GET /api/config/schema`

Der Feldkatalog: beschreibt jedes in der Oberfläche editierbare Feld, damit
Formulare, Grenzen und Hilfe aus einer Quelle entstehen. Die Antwort hängt
weder von Werten noch von Geräten ab, enthält nie Geheimnisse (weder MA2-Passwort
noch PIN) und ist mit `ETag` und `Cache-Control` cachebar (`If-None-Match` →
`304`). Werte lesen und schreiben bleibt `GET`/`PUT /api/config`.

Top-Level: `version` (Schemaversion), `color_names` (Farbname → Farbindex für
Vorschauen) und `fields`. Jedes Feld hat `path`, `group`, `scope`, `type`,
`default`, `label` und `help`; weitere Schlüssel erscheinen nur, wenn sie
gelten:

| Schlüssel | Bedeutung |
|---|---|
| `scope` | `device` (Geräte-Tab), `mapping` (am Control im Geräte-Tab bzw. am Knoten in der Verdrahtung), `global` (gemeinsamer Abschnitt), `graph` (Knotenparameter, nur im Knotenkatalog) |
| `type` | `integer`, `number`, `boolean`, `text`, `enum`, `color-index`, `control-ref`, `note`, `note-list`, `path`, `number-list`, `page-ref`, `led-level` (Helligkeit 0–127), `device-ref` (Gerätename); ein unbekannter Typ wird schreibgeschützt angezeigt |
| `min`, `max`, `step` | Grenzen, genau so geprüft wie von der Validierung (inklusive) |
| `min_exclusive` | `min` selbst ist ungültig (`> min`) |
| `min_ref` | Pfad eines Feldes, dessen Wert die exklusive Untergrenze bildet (`fast_rate > slow_rate`) |
| `off_value` | zusätzlich gültiger Wert außerhalb des Bereichs (`0` = aus) |
| `enum` | zulässige Werte |
| `unit` | Einheit (`ms`, `s`) |
| `visible_when` | `{key, equals}`: Feld nur anzeigen, solange das Geschwisterfeld diesen Wert hat; der gespeicherte Wert bleibt sonst erhalten |
| `advanced` | selten gebraucht, standardmäßig eingeklappt |
| `restart_required` | wirkt erst nach einem Dienstneustart |
| `nullable` | `null` im Patch entfernt den Schlüssel; es gilt wieder der Default |
| `symbols` / `ref_kind` | bei `control-ref`: zusätzlich erlaubte Werte (`auto`, `none`) und Art des Ziels (`control`, `modifier`); bei `device-ref`: `led` = nur Geräte mit LEDs |
| `led_device` | Gerät, dessen LEDs ein Farb-, Helligkeits- oder LED-Notenfeld meint: Name eines Geschwisterparameters (`device`), `@led` (Gerät der `[led]`-Funktionen) oder `@profile` (Profil im Pfad); die Oberfläche nimmt daraus Palette, Helligkeitsart und Tasten (`led` in `GET /api/devices`) |
| `key_min`, `key_max`, `key_enum` | Bereich beziehungsweise Werte des dynamischen letzten Pfadsegments (`*`) |
| `owner` | LED-Funktion, zu der eine Note gehört (eine Note, eine Funktion) |
| `assignment` | wird über das gemeinsame Zuweisungsmodell bearbeitet, nicht über einen zweiten Schreibpfad |
| `deprecated` | vom Signal-Graphen abgelöst: wird noch gelesen (der Standard-Graph entsteht daraus), aber in keinem Formular als Eingabe angeboten |

`*` im Pfad steht für einen dynamischen Schlüssel (Profilname, Screen-Slot,
Palettenfarbe). Auszug (maßgeblich ist der Test `tests/test_config_schema_api.py`,
der diese Beispiele gegen den Katalog prüft):

<!-- schema-example -->
```json
[
  {
    "path": "led.screen_color",
    "group": "led.mode",
    "scope": "device",
    "type": "color-index",
    "default": 8,
    "label": "Farbe im Screen-Modus",
    "help": "Farbindex der Modus-LED, solange die Encoder Screens steuern.",
    "min": 0,
    "max": 127,
    "led_device": "@led"
  },
  {
    "path": "profiles.*.led_feedback.refresh_interval_ms",
    "group": "profile.led_feedback",
    "scope": "device",
    "type": "integer",
    "default": 0,
    "label": "Auffrischen",
    "help": "Veraltet und ohne Wirkung: Software-Bänke ersetzen das periodische Auffrischen.",
    "min": 200,
    "max": 60000,
    "step": 100,
    "off_value": 0,
    "unit": "ms",
    "advanced": true,
    "deprecated": true
  },
  {
    "path": "web.port",
    "group": "web",
    "scope": "global",
    "type": "integer",
    "default": 8080,
    "label": "Port",
    "help": "Port der Oberfläche. Wirkt erst nach einem Dienstneustart.",
    "min": 1,
    "max": 65535,
    "step": 1,
    "advanced": true,
    "restart_required": true
  }
]
```

### `POST /api/test-connection`

Testet Zugangsdaten, ohne die Konfiguration zu verändern. Felder dürfen direkt
oder unter `ma2` stehen; `password` ist optional.

```json
{ "host": "192.168.0.10", "port": 80, "username": "ma2pi", "password": "geheim" }
```

```json
{ "session": 7, "username": "ma2pi", "target": "ws://192.168.0.10:80/?ma=1", "reused": true }
```

`reused` ist `true`, wenn die bestehende Session geprüft wurde und keine zweite
Verbindung geöffnet wurde.

### `GET /api/devices`

```json
{ "devices": [ {
  "name": "cherry",
  "backend": "evdev",
  "profile": "cherry-g86",
  "vendor_id": 1130,
  "product_id": 0,
  "vendor_product": "046a:0000",
  "name_contains": "Cherry",
  "detected": { "path": "/dev/input/event0", "readable": true },
  "bank_size": 5,
  "layout": { "columns": 18, "rows": [] },
  "controls": {
    "keys": [ { "code": "KEY_HOME", "control": "fix" } ],
    "notes": [],
    "values": [],
    "encoders": [],
    "midi_encoders": [],
    "inventory": [ { "id": "fix", "kind": "button" } ],
    "banks": [],
    "logical": ["fix"]
  },
  "led": null
} ] }
```

`detected` ist `null`, wenn das Gerät gerade nicht erkannt wird.
Encoder-Controls heißen `encoder.<id>`.

`led` beschreibt die LEDs eines Geräts, `null` ohne LEDs:

```json
{ "protocol": "asl-mk2",
  "palette": [ { "name": "green", "index": 12, "css": "#00ff00" } ],
  "notes": null,
  "levels": "percent",
  "output": true }
```

`palette` nennt je Palettenfarbe den Index, den das Gerät sendet
(beim ASL einschließlich `led_feedback.colors` des Profils), und eine
Anzeigefarbe. `notes` sind die `led_notes` des Profils (`null`: jede
Tastennote). `levels` ist `percent` (Helligkeit 0–127 stufenlos) oder `steps`
(aus, gedimmt unter 64, hell). `output` markiert das Gerät der
`[led]`-Funktionen.

### `POST /api/learn/start`

```json
{ "kind": "key", "device": "cherry" }
```

`kind` ist `any`, `key` oder `encoder`; `device` ist optional. Es läuft
höchstens eine Sitzung. Antwort und WebSocket-Ereignis enthalten den aktiven
Zustand. Timeout ist 15 s, das Encoder-Fenster 2 s. Während des Lernens werden
keine Mapping-Frames gesendet.

Bei `any` entscheidet das erste Ereignis des (gewählten) Geräts: ein
Tastendruck setzt die Sitzung als `key` fort (Key-Up-Sperre), eine
Encoder-Drehung als `encoder` (Encoder-Fenster; weitere Encoder werden
ignoriert). Tasten-Loslassen und Werte-Ereignisse vor dem ersten Druck oder Dreh
entscheiden nicht. Das Ergebnis trägt die aufgelöste Art in `kind` (`key` oder
`encoder`); `any` steht nur in Zuständen ohne Erfassung (`active`, `timeout`,
`cancelled`).

Eine MIDI-Note ohne Bindung in der Bank (oder auf einem fremden Kanal) wird
während der Sitzung ebenfalls erfasst: `control` ist dann `null`, `note` und
`channel` nennen die erfasste Note. Die Oberfläche kann sie per
`POST /api/device-learn/bind` an ein Feld binden. Ohne aktive Learn-Sitzung
erreichen ungebundene Noten die Pipeline nicht.

### `POST /api/learn/cancel`

```json
{ "cancelled": true, "learn": { "kind": "key", "status": "cancelled" } }
```

Ohne aktive Sitzung ist `cancelled` `false`, der Status bleibt `200`.

### `GET /api/device-learn` & `POST /api/device-learn/{start,skip,cancel,finish}`

Geführter Lernablauf zum Binden physischer MIDI-Noten an das Control-Inventar
einer Gerätebank (`device`, `bank`). `start` akzeptiert optional `control` zum
gezielten Neulernen eines einzelnen Controls; `skip` überspringt das aktuelle
Control; `cancel` verwirft noch nicht gespeicherte Noten; `finish` schreibt die
erfassten Noten atomar in `profiles.<id>.banks`.

### `POST /api/device-learn/bind`

Bindet eine einzelne erfasste Note ohne geführte Sitzung an ein Control und
speichert sofort:

```json
{ "device": "midicraft", "bank": 1, "control": "u3", "channel": 1, "note": 37 }
```

Alle Felder sind Pflicht (`bank`, `channel`, `note` als ganze Zahlen). Der
Daemon prüft wie die Sitzung: Gerät, Bank und Control existieren, `channel`
entspricht dem Kanal der Bank, die Note (0–127) gehört auf diesem Kanal nicht
einem anderen Control. Geschrieben wird über denselben Weg wie `finish`: die
Bankliste des Profils wird als Ganzes ersetzt, andere Banken bleiben unverändert,
eine frühere Note desselben Controls in dieser Bank entfällt. Bei einem Fehler
bleibt die Konfiguration unverändert. Erfolg:

```json
{ "saved": true, "device": "midicraft", "bank": 1, "control": "u3",
  "channel": 1, "note": 37, "generation": 7 }
```

Fehler: `422 device_learn_failed` (unbekanntes Gerät, Bank oder Control, falscher
Kanal – die Meldung nennt beide Kanäle, Note außerhalb 0–127),
`422 invalid_learn_request` (Feldtyp), `409 device_learn_conflict` (Note schon
vergeben; die Meldung nennt Bank und Control), `409 apply_busy` und
`422 validation_error` (Konfiguration ungültig). Nach dem Speichern folgt ein
`config`-Ereignis.

### `GET /api/backups`

```json
{ "backups": [
  { "id": "config-20261126-010000.toml", "kind": "file", "size": 14210,
    "modified": "2026-11-26T01:00:00", "last_good": false },
  { "id": "config-20261129-120000", "kind": "set", "size": 52800,
    "modified": "2026-11-29T12:00:00", "last_good": false },
  { "id": "last-good", "kind": "set", "size": 52700,
    "modified": "2026-11-29T12:00:00", "last_good": true }
] }
```

`kind` ist `file` (eine `config-<Zeit>.toml`, Konfiguration ohne `profiles_dir`)
oder `set` (Verzeichnis `config-<Zeit>/` mit `config.toml` und den Profildateien;
`size` ist die Summe aller Dateien). Das Feld ist additiv: Clients, die es nicht
kennen, funktionieren weiter. `{id}` bei `restore` ist der Name aus dieser
Liste.

### `POST /api/backups`

Legt ein Backup der aktiven Konfiguration an. Antwort `201` mit dem Eintrag.

### `POST /api/backups/{id}/restore`

Validiert das Backup und wendet es an. `{id}` ist ein Name aus
`GET /api/backups` (Datei oder Satz-Verzeichnis); Pfadwechsel (`../`) werden
abgelehnt. Ein Satz ersetzt `config.toml` und das Profilverzeichnis (nicht im
Backup enthaltene Profildateien werden entfernt, der aktuelle Satz wird vorher
gesichert); ein Einzeldatei-Backup aktiviert eine Konfiguration ohne
`profiles_dir`. Erfolg:

```json
{ "ok": true, "id": "config-20261126-010000.toml", "generation": 5,
  "ma2": { "host": "192.168.0.10", "port": 80,
           "path": "/?ma=1", "username": "ma2pi" } }
```

Ein ungültiges Backup liefert `422` und verändert die aktive Konfiguration
nicht.

## Szenarien

Szenarien sind komplette, austauschbare Belegungen und Verdrahtungen
(`[mapping]`, `[graph]`, `[graphs]`, `[led]`). Genau eines ist aktiv.
Schreibende Aufrufe brauchen `X-Ma2pi-Request: 1` und erhöhen die Generation;
danach folgt ein `config`-Ereignis. Der Körper ist derselbe wie bei
`GET /api/scenarios`.

### `GET /api/scenarios`

```json
{
  "managed": true,
  "active": "standard",
  "generation": 4,
  "scenarios": [
    {"id": "standard", "title": "Standard"},
    {"id": "show", "title": "Show"}
  ]
}
```

`managed` ist `false`, solange kein `scenarios_dir` gesetzt ist; dann steht
genau ein implizites Szenario `standard` in der Liste. `GET /api/config`
enthält zusätzlich `scenario.active` und `scenarios_dir` (nur lesbar).

### `POST /api/scenarios`

Kopie eines vorhandenen Szenarios. Körper:
`{"id": "<kennung>", "title": "<Text>", "copy_from": "<id>"}`. Fehlt
`copy_from`, wird das aktive Szenario kopiert. Erfolg `201` mit dem
`GET`-Körper. Die Kennung ist unveränderlich.

### `PATCH /api/scenarios/{id}`

Nur den Titel ändern: `{"title": "<Text>"}`. Erfolg `200`.

### `DELETE /api/scenarios/{id}`

Erfolg `200`. Das aktive Szenario und das letzte verbleibende sind nicht
löschbar.

### `POST /api/scenarios/standard/restore`

Ersetzt die Szenariodatei `standard` durch die mitgelieferte Vorgabe
(`ma2pi/defaults/standard.toml`), nach einem Backup. Andere Szenarien bleiben
unberührt. Passt die Vorgabe nicht zu den Geräten, kommt `422` mit `field`;
es wird nichts geschrieben. Ist `standard` aktiv, wirkt die Wiederherstellung
sofort in der Laufzeit.

### `POST /api/scenarios/convert`

Wandelt eine Konfiguration ohne `scenarios_dir` um: Verzeichnis anlegen,
Belegung nach `standard.toml` verschieben, `[scenario] active = "standard"`
setzen. Mit Backup, alles oder nichts. Ist die Konfiguration schon aufgeteilt:
`409 scenarios_managed`.

| Status | `error` | Bedeutung |
| --- | --- | --- |
| 409 | `scenario_exists` | Kennung gibt es schon |
| 409 | `scenario_active` | Aktives Szenario darf nicht gelöscht werden |
| 409 | `scenario_last` | Letztes Szenario darf nicht gelöscht werden |
| 409 | `scenarios_managed` | Konfiguration ist schon in Szenarien aufgeteilt |
| 422 | `validation_error` | Ungültige Kennung, leerer Titel, unbekanntes Szenario; `field` nennt den Pfad |

## Netzwerk

Die Netzwerk-API verwaltet genau eine kabelgebundene IPv4-Schnittstelle über
NetworkManager. Sie ändert nicht `config.toml`. Schreibende Aufrufe benötigen
JSON und `X-Ma2pi-Request: 1`; die PIN-Sperre gilt auch hier.

### `GET /api/network`

```json
{
  "backend": "networkmanager",
  "available": true,
  "can_manage": true,
  "interface": {
    "name": "eth0", "type": "ethernet", "state": "connected",
    "connection": "Wired connection 1"
  },
  "mode": "static",
  "current": {
    "address": "192.168.10.50", "subnet_mask": "255.255.255.0",
    "gateway": "192.168.10.1", "dns": ["192.168.10.1"]
  },
  "pending": null,
  "last_result": null,
  "self_connection": false,
  "error": null,
  "warnings": []
}
```

`available` ist `false`, wenn NetworkManager oder `nmcli` fehlt. `can_manage`
ist `false`, wenn keine kabelgebundene Schnittstelle gefunden wurde oder das
Profil nicht unterstützt wird. `self_connection` ist `true`, wenn die verwaltete
Adresse die aktuelle Browser-Verbindung trägt. `last_result.status` ist
`confirmed`, `rolled_back`, `failed` oder `fallback`.

Eine offene Änderung erscheint unter `pending`:

```json
{
  "mode": "static", "address": "192.168.10.60",
  "subnet_mask": "255.255.255.0", "gateway": "192.168.10.1",
  "dns": ["192.168.10.1"],
  "phase": "awaiting_confirmation",
  "started_at": "2026-11-26T12:00:00Z",
  "deadline": "2026-11-26T12:03:00Z",
  "target_url": "http://192.168.10.60:8080/",
  "error": null
}
```

### `POST /api/network/validate`

Prüft einen Kandidaten ohne Änderung:

```json
{
  "mode": "static",
  "address": "192.168.10.60",
  "subnet_mask": "255.255.255.0",
  "gateway": "192.168.10.1",
  "dns": ["192.168.10.1"]
}
```

```json
{ "valid": true, "target_url": "http://192.168.10.60:8080/", "warnings": [] }
```

Im DHCP-Modus nur `{"mode": "dhcp"}` senden. Statische Felder sind dann nicht
erlaubt. Subnetzmasken werden in Punktnotation angegeben und serverseitig in
eine Prefix-Länge umgerechnet.

### `PUT /api/network`

Validiert den Kandidaten, speichert den Pending-Zustand und startet die
temporäre Aktivierung. Die Antwort kommt mit `202`, bevor die Verbindung durch
den Adresswechsel abbrechen kann:

```json
{
  "pending": {
    "mode": "static", "address": "192.168.10.60",
    "subnet_mask": "255.255.255.0", "phase": "activating",
    "target_url": "http://192.168.10.60:8080/", "deadline": null
  },
  "target_url": "http://192.168.10.60:8080/"
}
```

Die Aktivierung kann die laufende HTTP-Verbindung trennen. Die neue Adresse im
Browser öffnen, dort die PIN erneut eingeben und bestätigen.

### `POST /api/network/confirm`

```json
{}
```

Speichert die offene Änderung dauerhaft und beendet das Bestätigungsfenster.
Antwort ist der neue Status wie bei `GET /api/network`. Ohne offene Änderung
`409 no_pending`; während der Aktivierung `409 pending_exists`.

### `POST /api/network/rollback`

```json
{}
```

Stellt die vorherige IPv4-Konfiguration sofort wieder her. Antwort ist der neue
Status. Ohne offene Änderung `409 no_pending`.

### Rettungs-WLAN

Der Rettungs-Hotspot spannt auf `wlan0` ein WPA2-WLAN auf, vergibt per DHCP
Adressen aus `192.168.50.0/24` und ist unter `http://192.168.50.1:8080/`
erreichbar. Er ist standardmäßig aus. Die Einstellungen liegen unter
`/var/lib/ma2pi/recovery.json` (0600).

#### `GET /api/recovery`

```json
{
  "available": true, "enabled": false, "active": false,
  "ssid": "ma2pi-recovery", "password": "ma2pi-recovery",
  "auto": true, "auto_triggered": false,
  "address": null, "url": "http://192.168.50.1:8080/", "error": null
}
```

#### `PUT /api/recovery`

```json
{ "enabled": true, "ssid": "ma2pi-recovery", "password": "geheim-123", "auto": true }
```

Alle Felder sind optional. `ssid` 1–32 Zeichen, `password` 8–63 Zeichen. Ein
ungültiger Wert liefert `422` mit `field`. Die Antwort hat dasselbe Format wie
`GET /api/recovery`.

Die Automatik (`auto`) schaltet den Hotspot ein, wenn das kabelgebundene Netz
länger als 60 Sekunden keine nutzbare Adresse hat oder die Schnittstelle auf
der Notfall-Adresse `192.168.178.254` liegt. Er schaltet sich wieder aus, wenn
das Netz danach 60 Sekunden stabil ist und der Hotspot automatisch eingeschaltet
wurde. Beim Aktivieren wird eine bestehende WLAN-Verbindung auf `wlan0`
getrennt.

### Netzwerk-Fehlercodes

| Status | `error` | Bedeutung |
| --- | --- | --- |
| 409 | `apply_busy` | Es läuft bereits ein Netzwerk-Apply |
| 409 | `pending_exists` | Eine offene Änderung blockiert den Aufruf |
| 409 | `no_pending` | Keine offene Änderung zum Bestätigen/Zurückrollen |
| 409 | `link_down` | Die Schnittstelle hat keinen Link |
| 422 | `validation_error` | Feld ist ungültig; `field` nennt es |
| 500 | `apply_failed` | Aktivierung, Persistenz oder Rollback fehlgeschlagen |
| 503 | `network_unavailable` | NetworkManager, `nmcli` oder Berechtigung fehlt |

## Signal-Graphen

Ein Graph verdrahtet Knoten (Eingänge, Logik, Zustand, Ausgänge) zu einer
zusätzlichen Logikschicht über dem Mapping (ADR-0031). Einfache Zuweisungen
bleiben im Mapping; ein Graph liest dieselben Ereignisse mit und kann Controls
mit `consume = true` übernehmen.

### Konfiguration

```toml
[graph]
standard_scenarios = "on"      # "off": ein übernommener Graph ersetzt Screen-Modus und ASL-LEDs

[graphs.<id>]                  # <id>: a-z, 0-9, _ und -, höchstens 48 Zeichen; "standard" ist reserviert
title = "..."
enabled = true

[graphs.<id>.nodes.<knoten>]   # type + eigene Parameter; x und y gehören dem Editor und wirken nicht
type = "input.control"

[graphs.<id>.wires]            # "ziel.eingang" = "quelle.ausgang", je Eingang genau eine Leitung
"a.in" = "b.out"
```

Signaltypen sind `bool` (Pegel), `pulse` (Impuls), `delta` (relative Schritte)
und `number`; es gibt keine stillen Umwandlungen. Schleifen sind nur über
Zustandsknoten erlaubt; die Leitung zurück in einen Zustandsknoten liest den
Wert der vorigen Auswertung. Ein Knoten, der wirft, legt nur seinen Graphen
still (`status.graphs.<id>.fault`); Mapping und andere Graphen laufen weiter.

### Knotentypen

| Knotentyp | Kategorie | Art | Name |
| --- | --- | --- | --- |
| `input.control` | Eingänge | `source` | Control |
| `input.hardkey` | Eingänge | `source` | Hardkey-Auslöser |
| `input.executor` | Eingänge | `source` | Executor-Zustand |
| `input.bank` | Eingänge | `source` | Bank |
| `input.constant` | Eingänge | `source` | Konstante |
| `input.timer` | Eingänge | `source` | Takt |
| `logic.not` | Logik | `logic` | Nicht |
| `logic.and` | Logik | `logic` | Und |
| `logic.or` | Logik | `logic` | Oder |
| `logic.compare` | Logik | `logic` | Vergleich |
| `logic.edge` | Logik | `logic` | Flanke |
| `route.select` | Weichen | `logic` | Auswahl |
| `route.table` | Weichen | `logic` | Wertetabelle |
| `route.scale` | Weichen | `logic` | Skalieren |
| `state.toggle` | Zustand | `state` | Umschalter |
| `state.cycle` | Zustand | `state` | Zyklus |
| `state.delay` | Zustand | `state` | Verzögerung |
| `route.switch` | Weichen | `logic` | Weiche |
| `ma.hardkey` | Ausgänge | `effect` | MA-Taste |
| `ma.command` | Ausgänge | `effect` | MA-Befehl |
| `ma.screen_shortcut` | Ausgänge | `effect` | Screen-Taste |
| `encoder.target` | Ausgänge | `effect` | Encoder-Ziel |
| `encoder.press` | Ausgänge | `effect` | Encoder-Klick |
| `encoder.cycle_resolution` | Ausgänge | `effect` | Auflösung weiterschalten |
| `playback.button` | Ausgänge | `effect` | Playback-Taste |
| `playback.fader` | Ausgänge | `effect` | Playback-Fader |
| `bank.select` | Ausgänge | `effect` | Bank wählen |
| `bank.indicator` | Ausgänge | `effect` | Bank-Anzeige halten |
| `mapping.default` | Ausgänge | `effect` | Standard-Belegung |
| `led.set` | Anzeige | `display` | LED |
| `status.signal` | Anzeige | `display` | Status-Signal |
| `debug.log` | Anzeige | `display` | Log |
| `meta.note` | Notiz | `display` | Notiz |

Ports, Parameter und Grenzen jedes Typs liefert `GET /api/graph/nodes`.

### `GET /api/graph/nodes`

`signals` (die vier Signaltypen), `types` (je Typ `id`, `category`, `kind`,
`label`, `help`, `params` als Feldbeschreibungen mit `scope = "graph"`,
`port_rules` und die `ports` bei Standardparametern) und `limits`. Dieselben
Objekte nutzen Validierung und Laufzeit, die Antwort kann also nicht abweichen.

Jeder Anschluss trägt neben der Kennung `name` (Leitungen, TOML) eine deutsche
Bezeichnung `label` (`gedrückt`, `Eingang 2`) und optional einen Hilfesatz
`help`, in `port_rules` und in `ports`.

### `GET /api/graph/standard`

`{ "active": bool, "graph": {...}, "notes": [...], "settings": {...} }`: die
Standard-Szenarien (Screen-Modus, momentaner Modifier, Modus-, Fine- und
Nipple-LED, Status-Signale `screen_mode`, `screen_modifier_held`,
`screen_encoder_active`) als Graph in der Form von `[graphs.<id>]`, aus der
aktuellen Konfiguration berechnet. `notes` nennt Eckfälle, die der Graph nicht
exakt nachbildet (zum Beispiel eine Bank-Ebene, die eine Toggle-Taste
überschreibt). `active` ist `true`, solange die eingebaute Umsetzung die
Szenarien übernimmt.

`settings` ordnet jedem Knoten, dessen Parameter aus Katalogfeldern stammen,
die Pfade dieser Felder zu (nur vorhandene Knoten; ohne LED-Ausgabe `{}`).
Toggle- und Modifier-Knoten fehlen, veraltete Bindungsfelder (`led.fine_control`,
`led.nipple_control`) ebenfalls. Beispiel bei eingeschalteter LED-Ausgabe:

```json
{
  "led_mode": ["led.note", "led.attribute_color", "led.screen_color", "led.brightness"],
  "led_fine": ["led.fine_note", "led.fine_color", "led.fine_idle_brightness", "led.fine_pressed_brightness"],
  "led_nipple": [
    "led.nipple_note",
    "led.nipple_idle_color",
    "led.nipple_idle_brightness",
    "led.nipple_pressed_color",
    "led.nipple_pressed_brightness"
  ]
}
```

Übernahme: den Graphen unter einer neuen Kennung und
`graph.standard_scenarios = "off"` in **einem** `PUT /api/config` schreiben.
Der Patch landet in der Datei des **aktiven Szenarios**. Ohne das Abschalten
lehnt die Validierung die Kopie ab (doppelte Status-Signal-Namen, doppelte
LED-Noten).

### `POST /api/graph/watch`

Body `{"graph": "<id>"}`; antwortet `{"graph": "<id>", "expires_in": 10}`. Solange
eine Anmeldung lebt (zehn Sekunden, mit jedem Aufruf erneuert), veröffentlicht
der Dienst `graph_signals` auf dem Ereignisstrom: nur die geänderten
Knotenausgänge plus alle Status-Signale, höchstens zehn Meldungen pro Sekunde.
Ohne Anmeldung wird nichts berechnet oder gesendet. `404 unknown_graph`, wenn
der Graph nicht geladen ist; wie jeder schreibende Aufruf nur mit PIN-Anmeldung
und `X-Ma2pi-Request: 1`.

Auch der Standardgraph (`standard`) lässt sich beobachten, solange die eingebaute
Standard-Logik an ist: Der Dienst wertet ihn dann mit denselben Eingaben aus, aber
nur zum Anzeigen (ohne Wirkung, ohne Tasten zu übernehmen und ohne Status-Signale zu
setzen). Er steht weder in `GET /api/status` noch in der MCP-Graphenliste.

```json
{ "type": "graph_signals", "data": {
  "graph": "layers",
  "nodes": { "switch": { "out0": false, "out1": true } },
  "signals": { "lit": true },
  "events": { "key": { "pressed": true } },
  "ts": 1732932221.234,
  "changes": [
    { "ts": 1732932221.201, "node": "key", "port": "pressed", "value": true },
    { "ts": 1732932221.201, "node": "switch", "port": "out0", "value": false }
  ]
} }
```

`events` (nur wenn etwas war) nennt die Impulse und Encoder-Schritte seit der
letzten Meldung. Sie sind nach jeder Auswertung wieder weg und stehen deshalb
nicht in `nodes`: ein Impuls als `true`, `delta`-Schritte summiert.

Zusätzliche Felder, ältere Clients ignorieren sie: `ts` ist die Unixzeit der
Meldung. `changes` (nur wenn etwas war) listet jede Ausgangsänderung in
Auswertungsreihenfolge, je mit eigenem `ts` – auch Pegel und Zahlen, nicht nur
Impulse. Höchstens 200 Einträge zwischen zwei Meldungen.

### `GET /api/graph/state`

Der volle Stand für den Aufbau der Ansicht: `signals` und je Graph
`active`, `fault` und `nodes.<knoten>.{out, state}`. Mit `?graph=<id>` nur ein
Graph (`404`, wenn er nicht geladen ist). `503 graph_unavailable` ohne laufenden
Dienst.

### Status-Felder

`GET /api/status` enthält `signals` (alle `status.signal`-Werte der Graphen, bei
`standard_scenarios = "on"` zusätzlich die drei Modus-Signale) und `graphs`
(`active`, `fault` je Graph). Die Felder `screen_mode`, `screen_modifier_held`
und `screen_encoder_active` kommen bei `"on"` von der eingebauten Umsetzung und
bei `"off"` aus den gleichnamigen Signalen; veröffentlicht kein Graph sie, sind
sie `false`.

## Ausschalten

Der Pi hat keinen Ausschalter. Der Daemon fährt ihn über `systemctl poweroff`
herunter, entweder auf Anforderung der Oberfläche oder über die
Cherry-Tastenkombination (`[power]` in der Konfiguration, siehe README). Beide
Wege laufen durch denselben Dienst; die PIN-Sperre gilt wie für alle
nicht-öffentlichen Pfade.

### `GET /api/power`

```json
{
  "enabled": true,
  "available": true,
  "combo": true,
  "state": "idle",
  "confirm_remaining": null,
  "error": null
}
```

`available` ist `false`, wenn `[power] enabled = false` gilt oder der Rechner
kein Linux mit systemd hat (außer mit `--dry-run`). `confirm_remaining` ist nur bei
`state = "holding"` gesetzt (noch fehlende Please-Drücke). `error` nennt den
letzten gescheiterten Versuch, etwa eine fehlende polkit-Regel.

### `POST /api/power/shutdown`

Körper: `{"confirm": true}`. Ohne `confirm: true` antwortet der Daemon mit 422.
Bei Erfolg antwortet er mit **202** und dem Status (`state = "shutting_down"`)
und fährt etwa 1,5 Sekunden später herunter, damit die Antwort noch ankommt.
Mit `--dry-run` wird der Aufruf nur protokolliert.

| Status | `error` | Bedeutung |
| --- | --- | --- |
| 403 | `power_disabled` | `[power] enabled = false` |
| 409 | `shutdown_pending` | Das Herunterfahren läuft bereits |
| 422 | `confirmation_required` | `confirm: true` fehlt |
| 500 | `shutdown_failed` | Ein anderer Fehler beim Anstoßen |
| 503 | `power_unavailable` | Kein systemd, oder der Dienst ist nicht aktiv |

Scheitert `systemctl poweroff` selbst (zum Beispiel ohne
`/etc/polkit-1/rules.d/50-ma2pi-power.rules`), bleibt der Daemon im Zustand
`idle`, `error` im Status nennt den Grund und das Journal enthält die Meldung.

### `POST /api/midi-remote/sync`

Stößt denselben MIDI-Remote-Abgleich an wie nach einer
Konfigurationsaktivierung oder einem onPC-Reconnect. Der Daemon antwortet mit
**202** und dem aktuellen `midi_remote`-Status (`running` wird true, sobald der
Lauf startet). Wie bei allen Schreibaufrufen sind ein JSON-Körper (`{}`) und
`X-Ma2pi-Request: 1` nötig.

| Status | `error` | Bedeutung |
| --- | --- | --- |
| 409 | `midi_remote_disabled` | `[midi_remote] enabled = false` |
| 409 | `midi_remote_sync_off` | `[midi_remote] sync = "off"` |
| 503 | `midi_remote_unavailable` | Dienst nicht verdrahtet |

Die Statusseite zeigt denselben Lauf unter *Remote-Abgleich* und den Knopf
„Remotes ausrollen“.

## Fehler

Fehler haben die Form:

```json
{ "error": "validation_error", "detail": "mapping.encoders[0].slot: muss zwischen 1 und 8 liegen" }
```

| Status | `error` | Bedeutung |
| --- | --- | --- |
| 400 | `invalid_json` | Körper ist kein JSON-Objekt |
| 400 | `invalid_if_match` | `If-Match` ist keine Generation |
| 401 | `pin_required` | PIN-Session fehlt oder ist abgelaufen |
| 401 | `pin_invalid` | PIN falsch |
| 403 | `missing_request_header` | `X-Ma2pi-Request: 1` fehlt |
| 409 | `apply_busy` | Es läuft bereits ein Apply |
| 409 | `scenario_exists` | Szenario-Kennung gibt es schon |
| 409 | `scenario_active` | Aktives Szenario darf nicht gelöscht werden |
| 409 | `scenario_last` | Letztes Szenario darf nicht gelöscht werden |
| 409 | `scenarios_managed` | Konfiguration ist schon in Szenarien aufgeteilt |
| 409 | `learn_busy` | Es läuft bereits eine Learn-Sitzung |
| 409 | `midi_remote_disabled` | `[midi_remote] enabled = false` |
| 409 | `midi_remote_sync_off` | `[midi_remote] sync = "off"` |
| 412 | `stale_config` | `If-Match` entspricht nicht der aktuellen Generation; nichts wurde geschrieben |
| 415 | `unsupported_media_type` | Kein `application/json` bei einem Schreibaufruf |
| 422 | `validation_error` | Konfiguration ist schemawidrig; `detail` nennt den Grund, `field` den Pfad |
| 422 | `connection_failed` | Zugangsdaten oder Handshake scheitern |
| 422 | `invalid_backup` | Backup-ID unbekannt oder Backup ungültig |
| 409 | `device_learn_conflict` | Note ist in der Bank schon einem anderen Control zugeordnet |
| 422 | `invalid_learn_request` | Unbekannter Learn-Typ oder ungültiger Feldtyp |
| 422 | `device_learn_failed` | Gerät, Bank oder Control unbekannt, falscher Kanal |
| 422 | `invalid_request` | Ungültiger Feldtyp |
| 500 | `config_failed` / `backup_failed` / `restore_failed` | Schreibfehler |
| 502 | `unreachable` | Ziel ist nicht erreichbar |
| 503 | `config_store_unavailable` / `learn_unavailable` | Dienstteil nicht aktiv |
| 503 | `network_unavailable` | Netzwerkverwaltung nicht aktiv oder nicht verfügbar |
| 503 | `recovery_unavailable` | Rettungs-WLAN nicht aktiv |
| 500 | `recovery_failed` | Hotspot konnte nicht angewendet werden (z. B. fehlende Polkit-Berechtigung) |
| 503 | `ui_not_built` | `web/dist` fehlt |
| 503 | `midi_remote_unavailable` | MIDI-Remote-Dienst nicht aktiv |

Antworten und Logs enthalten nie das MA2-Passwort oder dessen Hash.
