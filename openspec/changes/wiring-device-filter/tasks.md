# Tasks

## 1. Funktionsmodell

- [x] 1.1 `web/src/lib/graph/functions.ts`: `functionsOf` (Zusammenhang ohne Verteiler ≥ 8 Nachbarn, Verteiler in jeder angrenzenden Funktion, Sammelfunktion „Nicht verdrahtet“) mit Fixture nach dem Standard-Graphen (19 Bankketten am Modifier, Screen-Modus 8, Nipple 4, Fine 2). Prüfen: Vitest ergibt 22 Funktionen plus erwartete Mitglieder.
- [x] 1.2 Namen und Gruppen: Detailzeile aus `GraphCanvas.svelte` in eine gemeinsame Funktion ziehen (Canvas nutzt sie weiter), Funktionsnamen aus Endknoten, Gruppen nach Signatur. Prüfen: Vitest „Bank wählen (19)“ mit Bank im Namen; Canvas-Detailtest weiter grün.
- [x] 1.3 Sichtbarkeit: zugelassene Funktionen je Gerätewahl, Schnitt mit Funktionswahl, Abwahl nicht mehr zugelassener Funktionen. Prüfen: Vitest für Cherry-Auswahl, Funktion mit zwei Geräten, herausfallende Nipple-LED.

## 2. Editor-State und Layout

- [x] 2.1 `GraphEditor`: `deviceFilters`/`functionFilters` statt `deviceFilter`, Momentaufnahme der sichtbaren IDs mit angehefteten neuen Knoten, Auswahl beim Filterwechsel kürzen, Suche auf Sichtbares; bestehenden Einzelfilter-Test ersetzen. Prüfen: WiringEditor-Tests für neuen Knoten sichtbar, gelöste Leitung, Auswahl bereinigt, Suche.
- [x] 2.2 Layout-Overlay: Blöcke je Funktion mit `arrange()`, Verteilerspalte, `fit()`; Ziehen, Tastatur-Verschieben und „Anordnen“ unter Filter nur im Overlay; ohne Filter Entwurfspositionen. Prüfen: Tests „keine Überlappung zwischen Blöcken“, „Entwurf ungeändert, kein Rückgängig-Schritt“, „nach Leeren gespeicherte Positionen“.

## 3. Oberfläche

- [x] 3.1 `ViewFilter.svelte` (Gerätechips, Funktionsliste mit Gruppen-Checkbox, „Alle“, Filterhinweis) in `GraphWorkspace` und `StandardView` statt `<select>`; Svelte-Autofixer ohne Befunde. Prüfen: Interaktionstests Mehrfachauswahl Gerät und Funktion, Gruppe wählen, Hinweis sichtbar, kein Filter ohne Gerätebezug.
- [x] 3.2 Fläche, Liste und Aria-Label folgen der sichtbaren Menge und dem Overlay; neuer Graph startet ungefiltert. Prüfen: Tests „Liste folgt der Fläche“ und „anderer Graph ungefiltert“.

## 4. Integration

- [x] 4.1 In `web/`: `npm test`, `npm run check`, `npm run build`, `npm run check:offline` grün; `openspec validate wiring-device-filter --strict` fehlerfrei.
- [ ] 4.2 Web-Build auf den Pi deployen und am Standard-Graphen prüfen: nur „Screen-Modus“ gewählt zeigt 8 Knoten in einem Block; „Alle“ stellt die übliche Anordnung wieder her.

## Workflow follow-up

- Zuerst `wiring-graph-editor` archivieren, danach diesen Change, damit die Haupt-Spec `graph-editor` ihren Purpose aus jenem Change erhält.
