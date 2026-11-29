# Tasks

## 1. Filter im Terminal-Log (config-ui)

- [x] 1.1 Svelte-Skills (`svelte-code-writer`, `svelte-core-bestpractices`) lesen und in `web/src/lib/StatusPage.svelte` Geräte- und Richtungsfilter als lokalen Zustand mit `$derived`-Liste umsetzen (Gerätefilter `<select>` mit „Alle“ + Kennungen aus Log und Geräteliste, gewähltes Gerät bleibt in der Auswahl; Richtungsfilter Alle/RX/TX); Auto-Scroll an die letzte angezeigte Sequenznummer koppeln. Prüfen: `svelte-autofixer` ohne Befunde.
- [x] 1.2 Hinweis „Keine Einträge für diesen Filter.“ bei leerem Ergebnis; „Noch keine Aktivität.“ bleibt für ein leeres Log. Prüfen: Test in `web/src/lib/StatusPage.test.ts`.
- [x] 1.3 Tests in `web/src/lib/StatusPage.test.ts` für „Nach Gerät filtern“, „Nach Richtung filtern“, „Filter kombinieren“, „Auswahl im Gerätefilter“, „Gewähltes Gerät fällt aus dem Ring“ und „Filter ändert den Ring nicht“. Prüfen: Web-Testsuite und Typprüfung grün (Befehle aus `web/package.json`).

## 2. Integration und Live-Test

- [x] 2.1 Web-Build erzeugen und auf den Pi deployen. Prüfen: Dienst startet ohne Fehler.
- [x] 2.2 Live-Test: Terminal-Log filtert nach Gerät und Richtung. Prüfen: Betreiber bestätigt, Ergebnis im Design unter „Live-Test“ notiert.
  - **Ergebnis (2026-11-29):** Live-Test durch Betreiber bestätigt; Change zum Archivieren freigegeben.

## Workflow follow-up

- Change nach bestätigtem Live-Test archivieren und die Haupt-Spec `config-ui` prüfen.
- Auffrischen und LED-Vorrang gehören zu `software-device-banks`, nicht mehr zu diesem Change.
