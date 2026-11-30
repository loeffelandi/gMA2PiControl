# Tasks

## 1. Konfiguration

- [x] 1.1 `[osc.out]` in `ma2pi/config/osc.py` parsen: `enabled`, `port` 6000–6100 Default 6005, `mode`, `protocols`, `targets` (Broadcast-Host erlaubt, Port 1–65535), `messages` (`executor` als Seite.Executor, Adresse beginnt mit `/`, Executor eindeutig). Unbekannte Schlüssel ablehnen. Test: `tests/test_osc_config.py` deckt Defaults, Port 53000, Broadcast-Ziel, doppelten Executor und unbekannten Schlüssel ab.
- [x] 1.2 Abschnitt in `docs/configuration.md` schreiben: Lauschport getrennt vom MSC-Ziel der Konsole, Zielliste, freie Seite und das Goto-Makro. Test: die beschriebenen Schlüssel stimmen mit dem Parser überein.

## 2. MSC lesen und OSC bauen

- [x] 2.1 In `ma2pi/osc/msc.py` die Umkehrung von `packet_for` lesen (Header, Länge, SysEx). Übersteigt die Datei 600 Zeilen, liegt der Leser in einem eigenen Modul darunter. Test: `tests/test_osc_msc.py` liest die bestehenden Go- und Off-Goldbytes zurück, Cue und Executor.Seite stimmen, Set liefert kein OSC-Ereignis.
- [x] 2.2 Rückübersetzung QLab und Cue-Nummer, mit und ohne `/exec/<executor>.<seite>`, Resume nur für QLab, Off nur für Cue-Nummer. Go auf einem gemappten Executor schickt nur die gespeicherte Adresse. Test: eine Tabelle aus MSC-Befehl zu OSC-Adresse, inklusive Go auf Executor 11.2, Stop auf demselben Executor und einem anderen Executor.

## 3. Versand

- [x] 3.1 UDP-Lauscher und Versand an jedes Ziel. Broadcast nur für den OSC-Ausgang, `SO_BROADCAST` nur dort. Ein totes Ziel bricht die anderen nicht ab. Leere Zielliste sendet nicht. Dry-Run schreibt ins Log und sendet kein UDP. Test: `tests/test_osc_receiver.py` oder `tests/test_osc_output.py` mit eingesetztem `sendto`.
- [x] 3.2 Daemon hängt den Lauscher an Apply: an, aus und Portwechsel ohne Neustart. `osc.enabled` und der Unicast-MSC-Versand zur Konsole bleiben unverändert. Aktivitätslog Quelle `osc` nennt Adresse und Ziel. Test: Einschalten im laufenden Test-Daemon, ein Go erscheint im Log, der Empfänger auf 8000 bleibt aus.

## 4. Oberfläche

- [x] 4.1 `web/src/lib/OscPage.svelte` trennt Eingang und Ausgang, jeder mit An-Schalter. Ausgang: Lauschport, Dialekt, Art, Ziele, Sonderzeilen aus Executor und Adresse, Hinweis auf die Dialekt-Übersetzung und MSC Out Exec.Page. Gleicher Port wie das MSC-Ziel warnt und bleibt speicherbar. Test: `web/src/lib/OscPage.test.ts` speichert ein Ziel und Executor 11.2 und erwartet den Hinweis.
- [x] 4.2 Neue Texte in `web/src/lib/messages.ts` auf Deutsch mit englischer Übersetzung. Test: der OSC-Seiten-Test läuft in der deutschen Locale und die neuen Schlüssel haben einen englischen Eintrag.
