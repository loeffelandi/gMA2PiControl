# Proposal

## Why

Der Change `encoder-mode-led-ui` liefert ein Formular, das genau die heute
vorhandenen Szenarien einstellbar macht: Screen-Modus, momentaner Modifier,
Fine- und Nipple-LED, jeweils mit einem festen Feld (`auto | <control> | none`).
Das ist eine Bedienoberfläche für das, was schon gebaut ist – kein Werkzeug,
um **neue** Funktionen dieser Art zu bauen.

Gewollt ist ein generischer Baukasten im Stil von n8n oder ShowCockpit:
Eingänge (Taste, Encoder, Fader, Executor-Zustand der onPC), Zustände
(Umschalter, Zyklus, Verzögerung), Logik (Und, Oder, Weiche) und Ausgänge
(MA-Taste, Encoder-Ziel, Playback, LED) werden verdrahtet – inklusive
Rückkopplung, etwa „Executor läuft → LED an und Taste schaltet auf Off“.
Zweitbelegungen, Ebenen und Moduswechsel sind dann **Anwendungen** dieses
Baukastens, keine Sonderfälle im Code.

Heute sind diese Dinge fest verdrahtet: `SCREEN_ENCODER_MODIFIER`, der
Modusschalter im `Ma2Client`, `_install_modifier_hooks` für Fine und Nipple,
`encoder_resolution.modifiers`, `LedOutput.set_fine`/`set_nipple`. Jede neue Idee
erfordert Python-Änderungen an mehreren Stellen.

Dieser Change ist **Teil A**: Laufzeit, Knoten, Standard-Szenarien und API.
Der Editor folgt als Teil B in `wiring-graph-editor`. A ist ohne Editor über
TOML und `PUT /api/config` vollständig nutzbar und auf dem Pi abnehmbar, bevor
Arbeit in die Oberfläche fließt.

## What Changes

- **Neue Capability `signal-graph`:** Verdrahtungsgraphen aus Knoten und
  Leitungen mit typisierten Signalen (`bool`, `pulse`, `delta`, `number`).
  Ereignisgetriebene, deterministische Auswertung; Rückkopplung ist erlaubt,
  sofern jede Schleife über einen Zustandsknoten läuft. Graphen sind
  Konfiguration (`[graphs.<id>]`), werden validiert und im Betrieb atomar
  getauscht. Kein Replay nach Start und Tausch, Wirkungsbremse je Ausgang,
  Fehlerisolierung je Graph.
- **Neue Capability `graph-nodes`:** Knotentyp-Katalog
  (`GET /api/graph/nodes`) mit Ports und Parametern:
  - Eingänge: Control (Taste, Encoder, absoluter Wert), Hardkey-Auslöser,
    Executor-Zustand (läuft, Fader, Farbe), Konstante, Takt.
  - Logik und Zustand: Nicht, Und, Oder, Vergleich, Flanke, Umschalter, Zyklus,
    Verzögerung, Auswahl, Wertetabelle, Skalieren.
  - Weiche für Zweitbelegungen (Bindung beim Drücken).
  - Ausgänge: MA-Taste, MA-Befehl, Screen-Taste, Encoder-Ziel, Encoder-Klick,
    Auflösung, Playback-Taste, Playback-Fader, Standard-Belegung, LED (über das
    LED-Protokoll des Geräts), Status-Signal, Log, Notiz.
- **Ebene über dem Mapping:** Der Graph sitzt nach Learn und Shutdown-Filter,
  vor Playback-Router und Mapping. Eingänge lesen mit; mit `consume` übernimmt
  der Graph ein Control und kann es über „Standard-Belegung“ wieder an
  Playback-Router und Mapping geben. Einfache Zuweisungen bleiben im
  `AssignmentDialog`.
- **Sichere Ausgänge:** Wirkungen laufen über die vorhandenen Pfade
  (Press/Release-Zählung, Encoder-Bündelung und Rate-Limit, Playback-Router,
  LED nur bei Änderung).
- **Standard-Szenarien werden Graphen:** Screen-Modus, momentaner Modifier,
  Auflösung und die drei ASL-LEDs werden aus den bisherigen Feldern in einen
  impliziten Graphen kompiliert, auf derselben Laufzeit, mit identischem
  Verhalten. `GET /api/graph/standard` liefert ihn zum Übernehmen.
- **Beobachtung und Status:** Watch-Lease und Signal-Stream für den späteren
  Editor; Status-Signale ersetzen die fest verdrahteten Modusfelder.
- **Aus `encoder-mode-led-ui` übernommen:** Katalog-Infrastruktur
  (`config-catalog`, kataloggetriebene Abschnitte), Statusmodell (fest, momentan,
  effektiv) und LED-Vorschau. Die Bindungsfelder `mapping.screen_mode.momentary`,
  `led.fine_control` und `led.nipple_control` bleiben als veraltete Eingabe
  gültig und verschwinden aus der Oberfläche.
- **BREAKING:** keine. Konfigurationen ohne `[graphs]` verhalten sich wie heute.
- **Nicht enthalten:** der Editor (Teil B), Simulation oder Einspeisen
  künstlicher Eingaben, Skript-Knoten, Persistenz von Zuständen über einen
  Neustart, Graphen in eigenen Dateien (folgt über den Dateisatz aus
  `device-profile-files`), Ablösen des Mappings.

## Capabilities

### New Capabilities

- `signal-graph`: Modell, Auswertung, Validierung, Persistenz, Tausch im
  Betrieb, Sicherheit der Ausgänge, Beobachtbarkeit und Kompilierung der
  Standard-Szenarien.
- `graph-nodes`: Knotentyp-Katalog und Verhalten der Standardknoten.
- `config-catalog`: maschinenlesbare Feldbeschreibung als gemeinsame Quelle für
  Formulare und Knotenparameter (aus `encoder-mode-led-ui` übernommen).

### Modified Capabilities

- `config-ui`: kataloggetriebene Abschnitte, Feldzustand, Vorschau von Farben
  und LED-Noten, einfache Ansicht der Standard-Szenarien, Moduszustände im
  Live-Status.
- `encoder-control`: effektiver Modus im Status; Encoder-Szenarien entstehen
  aus dem Graphen.

## Impact

- **Backend:** neues Paket `ma2pi/graph/` (Modell, Parser, Validierung,
  Auswertung, Knotenregistry, Kompilierung der Standard-Szenarien);
  `ma2pi/config/` (Abschnitte `graphs` und `graph`, veraltete Bindungsfelder,
  LED-Besitzprüfung); `ma2pi/pipeline.py` (Graph in `dispatch`);
  `ma2pi/mapping.py` (Besitzer im Tasten-Register, Schnittstelle für
  Graph-Ausgänge); `ma2pi/playback.py` (Ausgänge und Standard-Belegung);
  `ma2pi/feedback/` (zusätzliche Abfrageziele, LED-Kodierung für Graph-Ausgänge);
  `ma2pi/ma2_client/client.py`, `ma2pi/daemon.py`, `ma2pi/led_output.py`
  (feste Hooks entfallen); `ma2pi/web/routes/` (`/api/graph/*`);
  `ma2pi/snapshots.py` (Status).
- **Frontend:** nur die einfachen Abschnitte (Hinweis bei abgeschalteten
  Standard-Szenarien, veraltete Felder ausblenden).
- **Abhängigkeiten:** ersetzt `encoder-mode-led-ui` (umgesetzt, nicht
  archiviert); baut auf `mapping-device-feature-parity` und
  `add-per-device-led-protocols` (archiviert) auf. `wiring-graph-editor` (Teil B)
  setzt die Archivierung dieses Changes voraus. `device-profile-files` ändert
  parallel `ma2pi/config_store/`; Graph-Schlüssel nutzen nur den vorhandenen
  Patch- und Validierungspfad.
- **Tests:** Laufzeit-Unit-Tests ohne Hardware (Ereignisfolge → Wirkungsfolge),
  Äquivalenztests der Standard-Szenarien gegen das bisherige Verhalten,
  Validierungs-Matrix, Web-API-Tests.
- **Risiko:** Der Graph liegt im Eingabepfad. Fehler dürfen Eingaben, gehaltene
  Tasten und Rate-Limits nicht gefährden; das sichern die gesicherten Pfade,
  Kein-Replay-Regel, Wirkungsbremse, Fehlerisolierung und Äquivalenztests.
