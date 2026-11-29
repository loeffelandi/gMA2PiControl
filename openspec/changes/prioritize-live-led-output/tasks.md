# Tasks

## 1. Vorrang echter LED-Änderungen (executor-feedback)

- [x] 1.1 In `ma2pi/feedback/service.py` eine eigene Auffrisch-Warteschlange `_refresh_out` je Gerät einführen; `_queue_refresh` füllt nur sie und reiht eine neue Runde ein, sobald sie leer und das Intervall fällig ist; `_reset_device` und `_clear_output` leeren beide Warteschlangen. Prüfen: bestehende Auffrisch-Tests in `tests/test_feedback.py` laufen nach Anpassung grün.
- [x] 1.2 `pump()` sendet pro Gerät zuerst aus `_outbox`, nur wenn diese leer ist aus `_refresh_out`; Abstand, Stau-Erkennung, Präambel und `_last` gelten für beide. Prüfen: neuer Test „Änderung während einer Auffrischrunde“ – bei 15 wartenden Auffrisch-Frames geht eine neue Änderung als nächster Frame hinaus.
- [x] 1.3 `_apply` und `_queue_dark` entfernen beim Einreihen einer echten Änderung den Auffrisch-Eintrag derselben LED; das Verwerfen veralteter Frames bei unveränderter Antwort wirkt nur auf `_outbox`. Prüfen: Tests „Änderung einer LED aus der laufenden Runde“ (kein Frame mit altem Zustand) und „Unveränderte Poll-Antwort“ (Auffrisch-Frame bleibt eingereiht).
- [x] 1.4 Test „Dauerlast an echten Änderungen“: Auffrisch-Frames warten, keine echte Änderung geht verloren. Prüfen: `.venv/bin/python -m pytest -q` grün.
- [x] 1.5 README-Abschnitte zu `refresh_interval_ms` (Profiltabelle und ENC-Hinweis) um den Vorrang echter Änderungen ergänzen. Prüfen: Text nennt, dass Auffrischen echte Änderungen nicht verzögert.

## 2. Filter im Terminal-Log (config-ui)

- [x] 2.1 Svelte-Skills (`svelte-code-writer`, `svelte-core-bestpractices`) lesen und in `web/src/lib/StatusPage.svelte` Geräte- und Richtungsfilter als lokalen Zustand mit `$derived`-Liste umsetzen (Gerätefilter `<select>` mit „Alle“ + Kennungen aus Log und Geräteliste, gewähltes Gerät bleibt in der Auswahl; Richtungsfilter Alle/RX/TX); Auto-Scroll an die letzte angezeigte Sequenznummer koppeln. Prüfen: `svelte-autofixer` ohne Befunde.
- [x] 2.2 Hinweis „Keine Einträge für diesen Filter.“ bei leerem Ergebnis; „Noch keine Aktivität.“ bleibt für ein leeres Log. Prüfen: Test in `web/src/lib/StatusPage.test.ts`.
- [x] 2.3 Tests in `web/src/lib/StatusPage.test.ts` für „Nach Gerät filtern“, „Nach Richtung filtern“, „Filter kombinieren“, „Auswahl im Gerätefilter“, „Gewähltes Gerät fällt aus dem Ring“ und „Filter ändert den Ring nicht“. Prüfen: Web-Testsuite und Typprüfung grün (Befehle aus `web/package.json`).

## 3. Integration und Live-Test

- [x] 3.1 Web-Build erzeugen und auf den Pi deployen, Auffrischen in der Pi-Konfiguration mit `refresh_interval_ms = 1500` einschalten. Prüfen: Dienst startet ohne Fehler, keine Stau-Warnung im Log.
- [ ] 3.2 Live-Test am ENC: Executor-Wechsel folgen ohne spürbaren Verzug (auch mit laufendem Chaser), Bankwechsel am Gerät zeigt nach spätestens rund 1,5 s die richtigen Farben, Terminal-Log filtert nach Gerät und Richtung. Prüfen: Betreiber bestätigt, Ergebnis im Design unter „Live-Test“ notiert.
- [x] 3.3 `refresh_interval_ms = 1500` in `config.toml` (Kommentar anpassen) und `tests/golden/config_redacted.json` übernehmen. Prüfen: `.venv/bin/python -m pytest tests/test_config_golden.py` grün.

## Workflow follow-up

- Change nach bestätigtem Live-Test archivieren und die Haupt-Specs `executor-feedback` und `config-ui` prüfen.
