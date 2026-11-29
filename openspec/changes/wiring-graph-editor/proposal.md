# Proposal

## Why

`signal-graph-runtime` (Teil A) liefert Verdrahtungsgraphen als Laufzeit,
Knotenkatalog und API. Gebaut werden sie dort per TOML oder
`PUT /api/config` – das reicht für die Abnahme, aber nicht für das Ziel: Der
Benutzer soll Funktionen wie Zweitbelegungen, Ebenen, Moduswechsel und
Rückmeldungen der MA **in der Oberfläche** zusammenziehen und verdrahten, so wie
in n8n oder ShowCockpit, und im Betrieb sehen, was durch die Leitungen fließt.

Dieser Change ist **Teil B**: der Editor.

## What Changes

- **Neue Capability `graph-editor`:** neuer Tab „Verdrahtung“ mit
  - Graphliste (anlegen, benennen, duplizieren, löschen, ein-/ausschalten,
    Störungen sichtbar),
  - Zeichenfläche mit Palette aus `GET /api/graph/nodes`, Leitungen ziehen mit
    Typprüfung und Schleifenerkennung,
  - Inspektor mit Parametern aus den Feldkomponenten des Konfigurationskatalogs
    und Verdrahtung ohne Ziehen (typgefilterte Quellenliste je Eingang),
  - Control per Learn,
  - Live-Ansicht (Watch-Lease aus Teil A),
  - Entwurf, Rückgängig/Wiederholen, Kopieren/Einfügen, Suche, Zoom,
  - Ansicht und Übernahme der Standard-Szenarien mit Verweis aus den einfachen
    Abschnitten,
  - Vorlagen als Einfügehilfe,
  - Listenansicht für schmale Fenster und Hilfstechnik.
- Kein neuer Knotentyp und keine Laufzeitänderung: Der Editor kennt
  Knotentypen ausschließlich aus dem Katalog.
- **BREAKING:** keine.
- **Nicht enthalten:** Simulation oder Einspeisen künstlicher Eingaben,
  gemeinsames Bearbeiten durch mehrere Clients gleichzeitig (Konflikte laufen
  über die Generation).

## Capabilities

### New Capabilities

- `graph-editor`: Oberfläche zum Bauen, Prüfen und Beobachten von
  Verdrahtungsgraphen.

### Modified Capabilities

Keine. Die einfachen Abschnitte und der Live-Status sind in Teil A
spezifiziert; der Verweis aus den einfachen Abschnitten in den Editor ist Teil
von `graph-editor`.

## Impact

- **Frontend:** `web/src/lib/graph/` (Fläche, Palette, Knoten, Inspektor,
  Live-Anzeige, Listenansicht, Vorlagen), neuer Tab in `App.svelte`,
  `web/src/lib/api.ts`, Wiederverwendung von `web/src/lib/settings/` und
  `ConfigStore`.
- **Neue Abhängigkeit:** eine Bibliothek für Knoten-Editoren nach Spike
  (`design.md`); `svelte` muss dafür voraussichtlich von `^5.19` auf `^5.25`.
  Der Offline-Check (`npm run check:offline`) bleibt bindend.
- **Backend:** keine Änderung erwartet; fehlende Katalogangaben, die der
  Editor braucht, werden in Teil A nachgezogen statt im Editor hart codiert.
- **Abhängigkeit:** setzt die Archivierung von `signal-graph-runtime` voraus.
- **Tests:** Vitest für Editor-Logik (Patches, Typprüfung, Undo, Vorlagen
  gegen Backend-Validierung als Fixture), Komponententests, Abnahme auf dem Pi.
