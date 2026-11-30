# Tasks

## 1. Konfiguration

- [x] 1.1 `osc.msc.send` (`all`, `device`, `group`, Default `all`), `device` (0–111, Default 0) und `group` (1–15, Default 1) in `ma2pi/config/osc.py` parsen. Dieselben `device`- und `group`-Grenzen unter `osc.out`. Fehlende Schlüssel gelten als die Defaults, unbekannte Schlüssel und Werte außerhalb lehnen mit Feldpfad ab. Test: `tests/test_osc_config.py` deckt fehlende Schlüssel, Device 112, Group 0 und `send = broadcast` ab.
- [x] 1.2 Die neuen Schlüssel in `docs/configuration.md` bei `[osc.msc]` und `[osc.out]` beschreiben, inklusive der Bytes `7F`, Device `00`–`6F` und Group `70`–`7E`. Test: `tests/test_osc_config.py` findet die Schlüssel im jeweiligen Abschnitt.

## 2. Paket und Filter

- [x] 2.1 `packet_for` schreibt die Device-ID aus `send`: `all` ist `7F`, Device `n` ist `n`, Group `n` ist `0x6F + n`. Command Format bleibt `7F`. Ohne Angabe bleibt das heutige Paket mit `7F`. Test: `tests/test_osc_msc.py` prüft die bestehenden Goldbytes, Device 5 als `05`, Group 1 als `70` und Group 15 als `7E`.
- [x] 2.2 `parse_ethernet` liefert die Device-ID am Ereignis. Der Ausgang nimmt All, das konfigurierte Device und die konfigurierte Group an und verwirft jede andere ID, bevor OSC entsteht. Test: `tests/test_osc_output.py` übersetzt `7F`, Device 5 und Group 2 (`71`) und lässt Device `05` bei Default 0/1 ohne OSC fallen.

## 3. Laufzeit

- [x] 3.1 Der Empfänger übergibt die MSC-Adresse an `packet_for`. Nach `set_config` trägt das nächste Paket die neue ID, ohne den Socket neu zu binden. Test: `tests/test_osc_receiver.py` schickt nach dem Wechsel auf Device 5 ein Paket mit Device-ID `05`.
- [x] 3.2 Der Ausgang liest Device und Group aus der aktiven Konfiguration. Nach `set_config` filtert das nächste Datagramm mit der neuen ID. Test: `tests/test_osc_output.py` lässt eine zuvor angenommene ID nach dem Wechsel fallen.
- [x] 3.3 `ma2pi/web/serialize.py` gibt `send`, `device` und `group` für `osc.msc` und `device` und `group` für `osc.out` aus. Test: `tests/test_config_golden.py` bleibt grün, `tests/golden/config_redacted.json` enthält die Defaults.

## 4. Oberfläche

- [x] 4.1 Im MSC-Bereich des Eingangs Auswahl Alle / Device / Group plus beide Zahlen, im MSC-Bereich des Ausgangs nur Device und Group. Speichern läuft über die bestehende Konfigurations-API. Test: `web/src/lib/OscPage.test.ts` speichert `send = device`, Device 5, Group 2 am Eingang und Device 2, Group 3 am Ausgang.
- [x] 4.2 Der Fragezeichen-Hinweis am Ausgang sagt, dass All angenommen und eine fremde Device-ID verworfen wird. Neue Texte in `web/src/lib/messages.ts` auf Deutsch mit englischer Übersetzung. Test: der OSC-Seiten-Test erwartet den Hinweis und jeder neue Schlüssel hat einen englischen Eintrag.
