# Proposal

## Why

Der Change `encoder-mode-led-ui` liefert ein Formular, das genau die heute
vorhandenen Szenarien einstellbar macht: Screen-Modus, momentaner Modifier,
Fine- und Nipple-LED, jeweils mit einem festen Feld (`auto | <control> | none`).
Das ist eine Bedienoberfläche für das, was schon gebaut ist – kein Werkzeug,
um **neue** Funktionen dieser Art zu bauen.

Gewollt ist ein generischer Baukasten im Stil von n8n oder ShowCockpit: Man
zieht Eingänge (Taste, Encoder), Zustände (Umschalter, Halten, Zähler),
Logik (Und, Oder, Weiche) und Ausgänge (MA-Taste, Encoder-Ziel, LED) auf eine
Fläche und verdrahtet sie – inklusive Rückkopplung (Zustand färbt LED, LED-Zustand
schaltet Belegung). Zweitbelegungen, Ebenen und Moduswechsel sind dann
**Anwendungen** dieses Baukastens, keine Sonderfälle im Code.

Heute sind diese Dinge fest verdrahtet: `SCREEN_ENCODER_MODIFIER`, der
Toggle-Schalter im `Ma2Client`, `_install_modifier_hooks` für Fine und Nipple,
`resolution.cycle_modifier`, `LedOutput.set_fine`/`set_nipple`. Jede neue Idee
erfordert Python-Änderungen an mehreren Stellen.

## What Changes

- **Neue Capability `signal-graph`:** Ein Verdrahtungsgraph aus Knoten und
  Leitungen mit typisierten Signalen (`bool`, `pulse`, `delta`, `number`).
  Ereignisgetriebene, deterministische Auswertung; Rückkopplung ist erlaubt,
  sofern jede Schleife über einen Zustandsknoten läuft. Graphen sind
  Konfiguration (`[graphs.<id>]`), werden validiert und im Betrieb atomar
  getauscht.
- **Neue Capability `graph-nodes`:** Ein Knotentyp-Katalog
  (`GET /api/graph/nodes`) mit Ports und Parametern. Eingänge (Control,
  Hardkey-Auslöser, Konstante, Takt), Logik und Zustand (Nicht, Und, Oder,
  Umschalter, Halten, Flanke, Verzögerung, Zähler, Auswahl, Vergleich,
  Skalieren), Weichen (Zweitbelegung) und Ausgänge (MA-Taste, MA-Befehl,
  Encoder-Ziel, Encoder-Klick, Auflösung, Screen-Taste, Playback,
  Standard-Belegung, LED, Status-Signal, Log). Ein neuer Knotentyp braucht einen
  Katalogeintrag, keinen Oberflächencode.
- **Neue Capability `graph-editor`:** Neuer Tab „Verdrahtung“ mit Zeichenfläche:
  Knoten aus der Palette setzen, Leitungen ziehen (oder per Auswahl im
  Inspektor), Parameter über die Katalogfelder bearbeiten, Control per Learn
  wählen, Live-Werte auf Leitungen und Knoten sehen, Entwurf speichern/verwerfen.
- **Standard-Szenarien werden Graphen:** Screen-Modus (Toggle-Taste und
  momentaner Modifier), Fine-/Ultra-/Cycle-Auflösung, Fine- und Nipple-LED und
  die Modus-LED werden aus den bisherigen Feldern in einen impliziten Graphen
  kompiliert und laufen auf derselben Laufzeit. Das Verhalten bleibt
  identisch. „Zum Bearbeiten übernehmen“ schreibt ihn als normalen Graphen in
  die Konfiguration.
- **Ebene über dem Mapping, nicht ein Ersatz:** Einfache Zuweisungen (Taste →
  Hardkey, Encoder → Slot) bleiben im Mapping und im `AssignmentDialog`. Der
  Graph liest dieselben Eingänge, kann sie übernehmen (`consume`) und die
  Standard-Belegung gezielt wieder anspringen (Knoten „Standard-Belegung“).
- **Sichere Senken:** Ausgänge nutzen die vorhandenen gesicherten Pfade
  (Press/Release-Zählung, Encoder-Akkumulation und Rate-Limit, LED nur bei
  Änderung). Der Graph schreibt nie direkt Frames.
- **Aus `encoder-mode-led-ui` übernommen:** Katalog-Infrastruktur
  (`config-catalog`, kataloggetriebene Abschnitte), Statusmodell (fest, momentan,
  effektiv) und LED-Vorschau. Die Bindungsfelder `mapping.screen_mode.momentary`,
  `led.fine_control` und `led.nipple_control` bleiben als **veraltete** Eingabe
  für die Kompilierung gültig und verschwinden aus der Oberfläche.
- **BREAKING:** keine. Konfigurationen ohne `[graphs]` verhalten sich wie
  heute.
- **Nicht enthalten:** Simulation oder Einspeisen künstlicher Eingaben, Skript-
  oder Code-Knoten, Graphen über mehrere Daemons, Persistenz von Zuständen über
  einen Neustart, Executor-Zustand als Eingang (das Executor-Feedback bleibt
  eigenständig), Auslagern der Graphen in eigene Dateien (folgt über den
  Dateisatz aus `device-profile-files`), Ablösen des Mappings.

## Capabilities

### New Capabilities

- `signal-graph`: Modell, Auswertung, Validierung, Persistenz, Tausch im
  Betrieb und Beobachtbarkeit der Verdrahtungsgraphen; Kompilierung der
  Standard-Szenarien.
- `graph-nodes`: Knotentyp-Katalog und Verhalten der Standardknoten.
- `graph-editor`: Oberfläche zum Bauen, Prüfen und Beobachten von Graphen.
- `config-catalog`: maschinenlesbare Feldbeschreibung als gemeinsame Quelle für
  Formulare und Knotenparameter (aus `encoder-mode-led-ui` übernommen).

### Modified Capabilities

- `config-ui`: kataloggetriebene Abschnitte, Feldzustand, Vorschau von Farben
  und LED-Noten, einfache Ansicht der Standard-Szenarien, Live-Status mit
  festem, momentanem und effektivem Modus.
- `encoder-control`: effektiver Modus im Status.

## Impact

- **Backend:** neues Paket `ma2pi/graph/` (Modell, Parser, Validierung,
  Auswertung, Knotenregistry, Kompilierung der Standard-Szenarien), `ma2pi/config/`
  (Abschnitt `graphs`, veraltete Bindungsfelder), `ma2pi/mapping.py` (Eingänge
  an den Graphen melden, `consume`, Aufruf der gesicherten Pfade),
  `ma2pi/ma2_client/client.py` und `ma2pi/daemon.py` (feste Hooks für Screen-
  Modifier, Fine- und Nipple-LED entfallen), `ma2pi/led_service.py` und
  `ma2pi/led_output.py` (LED-Senke), `ma2pi/web/routes/` (`/api/graph/nodes`,
  Signal-Stream), `ma2pi/snapshots.py` (Status).
- **Frontend:** `web/src/lib/graph/` (Zeichenfläche, Palette, Inspektor,
  Live-Anzeige), neuer Tab in `App.svelte`, Wiederverwendung von
  `web/src/lib/settings/` für Knotenparameter.
- **Abhängigkeiten:** `encoder-mode-led-ui` (Katalog und Bindungen sind
  umgesetzt, der Change wird durch diesen ersetzt und nicht archiviert);
  `mapping-device-feature-parity` und `add-per-device-led-protocols`
  (archiviert). Berührt den laufenden Change `device-profile-files` nicht;
  beide sollten nicht gleichzeitig `ma2pi/config_store/` ändern.
- **Neue Frontend-Abhängigkeit:** eine Bibliothek für Knoten-Editoren
  (Entscheidung und Alternative in `design.md`); der Offline-Check
  (`npm run check:offline`) bleibt bindend.
- **Tests:** Laufzeit-Unit-Tests ohne Hardware (Eingangsfolgen → Ausgangsfolgen),
  Äquivalenztests der Standard-Szenarien gegen das bisherige Verhalten,
  Validierungs-Matrix, Web-API-Tests, Vitest für Editor-Logik.
- **Risiko:** Der Graph betrifft den Eingabepfad. Fehler dürfen Eingaben,
  gehaltene Tasten und Rate-Limits nicht gefährden; das verhindern die
  gesicherten Senken, Fehlerisolierung und die Äquivalenztests. Ein zu
  mächtiger Baukasten kann Fehlbedienung erzeugen; Validierung und
  Live-Ansicht begrenzen das.
