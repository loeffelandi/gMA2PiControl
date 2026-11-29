# Design

## Context

Siehe `proposal.md` für Motivation und Scope. Ausgangslage im Code:

- `process_input` (`ma2pi/pipeline.py`) behandelt in dieser Reihenfolge:
  Geräteverlust, aktiven Learn-Lauf, Geräte-Learn, den Filter der
  Shutdown-Kombination (`power.filter`), dann `dispatch`: zuerst
  `PlaybackRouter.handle`, sonst `MappingEngine.handle`.
- `InputEvent` kennt `key` (1/0), `encoder` (relative Schritte) und `value`
  (absolut, 0–1).
- Die Engine führt gehaltene Tasten je `(device, control)` und zählt Halter je
  Konsolen-Taste (`_keyname_holders`), ohne Besitzer. Hold-Upgrades hängen an
  `_pending_hold[(device, control)]`. Encoder laufen über `EncoderState`
  (Akkumulation, Beschleunigung, Rate-Limit).
- Fest verdrahtet: der momentane Screen-Modifier (`_screen_encoder_requested`,
  `screen_modifier_hook`), der feste Screen-Modus im `Ma2Client`
  (`_screen_mode`, wird **nur** per Taste umgeschaltet und übersteht
  Reconnect und Geräteverlust), Fine-/Nipple-LED (`_install_modifier_hooks`,
  `LedOutput.set_fine`/`set_nipple`), Auflösung (`encoder_resolution`,
  Klick-Pfad in `_press`) und die Modus-LED.
- LED-Protokolle je Gerät existieren bereits: `feedback/encoders.py`
  (`midicraft-v2`, `asl-mk2`, Palette, `LedEncoder`). `LedOutput` ist nur der
  ASL-Weg der festen `[led]`-Funktionen.
- Das Executor-Feedback fragt Executor-Zustände per Playback-Polling ab
  (`feedback/service.py`, `topology`), aber nur für eigene LED-Ziele.
- `encoder-mode-led-ui` hat Katalog, Formulare und `config/bindings.py`
  gebaut; das bleibt die Basis für Knotenparameter.

## Goals / Non-Goals

**Goals:**

- Ein Baukasten aus typisierten Knoten, der Zustände, Logik und Rückkopplung –
  auch mit Konsolenzuständen – ausdrücken kann, ohne Python-Hartcodierung je
  Idee.
- Die heutigen Szenarien laufen als Graph und verhalten sich identisch.
- Eingabesicherheit unverändert: keine hängenden Tasten, kein Replay, keine
  Rate-Limit-Umgehung, keine Befehlsfluten.
- Der Knotenkatalog ist so vollständig beschrieben, dass Teil B den Editor
  ohne Wissen über einzelne Typen bauen kann.

**Non-Goals:**

- Editor (Teil B), Skript-Knoten, Simulation, Persistenz von Zuständen.
- Ablösen des Mappings; Graphen in eigenen Dateien.

## Decisions

### 1. Datenflussgraph, nicht Regelliste oder Zustandsautomat

Ein Graph aus Knoten mit typisierten Ports und Leitungen. Eine Regelliste kann
keine Rückkopplung und keine geteilten Zustände darstellen; ein
Zustandsautomat zwingt jede Idee in Tabellen. Der Datenflussgraph ist das
Modell von n8n/ShowCockpit und lässt sich direkt zeichnen.

**Verworfen:** Lua/Python-Skript je Taste (nicht visuell, Risiko im
Eingabepfad); Node-RED als zweiter Dienst (anderer Sicherheits- und Update-Pfad).

### 2. Vier Signaltypen, keine stille Umwandlung

| Typ | Bedeutung | Beispiel |
|---|---|---|
| `bool` | Pegel | Taste gehalten, Executor läuft, LED an |
| `pulse` | Einzelereignis | gedrückt, losgelassen, Takt |
| `delta` | relative Encoder-Schritte | Encoder-Drehung |
| `number` | Zahlenwert | Fader 0–1, Index, Faktor, Farbe |

Typwechsel sind eigene Knoten (Flanke, Umschalter, Vergleich, Auswahl). `delta`
ist bewusst nicht `number`: ein Ereignisstrom, der nicht gehalten werden darf.

### 3. Auswertung: rein, ereignisgetrieben, Wirkungen am Ende

Die Auswertung ist eine reine Funktion `(Zustand, Ereignis) → (neuer Zustand,
Wirkungen)`:

1. Beim Laden entsteht ein Ausführungsplan: topologische Reihenfolge; Leitungen
   aus einem Zustandsknoten zurück lesen den Wert der vorherigen Auswertung.
2. Ein Ereignis (Eingabe, Konsolenzustand, Timer) setzt Quellknoten und wertet
   nur die abhängigen Knoten genau einmal aus.
3. Ausgänge erzeugen Wirkungen, die erst nach der Auswertung in Reihenfolge an
   die gesicherten Pfade gehen. Kern ohne Hardware testbar.

Takt und Verzögerung melden Fälligkeiten; die Encoder-Schleife
(`run_encoder_loop`, 5 ms) ruft `graph.tick(now)` mit, ohne neuen Task.

**Verworfen:** Auswertung je Leitungsänderung (Glitches); Task je Knoten.

### 4. Schleifen nur über Zustandsknoten, plus harte Grenze

Zustandsknoten: Umschalter, Zyklus, Verzögerung, Takt. Schleifen ohne sie
lehnt die Validierung ab (Tiefensuche; Meldung nennt den Zyklus). Eine
Schrittgrenze je Auswertung (10 × Knotenzahl) fängt Fehler der Laufzeit ab;
Überschreitung legt den Graphen still (Entscheidung 10).

### 5. Position im Eingabepfad: in `dispatch`

```text
Queue → Geräteverlust / Learn / Geräte-Learn / power.filter
      → dispatch(event):
           GraphRuntime.on_event(event)  ── consumed? ──► fertig
           PlaybackRouter.handle(event) oder MappingEngine.handle(event)
```

- Learn und Shutdown-Filter bleiben vorgelagert: Ein Graph kann weder Learn
  stören noch die Kombination MA + Off + Please brechen.
- „Standard-Belegung“ ruft denselben Rest von `dispatch` (Playback, dann
  Mapping) mit dem Originalereignis auf, also mit Gerät, Bank und Note.
- Ein Control gilt als übernommen, sobald ein aktiver Eingangsknoten `consume`
  setzt. Die Engine kennt den Graphen nur über eine Protocol-Schnittstelle
  (`GraphSinks`); Importrichtung `config` ← `graph` ← `mapping`/`pipeline`
  (ADR-0028).

### 6. Eigenes Halte-Register für Graph-Eingänge

Übernommene Controls erreichen die Engine nicht und stehen daher nicht in deren
Register. Die Laufzeit führt deshalb ein eigenes Register `(device, control) →
gehalten` für alle Eingänge, die Graphen lesen. Daraus folgen:

- `held` ist „irgendein passendes Gerät hält“.
- Geräteverlust, Verbindungsverlust, Learn-Start setzen `held` falsch, **ohne**
  `released`-Impuls (sonst schalten Umschalter bei Steckerziehen um).
- Nach einem Tausch werden die gehaltenen Eingänge in die neuen Quellknoten
  übertragen.

### 7. Kein Replay: Wirkungs- und Anzeigeausgänge

Ausgänge sind entweder **Wirkung** (MA-Taste, MA-Befehl, Screen-Taste,
Encoder-Klick, Auflösung, Playback-Taste/-Fader) oder **Anzeige** (LED,
Status-Signal, Log). Nach Start und Tausch ist jeder Wirkungsausgang „unscharf“:
Er reagiert erst auf einen Wechsel, der danach entsteht. Anzeigeausgänge geben
sofort den aktuellen Wert aus. Das erfüllt „Mapping-Tausch ohne Replay“ auch
für Pegel, die beim Tausch schon wahr sind, und verhindert, dass eine
`Konstante = true` beim Start eine Taste drückt.

### 8. Ausgänge nutzen die gesicherten Pfade

- **MA-Taste:** Das Tasten-Register der Engine wird um **Besitzer** erweitert:
  `acquire(owner, keyname)` / `release_owner(owner)`. Mapping-Halter bleiben
  `(device, control)`, Graph-Halter `graph:<graph>.<knoten>`. Die Zählung je
  Konsolen-Taste bleibt die einzige Stelle, die Press/Release sendet.
  Hold-Upgrades bekommen eine eigene Liste je Besitzer.
- **Encoder-Ziel:** je Knoten ein `EncoderState`; `screen` und `resolution`
  werden je Schritt gelesen; wechselt `screen` bei offenen Schritten, wird
  vorher geflusht.
- **Encoder-Klick / Auflösung:** wie `_slot_press_holders`; Ziel beim Drücken
  festgehalten.
- **Playback-Taste/-Fader:** über den `PlaybackRouter` mit derselben
  Transportwahl (MIDI-Remote oder Web Remote) wie Mapping-Ziele.
- **LED:** über `feedback/encoders.py` (`encoder_for(profile.led_feedback)`)
  mit Zustands-Cache je `(device, note)`; die festen `[led]`-Funktionen der ASL
  nutzen den `asl-mk2`-Weg. Ein Gerät ohne LED-Protokoll ist ein
  Validierungsfehler. Farben sind Palettennamen oder Rohwerte des Protokolls,
  Helligkeit Stufe (aus/dunkel/hell) oder Rohwert, wo das Protokoll ihn kennt –
  so lassen sich die heutigen ASL-Werte (z. B. Index 121, Helligkeit 25) exakt
  abbilden.
- **Weiche (bool):** bindet den Ausgang vom Drücken bis zum Loslassen – wie
  „Bankbindung gehaltener Tasten“.
- **LED-Besitz:** `check_led_note_owner` zählt LED-Knoten, `[led]`-Funktionen und
  Executor-Feedback-Ziele als Verwender je `(device, note)`.

### 9. Wirkungsbremse

Jeder Wirkungsausgang hat ein Token-Bucket (10/s, Burst 10). Überzählige
Wirkungen werden verworfen und gezählt; eine Warnung je Sekunde mit Graph und
Knoten geht ins Log. Releases sind ausgenommen. Schützt vor Takt → MA-Befehl
und ähnlichen Fluten (ADR-0005), ohne den globalen Rate-Limiter zu ändern.

### 10. Fehlerisolierung statt Abbruch

`on_event` fängt Ausnahmen je Graph: Ausgänge freigeben, Graph als `fault`
markieren (Status, Log), andere Graphen und Mapping laufen weiter. Reaktivierung
nur durch die nächste angewendete Konfiguration.

### 11. Executor-Zustand als Eingang

Das Executor-Feedback bekommt eine zweite Quelle von Abfragezielen: aktive
Graphen melden `(page, executor)` an. Der Poller fragt die Vereinigung ab,
unabhängig von `feedback.enabled`; LED-Ausgabe des Feedbacks bleibt an
`feedback.enabled` gebunden. Jede Änderung von läuft/Fader/Farbe erzeugt ein
Graph-Ereignis. Ohne Verbindung oder bei unbelegtem Executor: `valid = false`,
`running = false`, `fader = 0`. „Aktuelle Master-Page“ nutzt dieselbe
Auflösung wie das Feedback.

**Warum:** Erst damit sind Rückmeldeschleifen mit der MA möglich
(Executor läuft → LED, Executor läuft → Weiche).

**Alternative:** eigener Poller im Graph. Verworfen: doppelte Abfragen, zweite
Stauprüfung, zwei Wahrheiten.

### 12. Persistenz als Tabellen mit Schlüsseln

```toml
[graph]
standard_scenarios = "on"        # "off" nach Übernahme

[graphs.ebene]
title = "Zweitbelegung"
enabled = true

[graphs.ebene.nodes.layer]
type = "input.control"
control = "asl_button_2"
x = 40
y = 80

[graphs.ebene.nodes.key]
type = "input.control"
control = "asl_click_1"
consume = true

[graphs.ebene.nodes.route]
type = "route.switch"
signal = "bool"
outputs = 2

[graphs.ebene.nodes.a]
type = "ma.hardkey"
hardkey = "PAGE"

[graphs.ebene.nodes.b]
type = "ma.hardkey"
hardkey = "MACRO"

[graphs.ebene.wires]
"route.in"     = "key.held"
"route.select" = "layer.held"
"a.held"       = "route.out0"
"b.held"       = "route.out1"
```

- Schlüssel „Eingang → Quelle“ erzwingt höchstens eine Leitung je Eingang und
  passt zu RFC-7386-Patches (einzelne Leitung ändern oder mit `null` löschen).
- IDs: `[a-z0-9_-]+`, Länge ≤ 48. `x`/`y` sind Oberflächendaten, von Laufzeit
  und Validierung ignoriert.

**Alternativen:** Listen (`[[graphs.x.wires]]`) – Patches ersetzen sie ganz,
Duplikate möglich; JSON-Blob – nicht lesbar, bricht ADR-0006.

### 13. Knotentypen sind Registry-Einträge

`NodeType`: Kennung, Kategorie, Art (Quelle, Logik, Zustand, Wirkung,
Anzeige), Ports als Funktion der Parameter, Parameter als Feldbeschreibungen
aus `config/catalog/spec.py`, reine `evaluate`-Funktion. Registry und
`GET /api/graph/nodes` sind dieselbe Liste; ein Test vergleicht Registry,
Katalog und Laufzeit. Module je Kategorie unter `ma2pi/graph/nodes/`, je unter
400 Zeilen. Parametergrenzen kommen aus `config/limits.py`.

### 14. Tausch im Betrieb

1. Neue Konfiguration validieren – Fehler → alte bleibt.
2. Engine einfrieren, `graph.release_all()`.
3. Neuen Plan bauen; Zustände bei gleicher ID, Typ und Parametern übernehmen.
4. Gehaltene Eingänge aus dem Graph-Register übertragen; alle Wirkungsausgänge
   unscharf (Entscheidung 7); Anzeigeausgänge aktualisieren.
5. Abfrageziele für Executor-Zustände neu melden; entfrieren.

### 15. Standard-Szenarien als impliziter Graph

`compile_standard(config) → Graph` erzeugt aus `keys.*.screen_mode` (inklusive
Bank-Ebenen), `keys.*.encoder_press`, `screen_encoders`,
`screen_mode.momentary`, `encoder_resolution` und `[led]` einen Graphen mit
reservierter ID `standard`. Er ersetzt `SCREEN_ENCODER_MODIFIER`,
`screen_modifier_hook`, `_install_modifier_hooks`, die Moduslogik im
`Ma2Client` und die `set_fine`/`set_nipple`-Hooks.

```mermaid
flowchart LR
  T["Control: Screen-Taste<br/>consume"] -- pressed --> TG["Umschalter<br/>screen_mode"]
  MA["Hardkey-Auslöser MA"] -- held --> OR["Oder"]
  TG -- state --> OR
  OR -- effective --> LED["LED Modus<br/>an=Grün / aus=Rot"]
  OR -- effective --> ET["Encoder-Ziel Slot n<br/>screen"]
  E["Control: Encoder n<br/>consume"] -- delta --> ET
  TG -- state --> S1["Status-Signal<br/>screen_mode"]
  MA -- held --> S2["Status-Signal<br/>screen_modifier"]
  OR -- effective --> S3["Status-Signal<br/>screen_effective"]
  FN["Control: cycle_modifier"] -- held --> LF["LED Fine<br/>an=127 / aus=25"]
  NP["Hardkey-Auslöser NIPPLE"] -- held --> LN["LED Nipple<br/>an=116/127 / aus=121/25"]
```

Der Umschalter des Screen-Modus behält seinen Zustand bei Reconnect und
Geräteverlust (Entscheidung 6 betrifft nur `held`) – genau wie `_screen_mode`
heute.

Äquivalenz ist das Tor: Die bestehenden Engine-, Client- und LED-Tests laufen
zusätzlich mit implizitem Graphen und müssen unverändert bestehen. Eckfälle,
die der Graph nicht exakt nachbildet, bleiben vorerst in der Engine und stehen
als Einschränkung in den Tasks.

Übernahme: `GET /api/graph/standard` liefert den Graphen in Konfigurationsform;
ein Patch schreibt ihn unter neuer ID und setzt `standard_scenarios = "off"`.
Ohne Abschalten scheitert die Validierung an doppelten LED-Noten und
Status-Signalen – keine Sondermarkierung nötig.

### 16. Veraltete Bindungsfelder

`config/bindings.py` bleibt als Teil des Kompilierers (Auflösung von `auto`,
Existenzprüfung), im Katalog `deprecated`, im Formular nicht gerendert.
Entfernung in einem späteren Change.

### 17. Status und Beobachtbarkeit

- `status.signal`-Knoten schreiben in `status.signals`; die drei Modusfelder
  sind Aliase der wohlbekannten Namen. `status.graphs[id] = {active, fault}`.
- Beobachter: `POST /api/graph/watch` (Lease 10 s, PIN und Schreibregeln wie
  alle schreibenden Aufrufe), Bus-Meldung `graph_signals` höchstens alle 100 ms,
  nur Änderungen; `GET /api/graph/state` für den Gesamtstand.

**Verworfen:** Lease über die Gegenrichtung des Event-Streams – der ist reine
Server-Richtung.

### 18. ADR

ADR-0031 „Verdrahtungsgraph als Logikschicht über dem Mapping“ (`Proposed`):
Entscheidungen 1, 3, 5, 7, 8, 12 und 15; Verweise auf ADR-0005, 0006, 0007,
0025, 0028 und 0029.

## Risks / Trade-offs

- **Eingabepfad komplexer** → reine Auswertung mit Wirkungsliste, gesicherte
  Pfade als einzige Schreibwege, Fehlerisolierung, Äquivalenztests.
- **Latenz** → Auswertung pro Ereignis O(abhängige Knoten); Messung in Task 6.2
  (Ziel < 1 ms je Ereignis bei 100 Knoten auf dem Pi).
- **Fehlbedienung** → Typen, Schleifenregel, LED-Besitz, Wirkungsbremse, Kein
  Replay, Abschalten ohne Löschen, Stilllegen gestörter Graphen.
- **Hängende Tasten bei Weichen/Zuständen** → Besitzer-Freigabe, Bindung beim
  Drücken, Tests mit Ebenenwechsel während gehaltener Taste.
- **Mehr Abfragelast durch Executor-Zustände** → gemeinsamer Poller,
  zusammengefasste Bereiche, vorhandene Stauprüfung.
- **Standard-Szenarien weichen ab** → Äquivalenztests, Rückfall je Szenario.
- **Parallele Änderung an `config_store/`** (`device-profile-files`) → nur
  vorhandener Patch- und Validierungspfad; Reihenfolge der Archivierung
  abstimmen.

## Migration Plan

1. Kern ohne Wirkung auf bestehende Pfade: Modell, Validierung, Registry,
   Auswertung, Ausgänge; Konfigurationen ohne `[graphs]` unverändert.
2. Impliziten Graphen aktivieren, feste Hooks entfernen (nach grünen
   Äquivalenztests).
3. API, Status, Beobachter, Executor-Zustand.
4. Hardware-Abnahme auf dem Pi mit TOML-Graphen.
5. Rollback: vorherigen Build und `web/dist` wiederherstellen; Konfiguration mit
   `[graphs]` vorher sichern, weil ältere Parser die Tabelle ablehnen.

## Open Questions

Keine, die Specs oder Aufgabenstruktur ändern. Details der Kompilierung
einzelner Eckfälle (Hold-Upgrade übernommener Tasten) klären die
Äquivalenztests.
