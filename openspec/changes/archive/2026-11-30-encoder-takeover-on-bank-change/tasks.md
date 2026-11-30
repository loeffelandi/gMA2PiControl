# Tasks

## 1. Wertzustand

- [x] 1.1 `ValueAccelerator.reanchor` setzt nur `last_raw`, und nur wenn das Tripel schon einen Wert hat. `apply` nimmt `accelerate`: ohne Flag Multiplikator 1 und keine Einhol-Rechnung, der Wert bleibt in 0..1. Prüfung: `tests/test_acceleration.py` — Verankern lässt den Wert stehen und erzeugt keine Änderung; die nächste Differenz rechnet vom neuen Rohwert; ohne Beschleunigung ist ein Schritt 1:1, und Rohwert 0 setzt den gespeicherten Wert nicht allein deshalb auf 0.

## 2. Router und Eingabedurchlauf

- [x] 2.1 `parse_playbacks` behält `executorBlocks[].fader.v` je Executor. `PlaybackRouter` setzt beim Bankwechsel den Wert jedes absoluten Encoders (`kind = "encoder"`) darauf, verankert die Rohposition und sendet nichts. Fehlt der Wert, wird der Block angefragt; bis dahin geht keine Knopfposition hinaus. Drehungen danach nutzen die bestehende Beschleunigung. Fader und Potis senden weiter den Rohwert. `process_input` markiert den Durchlauf von `retag` bis `handle`; nur darin schluckt `handle` das auslösende Wertereignis. Prüfung: `tests/test_playback.py` und `tests/test_feedback.py` — Bankwechsel auf ein Ziel mit `fader.v` 0.35 sendet 0.2 nicht und der nächste langsame Schritt ist 0.35 + 1/127, ein schneller Schritt innerhalb von `window` wird größer; ein Fader und ein Potentiometer senden auf der neuen Bank den Rohwert; die bestehenden Beschleunigungs-Tests in derselben Bank bleiben grün.
- [x] 2.2 Den Satz zur Wert-Beschleunigung in `docs/configuration.md` anpassen: ein Bankwechsel übernimmt `fader.v` der Web-Remote, das Drehverhalten bleibt. Prüfung: der Absatz nennt die Übernahme und die unveränderte Beschleunigung.

## 3. Gesamtprüfung

- [x] 3.1 `python -m pytest tests/test_playback.py tests/test_acceleration.py` ist grün.
