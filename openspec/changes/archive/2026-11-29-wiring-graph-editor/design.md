# Design

## Context

Siehe `proposal.md`. Voraussetzung ist `signal-graph-runtime` (Teil A):

- `GET /api/graph/nodes` beschreibt jeden Knotentyp mit Kategorie, Art,
  Ports (Signaltyp, Pflicht) und Parametern in der Feldbeschreibung des
  Konfigurationskatalogs.
- Graphen liegen als `[graphs.<id>]` mit `nodes` und `wires` („Eingang →
  Quelle“) in der Konfiguration und werden über `PUT /api/config` mit
  Generation und Feldfehlern gespeichert.
- `POST /api/graph/watch`, `GET /api/graph/state` und die Bus-Meldung
  `graph_signals` liefern Live-Werte; `GET /api/graph/standard` den impliziten
  Graphen.
- Im Frontend gibt es den gemeinsamen `ConfigStore` (Entwürfe, Generation,
  Konflikt), die Feldkomponenten unter `web/src/lib/settings/fields/` und den
  Learn-Ablauf (`LearnPanel`).

## Goals / Non-Goals

**Goals:**

- Ein Editor, der keinen Knotentyp kennt: Palette, Ports und Inspektor
  entstehen aus dem Katalog.
- Verdrahten mit Maus, Touch und Tastatur; Live-Werte im Betrieb.
- Speichern ausschließlich über den vorhandenen Konfigurationspfad.

**Non-Goals:**

- Keine Laufzeit- oder Backend-Änderungen außer fehlenden Katalogangaben.
- Keine Simulation, kein gleichzeitiges Bearbeiten mehrerer Clients.

## Decisions

### 1. Zeichenfläche: eigene SVG-Fläche

Entschieden nach dem Spike (Task 1.1): **eigene SVG-Fläche**, keine
Bibliothek. Der Spike band `@xyflow/svelte` 2.0.3 mit 100 Knoten, Typ-Handles und
Zoom in eine Wegwerf-Kopie von `web/` ein (`svelte` auf `^5.25` angehoben):

| Messung | ohne | mit `@xyflow/svelte` |
| --- | --- | --- |
| JS | 216,8 kB (72,9 kB gzip) | 410,4 kB (135,4 kB gzip) |
| CSS | 27,1 kB (5,7 kB gzip) | 43,2 kB (8,4 kB gzip) |
| `npm run check` | 0 Fehler | 0 Fehler |
| `npm run check:offline` | sauber | sauber |
| Vitest | grün | Mount scheitert in jsdom (`ResizeObserver` fehlt) |

Gründe gegen die Bibliothek:

- **Gewicht:** rund +190 kB JS (+62 kB gzip) und eine Anhebung von `svelte`
  für eine Oberfläche, die auf einem Pi im LAN läuft.
- **Prüfbarkeit:** Knoten und Leitungen entstehen dort erst nach gemessenen
  Größen (`ResizeObserver`); in jsdom lassen sich Leitungen, Ports und
  Ziehen deshalb nicht prüfen. Eine eigene Fläche rechnet die Knotengröße aus
  der Portzahl und ist deterministisch testbar.
- **Eigenes Verhalten:** Port-Formen nach Signaltyp, Typprüfung beim Ziehen,
  Ersetzen-Nachfrage, tastaturbedienbare Verdrahtung und die Listenansicht
  müssten ohnehin um die Bibliothek herum gebaut werden; übrig bliebe vor
  allem Zoom, Verschieben und Leitungsform.

Nicht gemessen wurden Touch-Bedienung und Bildrate mit 100 Knoten der
Bibliothek: Die Entscheidung stützt sich auf Gewicht und Prüfbarkeit. Die
eigene Fläche zeichnet nur sichtbare Knoten und nutzt Pointer-Events für Maus
und Touch; ihre Bedienung wird in der Abnahme (4.3) auf Desktop und Tablet
geprüft. Die Spec nennt keine Bibliothek und bleibt unverändert.

**Alternative (verworfen):** `@xyflow/svelte` für Fläche, Zoom, Pan und
Leitungen.

### 2. Entwurf als Graph-Modell, Speichern als Patch

Der Editor hält je Graph ein Modell (Knoten, Parameter, Positionen, Leitungen)
im `ConfigStore`-Entwurf. Beim Speichern entsteht ein RFC-7386-Patch nur aus
geänderten Knoten, Parametern und Leitungen; eine gelöschte Leitung ist `null`
unter `wires`. Rückgängig/Wiederholen ist eine Liste von Modelländerungen im
Entwurf; sie verfällt beim Speichern oder Verwerfen.

Der Entwurf merkt sich den gespeicherten Graphen, von dem er ausging. Ändert
ein anderer Client den Graphen, werden die eigenen Änderungen auf den neuen
Stand gelegt (Rebase, ohne Rückgängig-Schritte), statt dessen Werte beim
Speichern zurückzuschreiben. Wurde der Graph anderswo gelöscht, legt der
Entwurf ihn ganz neu an.

### 3. Typprüfung im Client, Wahrheit im Backend

Der Client prüft Typgleichheit, belegte Eingänge und Schleifen ohne
Zustandsknoten (Kategorie „Zustand“ aus dem Katalog) schon beim Ziehen, damit
der Benutzer sofort Rückmeldung bekommt. Die Backend-Validierung bleibt
maßgeblich; ihre Feldfehler (`graphs.<id>.nodes.<knoten>.<feld>`) werden auf
Knoten, Port oder Feld abgebildet.

### 4. Signaltypen: Farbe und Form

Je Typ eine Farbe und eine Port-Form (bool Kreis, pulse Raute, delta Pfeil,
number Quadrat) plus Beschriftung; Leitungen übernehmen Farbe und Strichart.
Damit sind Typen nicht nur über Farbe unterscheidbar.

### 5. Verdrahten ohne Ziehen

Der Inspektor zeigt je Eingang eine Auswahlliste der typpassenden Ausgänge
aller Knoten des Graphen („Knoten · Port“). Das ist der Tastatur- und
Touch-Weg und die Grundlage der Listenansicht bei schmalen Fenstern; beide
erzeugen dieselben Modelländerungen wie das Ziehen.

### 6. Live-Ansicht

Beim Öffnen eines Graphen: `GET /api/graph/state`, dann Watch-Lease alle 5 s
erneuern und `graph_signals` vom vorhandenen Event-Stream anwenden. Pegel als
an/aus, Impulse als kurzes Aufleuchten (Animation ohne Layout-Arbeit), Zahlen
mit Wert, `delta` mit Richtung. Impulse und Encoder-Schritte stehen nicht in
`nodes` (sie sind nach der Auswertung wieder weg), sondern in `events` der
Meldung; dieses Feld ist der Nachtrag in Teil A (Task 1.2). Tabwechsel beendet
die Erneuerung; Abbruch des Event-Streams markiert die Werte als veraltet.

### 7. Learn im Inspektor

Der Eingangsknoten nutzt den vorhandenen Mapping-Learn (`/api/learn/*`): Er
gibt gehaltene Controls frei und verhindert MA-Aktionen während des Lernens.
Ergebnis setzt Control (und optional Gerät).

### 8. Standard-Szenarien und einfache Abschnitte

Die Graphliste zeigt „Standard-Szenarien“ aus `GET /api/graph/standard`,
schreibgeschützt, solange `standard_scenarios = "on"`. „Zum Bearbeiten
übernehmen“ erklärt die Folge und speichert Graph plus
`standard_scenarios = "off"` in einem Patch. Der Hinweis „durch Graph ersetzt“
in den einfachen Abschnitten (aus Teil A) wird zum Verweis auf diesen Graphen.

### 9. Vorlagen als Fixtures

Vorlagen sind kleine Graph-Fragmente in `web/src/lib/graph/templates/` mit
Platzhaltern für Controls. Einfügen erzeugt gewöhnliche Knoten mit neuen IDs.
Ein Test validiert jede Vorlage gegen das Backend (Fixture aus Teil A), damit
Vorlagen nicht veralten.

### 10. Platzierung und Navigation

Neuer Tab „Verdrahtung“ nach „Mapping“. Die zuletzt gewählte Graph-ID steht in
der URL (`#/wiring/<id>`), damit Verweise aus anderen Tabs funktionieren.

## Risks / Trade-offs

- **Bibliothek bringt Gewicht oder bricht Offline** → Spike mit Messung,
  revidierbare Entscheidung (1).
- **Client- und Backend-Prüfung laufen auseinander** → Backend maßgeblich,
  Client-Regeln aus dem Katalog abgeleitet, Vorlagen und Fixtures gegen die
  Backend-Validierung.
- **Große Graphen auf kleinen Geräten** → Suche, Zoom, Listenansicht.
- **Live-Ansicht erzeugt Last** → Lease nur bei offenem Tab, Drosselung im
  Daemon (Teil A).

## Migration Plan

Rein additiv: neuer Tab und neue Komponenten. Rollback durch vorherigen
`web/dist`-Build; die Graphen in der Konfiguration bleiben gültig und laufen
weiter.

## Open Questions

Keine, die Specs oder Aufgabenstruktur ändern. Detailgestaltung (Farben,
Abstände, Animationsdauer) folgt den Design-Tokens.
