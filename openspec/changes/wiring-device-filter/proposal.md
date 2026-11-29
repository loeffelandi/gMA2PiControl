# Proposal

## Why

Große Verdrahtungsgraphen sind auf der Fläche kaum lesbar. Der Standard-Graph
auf dem Pi hat 110 Knoten; 95 davon sind 19 gleich aufgebaute Bankwahl-Ketten,
die fast alle zu `midicraft-enc` gehören. Ein reiner Gerätefilter lässt dort
91 von 110 Knoten stehen – das Gerät ist nicht die Achse, an der die
Unübersicht entsteht. Der Bediener muss nach **Funktionen** drastisch
ausblenden können und trotzdem ganze Funktionen weiterbauen können.

## What Changes

- Die Verdrahtungsansicht gliedert jeden Graphen automatisch in
  **Funktionen** (zusammenhängende Knotengruppen; stark verzweigte
  Verteilerknoten wie der Bank-Modifier trennen Funktionen, statt sie zu
  verbinden). Gleich aufgebaute Funktionen werden unter einer Überschrift mit
  Anzahl zusammengefasst („Bank wählen (19)“).
- **Funktionsfilter** als Mehrfachauswahl: nur die gewählten Funktionen sind
  sichtbar, jeweils vollständig.
- Der bestehende Einzel-Gerätefilter wird zur **Mehrfachauswahl** (Chips) und
  wählt Funktionen aus, die ein gewähltes Gerät enthalten. Er schränkt auch die
  Funktionsliste ein.
- Bei jedem Filterwechsel werden die sichtbaren Funktionen als getrennte
  Blöcke **neu angeordnet** und eingepasst – nur in der Ansicht, ohne die
  Positionen im Entwurf zu ändern.
- Bearbeiten unter Filter blendet nie Knoten aus (neue Knoten bleiben
  sichtbar); Verschieben unter Filter wirkt nur auf die Ansicht, mit
  sichtbarem Hinweis.
- Fläche, Liste, Suche und Auswahl folgen derselben Sichtbarkeit. Gilt für
  eigene Graphen und die Standard-Szenarien.

## Capabilities

### New Capabilities

- _(keine)_

### Modified Capabilities

- `graph-editor`: Funktions- und Gerätefilter, Teilansicht und
  Ansichts-Neuordnung in der Verdrahtungsoberfläche. Die Capability entsteht
  mit Change `wiring-graph-editor` und liegt noch nicht in den Hauptspecs;
  dieser Change setzt dessen Archivierung voraus.

## Impact

- Web-UI: `GraphEditor`, `GraphWorkspace`, `StandardView`, `GraphCanvas`,
  `NodeList`, Hilfslogik in `web/src/lib/graph/`; ersetzt den bereits
  ausgelieferten Einzel-Gerätefilter (Commit `0e19cbc`).
- Keine API-, Daemon- oder TOML-Änderungen; Filter und Anordnung sind reiner
  Client-Zustand.
- Deploy wie üblich über Web-Build und `deploy/install.sh`.
