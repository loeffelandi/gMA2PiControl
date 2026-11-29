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

### 1. Zeichenfläche: Bibliothek nach Spike

Vorschlag: `@xyflow/svelte` (Svelte Flow, MIT, aktuell 2.x mit Peer
`svelte ^5.25`) für Fläche, Zoom, Pan, Auswahl und Leitungen; Knoteninhalte,
Palette und Inspektor sind eigene Komponenten.

Task 1.1 ist ein Spike mit Messung: Bundle-Zuwachs, `npm run check`,
`npm run test`, `npm run check:offline`, Bedienung per Touch, Verhalten mit
100 Knoten. Fällt er negativ aus, ersetzt eine schlanke eigene SVG-Fläche die
Bibliothek; die Spec nennt keine Bibliothek und bleibt unverändert.

**Alternative:** eigene SVG-Fläche (~1000 Zeilen für Zoom, Pan, Auswahl,
Routing, Hit-Tests): keine Abhängigkeit, mehr Eigenentwicklung.

### 2. Entwurf als Graph-Modell, Speichern als Patch

Der Editor hält je Graph ein Modell (Knoten, Parameter, Positionen, Leitungen)
im `ConfigStore`-Entwurf. Beim Speichern entsteht ein RFC-7386-Patch nur aus
geänderten Knoten, Parametern und Leitungen; eine gelöschte Leitung ist `null`
unter `wires`. Rückgängig/Wiederholen ist eine Liste von Modelländerungen im
Entwurf; sie verfällt beim Speichern oder Verwerfen.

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
mit Wert, `delta` mit Richtung. Tabwechsel beendet die Erneuerung; Abbruch des
Event-Streams markiert die Werte als veraltet.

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
