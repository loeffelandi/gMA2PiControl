# Proposal

## Why

Die fünf Encoder des MIDICRAFT ENC senden absolute Positionen. Beim Wechsel der
aktiven Bank wird diese Position zum Faderwert des neuen Ziels, der Executor
springt. Die Encoder sollen auf absolut bleiben: langsam fein, schnell über die
bestehende Beschleunigung. Nur der Bankwechsel darf den Fader nicht mehr auf
die Knopfposition setzen.

Relativ am Gerät fällt aus. Eine Raste kommt dort als Velocity 127 oder 1 an.
Der jetzige Faderweg liest das als 100 % oder 0 %, und die Beschleunigung gilt
nur für absolute Encoder.

## What Changes

- Beim Wechsel der aktiven Bank übernimmt ein absoluter Encoder den Faderwert,
  den die Web-Remote für sein Executor-Ziel meldet (`executorBlocks[].fader.v`,
  0..1). Es wird nichts gesendet. Die Knopfposition wird nur der Nullpunkt.
- Die nächste Drehung läuft von diesem Wert weiter. Kurve, Fenster und
  Multiplikator der Wert-Beschleunigung bleiben. Ohne `accelerated` ist der
  Schritt 1:1.
- Nur Controls mit `kind = "encoder"`. Fader (`kind = "fader"`) und
  Potentiometer (`kind = "poti"`) senden weiter die Rohposition, auch beim
  Bankwechsel. Sie haben Anschläge, die Position ist der Wert. Encoder drehen
  endlos ohne Anschlag, deshalb gilt die Übernahme nur dort. Tasten und
  relative Encoder bleiben unverändert. Am Gerät bleibt der Absolutmodus.

## Capabilities

### New Capabilities

_Keine._

### Modified Capabilities

- `executor-playback`: absolute Encoder mit Fader-Ziel übernehmen beim
  Bankwechsel den gespeicherten Wert statt der Rohposition.
- `value-acceleration`: der virtuelle Wert einer Bank bleibt beim Wechsel
  stehen; nur der Roh-Nullpunkt wird neu gesetzt.

## Impact

- `ma2pi/playback.py` und `ma2pi/acceleration.py`: Nullpunkt je Encoder,
  gespeicherter Wert je Gerät, Bank und Control.
- Tests in `tests/test_playback.py` und `tests/test_acceleration.py`.
- Keine Konfigurations-, Profil- oder UI-Änderung. Der ENC bleibt
  `kind = "encoder"`.
