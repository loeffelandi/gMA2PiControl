# Tasks

## 1. Vorbereitung

- [x] 1.1 Spike Zeichenfläche (entschieden: eigene SVG-Fläche, Messwerte in `design.md`): `@xyflow/svelte` in einer Wegwerf-Seite mit drei Knoten, Typ-Handles und Zoom einbinden, `svelte` auf `^5.25` anheben; messen: Bundle-Zuwachs, `npm run check`, `npm run test`, `npm run check:offline`, Touch-Bedienung, 100 Knoten. Ergebnis (Bibliothek oder eigene SVG-Fläche) in `design.md` Entscheidung 1 festhalten.
- [x] 1.2 (Ergebnis: Kategorie, Art, Ports, Portregeln und Parameter reichen. Nachtrag in Teil A: Impulse und Encoder-Schritte fehlten in der Live-Meldung, `graph_signals` trägt jetzt `events`; Backend-Feldfehler zu Controls, deren Art einen Port nicht kennt, bleiben maßgeblich) Prüfen, ob `GET /api/graph/nodes` alles liefert, was der Editor braucht (Kategorie, Art, Ports, Portregeln, Parameter); fehlende Angaben als Nachtrag in Teil A anlegen statt im Editor hart zu codieren.

## 2. Modell und Speichern

- [x] 2.1 `web/src/lib/api.ts`: Typen und Aufrufe für Knotenkatalog, Standard, Watch und State; Test für Antwortformen und Fehlerpfad.
- [x] 2.2 Graph-Modell im `ConfigStore`-Entwurf mit Patch-Bildung (nur geänderte Knoten, Parameter, Leitungen; `null` löscht), Generation, Konflikt und Abbildung der Feldfehler auf Knoten, Port und Feld. Test: Patch je Änderungsart, Konflikt, Fehlerabbildung.
- [x] 2.3 Client-Prüfung: Typgleichheit, belegter Eingang, Schleife ohne Zustandsknoten (aus der Katalog-Kategorie). Test je Fall mit Meldungstext.
- [x] 2.4 Rückgängig/Wiederholen, Kopieren/Einfügen mit neuen IDs und internen Leitungen, Löschen. Test: Löschen und Rückgängig, Kopie mit Leitung, Verlauf verfällt beim Speichern.

## 3. Oberfläche

- [x] 3.1 Tab „Verdrahtung“ mit Graphliste (anlegen, benennen, duplizieren, löschen mit Bestätigung, ein-/ausschalten, `fault` sichtbar) und URL `#/wiring/<id>`. Test: Liste, Löschbestätigung, Patch beim Abschalten, Störungsanzeige.
- [x] 3.2 Zeichenfläche mit Palette (Suche, Kategorien), Knoten mit Ports nach Signaltyp (Farbe und Form), Positionen speichern, Zoom, Verschieben, Suche. Test: neuer Typ im Katalog-Fixture erscheint ohne Codeänderung.
- [x] 3.3 Leitungen ziehen mit Hervorhebung passender Ziele, Ablehnungsgrund, Ersetzen-Nachfrage und Schleifenmarkierung. Test je Fall.
- [x] 3.4 Inspektor: Parameter über die Feldkomponenten des Katalogs (Speichern gesperrt bei ungültigem Feld), Quellenliste je Eingang (typgefiltert, tastaturbedienbar), Learn für Eingangsknoten mit Abbruch. Test: gleiche Leitung wie beim Ziehen, gesperrtes Speichern, gemocktes Learn-Ergebnis und Abbruch.
- [x] 3.5 Live-Ansicht: State laden, Lease erneuern, `graph_signals` anwenden, Abmelden beim Tabwechsel, Veraltet-Kennzeichnung. Test: Meldung aktualisiert Leitung und Knoten, Tabwechsel beendet die Erneuerung, Verbindungsabbruch markiert veraltet.
- [x] 3.6 Standard-Szenarien schreibgeschützt anzeigen, „Zum Bearbeiten übernehmen“ mit Erklärung; Hinweis in den einfachen Abschnitten wird zum Verweis. Test: Übernahme-Patch, Verweis-Ziel, Parität der Tabs bleibt (`ParityMatrix`).
- [x] 3.7 Vorlagen „Zweitbelegung per Ebenen-Taste“, „Modus mit LED“, „Halten für Modus“, „Executor-Rückmeldung auf LED“, „Bank per Modifier + Taste“ (Knoten `bank.select` aus Change `software-device-banks`). Test: Einfügen erzeugt gewöhnliche Knoten mit neuen IDs; jede Vorlage ist gegen das Backend-Validierungs-Fixture gültig. (Stand: „Bank per Modifier + Taste“ ist umgesetzt, aber gesperrt, bis `bank.select` im Katalog steht; Zoom per Tasten/Schaltflächen, Pinch-Zoom folgt nicht.)
- [x] 3.8 Listenansicht bei schmalem Fenster, Rollen und Namen für Hilfstechnik an Knoten, Ports und Leitungen; Tastaturbedienung durchgehend. Test: Liste mit denselben Bearbeitungsmöglichkeiten, zugängliche Namen.

## 4. Integration und Abnahme

- [x] 4.1 Vollständige Suite: `pytest -q`, in `web/` `npm run check`, `npm run test`, `npm run check:offline`, `npm run build`; `openspec validate wiring-graph-editor --strict` fehlerfrei.
- [x] 4.2 README: Abschnitt „Verdrahtung im Editor“ mit dem Beispiel aus den Vorlagen; verifizieren, dass die Schritte der Oberfläche entsprechen.
- [ ] 4.3 Deploy und Abnahme auf dem Pi im Browser (Desktop und Tablet): Graph mit Vorlage bauen, Live-Werte beim Drücken sehen, Standard-Szenarien übernehmen, Speichern ohne Dienstneustart, Offline-Betrieb. Ergebnis dokumentieren.

## Workflow follow-up

- Erst nach Archivierung von `signal-graph-runtime` umsetzen.
- Nach bestandener Abnahme archivieren.
