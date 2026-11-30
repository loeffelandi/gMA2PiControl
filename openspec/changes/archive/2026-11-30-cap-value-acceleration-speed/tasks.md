# Tasks

## 1. Geschwindigkeitsbudget

- [x] 1.1 `ValueAccelerator.apply` begrenzt den Schritt nach Multiplikator und Einholen auf ein Budget je Schlüssel. Das Budget füllt sich mit `max_speed` pro Sekunde und ist auf `max_speed * window` gedeckelt. Der Schritt ist mindestens die Rohdifferenz und höchstens dieses Maximum; Überschuss verfällt. `accelerate=False` bleibt die reine Rohdifferenz. Prüfung: `tests/test_acceleration.py` — eine schnelle Folge, deren unverstärkter Faktor über 1.0 hinausliefe, bleibt unter 1.0 und der Zuwachs ist höchstens `max_speed` mal die Dauer; der nächste Schritt in derselben Richtung hebt den Wert weiter; ein Rohsprung größer als das Budget wird voll übernommen; nach dem letzten Ereignis bleibt der Wert stehen; ein Schritt nach einer Pause länger als `window` wächst höchstens um `max(Rohdifferenz, max_speed * window)`; langsame Schritte im Abstand über `window` bleiben 1:1; bei Rohgeschwindigkeit unter `max_speed` ist der Schritt größer als die Rohdifferenz.

## 2. Konfiguration und Katalog

- [x] 2.1 `ValueAccelerationSettings.max_speed` hat die Vorgabe 2.0. `parse_value_acceleration` liest das Feld, lehnt `<= 0` mit Nennung von `max_speed` ab und lässt einen Abschnitt ohne dieses Feld auf 2.0. Der Katalogeintrag `mapping.value_acceleration.max_speed` steht in der Gruppe der Wert-Beschleunigung, `serialize` gibt das Feld aus, `i18n_en.py` übersetzt Label und Hilfe. `config.toml` und die Tabelle in `docs/configuration.md` nennen die Vorgabe. Prüfung: `tests/test_config.py` — fehlender Abschnitt und ein Abschnitt nur mit `max_multiplier` lassen `max_speed` bei 2.0, ein eigener Wert wird übernommen, `0` wird abgelehnt; `tests/test_i18n.py` findet die neuen Texte; `UPDATE_GOLDEN=1 python -m pytest tests/test_config_schema_api.py::test_frontend_schema_fixture_is_the_real_catalog` und danach der Test ohne die Variable ist grün.

## 3. Gesamtprüfung

- [x] 3.1 `python -m pytest tests/test_acceleration.py tests/test_playback.py tests/test_config.py tests/test_config_catalog_limits.py tests/test_i18n.py tests/test_config_schema_api.py` ist grün. Fälle in `tests/test_acceleration.py`, die heute in wenigen Millisekunden bei 1.0 ankommen, sind auf die Grenze angepasst; `test_router_accelerated_encoder_reaches_both_ends` erreicht 0 und 1 weiter.
