# Proposal

## Why

Ein schneller Dreh an einem beschleunigten MIDICRAFT-Encoder treibt den virtuellen Fader in den Anschlag, während der Knopf noch in der Mitte steht. Weitere Drehung in dieselbe Richtung sendet nichts mehr, und der Fader auf der MA bleibt stehen. `max_multiplier` begrenzt nur den Faktor je Rastung, nicht den Weg pro Zeit: in einer aufgenommenen Sekunde liefen etwa sechs volle Faderwege durch, der Knopf selbst nur einen Bruchteil.

## What Changes

- Beschleunigte Wert-Encoder bekommen eine Höchstgeschwindigkeit in Faderanteilen pro Sekunde. Darüber hinaus verworfene Verstärkung wird nicht nachgeholt.
- Der Fader bewegt sich nie langsamer als der Knopf selbst. Eine Drehung über den vollen Rohbereich `0..127` erreicht deshalb weiterhin spätestens am Anschlag `0.0` bzw. `1.0`.
- Langsame Drehung bleibt 1:1. Relative Attribut-Encoder, physische Fader und unbeschleunigte Ziele bleiben unverändert.
- Neue Vorgabe `max_speed = 2.0` in `[mapping.value_acceleration]`. Fehlt der Schlüssel, gilt sie. Ein vorhandener Config-Stand auf dem Pi bleibt gültig und bekommt die Grenze beim nächsten Start, ohne die Datei anzufassen.
- Das Feld erscheint im Block „Wert-Beschleunigung“ und in der Konfigurationsdoku.

## Capabilities

### New Capabilities

- (keine)

### Modified Capabilities

- `value-acceleration`: Der virtuelle Wert darf pro Sekunde höchstens `max_speed` zurücklegen, außer der Knopf selbst ist schneller. `max_speed` wird Teil von `[mapping.value_acceleration]`, mit Validierung und Vorgabe `2.0`. Die Anforderungen „Virtueller Wert aus Rohwertänderungen“, „Validierung der Beschleunigung“ und „Standardwerte“ ändern sich. „Vollständiger Weg“ bleibt, weil der Fader nie langsamer als der Knopf wird.

Geprüft und unverändert, weil der Wortlaut weiter gilt:

- `executor-playback`: der Router sendet weiter den virtuellen Wert. Eine schnelle und eine langsame Drehung im bestehenden Abstand bleiben unterscheidbar, weil die Rohgeschwindigkeit dabei unter `max_speed` liegt.
- `encoder-control`, `signal-graph`, `graph-nodes`: das ist die Beschleunigung relativer Attribut-Schritte, nicht der absolute Faderwert.
- `config-ui`, `config-catalog`: der Block „Wert-Beschleunigung“ zeigt Gruppeneinstellungen schon heute; ein neues editierbares Feld erscheint über die bestehende Katalogregel, ohne dass eine Anforderung umgeschrieben wird.

## Impact

- `ma2pi/acceleration.py`: Budget je Control, nach Multiplikator und Einholen angewendet.
- `ma2pi/config/mapping/model.py`, `ma2pi/config/mapping/acceleration.py`: Feld und Parser.
- `ma2pi/config/catalog/mapping.py`, `ma2pi/web/serialize.py`, `ma2pi/i18n_en.py`: Katalog, API und englische Beschriftung.
- `config.toml`, `docs/configuration.md`: Vorgabe und Tabelle.
- `tests/test_acceleration.py` und die Config-Tests: bestehende Schnelldreh-Fälle rechnen heute ohne Zeitgrenze und müssen die neue Obergrenze abbilden. Der Playback-Router ändert seine Schnittstelle nicht.
