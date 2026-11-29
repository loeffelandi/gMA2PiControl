# Design

## Context

Siehe proposal.md – Why. Ausgeliefert ist ein Einzel-Gerätefilter
(`deviceFilter: string` im `GraphEditor`, `<select>` in `GraphWorkspace` und
`StandardView`; Sichtbarkeit „gewähltes Gerät oder Knoten ohne Gerät“). Er
wird durch diesen Change ersetzt.

Messung am Standard-Graphen des Pi (110 Knoten, 106 Leitungen):

| Gliederung | Ergebnis |
| --- | --- |
| Gerätefilter `midicraft-enc`, ungerichteter Teilgraph | 91 sichtbar |
| Gerätefilter `midicraft-enc`, gerichtet (Vorgänger + Nachfolger) | 87 sichtbar |
| Zusammenhang ohne Knoten ≥ 8 Nachbarn | 22 Gruppen: 19 × Bankwahl (je 5), Screen-Modus (8), Nipple-LED (4), Fine-LED (2) |

Der einzige Verteiler ist `bank_modifier` (19 Nachbarn); der nächstgrößte
Knoten hat 4. Gerätezuordnung kommt aus `deviceOf` in `devices.ts`, das
Spaltenlayout aus `arrange()` in `layout.ts`, die Kennparameter-Zeile eines
Knotens aus `detail()` in `GraphCanvas.svelte`.

## Goals / Non-Goals

**Goals:**

- Funktionen automatisch erkennen, benennen, gleich aufgebaute gruppieren
- Funktions- und Gerätefilter als Mehrfachauswahl, eine Sichtbarkeitsquelle
  für Fläche, Liste, Suche und Auswahl
- Ansichts-Layout in Blöcken je Funktion, Entwurf bleibt unberührt

**Non-Goals:**

- Zusammenklappen gleicher Ketten zu einem Knoten; Dimmen statt Ausblenden
- Gruppierungs-Metadaten vom Daemon; Persistenz des Filters
- Dauerhaftes Umschreiben der Koordinaten durch den Filter

## Decisions

### D1: Funktion = Zusammenhang ohne Verteiler

Leitungen ungerichtet betrachten, Verteiler (≥ 8 verschiedene Nachbarknoten,
Konstante `HUB_NEIGHBOURS = 8`) beim Zusammenhang überspringen und danach jeder
angrenzenden Funktion zuschlagen. Knoten ohne Leitung bilden die Sammelfunktion
„Nicht verdrahtet“. Reine Funktion `functionsOf(model)` in einem neuen Modul
`web/src/lib/graph/functions.ts`.

**Alternativen:** ID-Präfixe (`bank_key5`) – greifen nur im Standard-Graphen.
Daemon-Metadaten – API-Änderung, eigene Graphen hätten keine. Gerichtete
Signalwege ab Gerät – gemessen 87/110, löst das Problem nicht.

### D2: Name und Gruppe

Name: Typbezeichnung der Endknoten plus deren Kennparameter in derselben Form
wie die Detailzeile der Knoten (`detail()` wird dafür in eine gemeinsam
nutzbare Funktion herausgezogen); mehrere Endknoten mit „ · “ verbunden,
gekürzt. Gruppe: Funktionen mit gleicher Signatur (sortierte Typen ohne
Verteiler plus Anzahl Leitungen) stehen unter der Typbezeichnung ihrer
Endknoten mit Anzahl. Einzelfunktionen stehen ohne Überschrift.

### D3: Gerätefilter wählt Funktionen, nicht Knoten

Zugelassen = Funktionen mit mindestens einem Knoten eines gewählten Geräts
(Verteiler zählen mit). Sichtbar = gewählte Funktionen ∩ zugelassene, oder alle
zugelassenen ohne Funktionsauswahl. Das ersetzt den ursprünglich geplanten
Teilgraph-Walk; eine Funktion wird nie zerschnitten.

### D4: Sichtbarkeit als Momentaufnahme

Beim Filterwechsel wird die Menge sichtbarer IDs berechnet und gespeichert.
Danach gesetzte oder eingefügte Knoten kommen hinzu („angeheftet“), gelöschte
fallen weg; Leitungsänderungen ändern die Menge nicht. Erst der nächste
Filterwechsel rechnet neu. So blendet Bearbeiten nie aus, und die
Funktionsliste darf trotzdem live aus dem Modell abgeleitet werden. Beim
Filterwechsel wird `selection` auf die sichtbare Menge gekürzt.

### D5: Layout-Overlay in Blöcken

Bei aktivem Filter: je sichtbarer Funktion `arrange()` auf ihr Teilmodell
(ohne Verteiler), Blöcke in Reihenfolge der Funktionsliste untereinander mit
festem Abstand, Verteiler in einer eigenen Spalte links. Ergebnis ist eine
Positions-Map nur fürs Zeichnen, die `shown`/`placed` statt der
Entwurfspositionen verwenden. Verschieben (Ziehen, Tastatur) und
`arrangeAll` schreiben bei aktivem Filter in diese Map statt über `edit`.
Angeheftete neue Knoten erhalten im Entwurf ihre Position wie bisher
(`freeSpot` in Entwurfskoordinaten) und im Overlay einen freien Platz unter
dem letzten Block. Ohne Filter gibt es keine Map.

**Alternative:** Positionen unter Filter in den Entwurf schreiben – verworfen,
Koordinaten aus der Blockansicht passen nicht in das Gesamtlayout, Knoten
springen nach „Alle“ und füllen die Undo-Historie.

### D6: Eine Filterleiste für beide Ansichten

Neue Komponente `ViewFilter.svelte`, genutzt von `GraphWorkspace` und
`StandardView` (ersetzt das doppelte `<select>`): Gerätechips mit Farbe und
`aria-pressed`, Schaltfläche „Funktionen“ mit aufklappbarer, scrollbarer
Checkbox-Liste (Gruppenüberschrift wählt alle Mitglieder), „Alle“ je Achse,
Filterhinweis „Gefilterte Ansicht – Positionen werden nicht gespeichert“.
Container behält `data-testid="wiring-device-filter"`.

## Risks / Trade-offs

- **[Risk] Verteiler-Schwelle passt nicht für eigene Graphen** → Ein Knoten mit
  7 Nachbarn verschmilzt Funktionen. Mitigation: Konstante zentral, Tests mit
  Standard-Fixture; Anpassung ohne Spec-Änderung des Mechanismus.
- **[Risk] Namen ungenau** → Endknoten ohne Kennparameter ergeben generische
  Namen. Mitigation: Gruppe plus laufende Nummer als Rückfall.
- **[Risk] Verschobene Knoten unter Filter gehen verloren** → Beim Filterwechsel
  verworfen. Mitigation: Hinweis in der Filterleiste; Spec legt es fest.
- **[Risk] Control-Zuordnung zum ersten Gerät** → Zwei Geräte mit gleichem
  Profil teilen Control-IDs; `deviceOf` ordnet sie dem ersten zu. Bestehendes
  Verhalten, hier nur dokumentiert.

## Migration Plan

Kein Datenmigrationsbedarf. Ersetzt den Einzel-Gerätefilter vollständig.
Reihenfolge: `wiring-graph-editor` vor diesem Change archivieren, damit die
Haupt-Spec `graph-editor` ihren Purpose erhält. Auslieferung: Web-Build,
`deploy/install.sh`, Hard-Reload. Rollback: vorherigen Web-Build ausrollen.
