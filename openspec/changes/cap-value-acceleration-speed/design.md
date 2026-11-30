# Design

## Context

`ValueAccelerator.apply` rechnet heute `delta * Multiplikator`, holt bei Bedarf Richtung Anschlag nach und klemmt auf 0..1. Es gibt kein Zeitbudget. Der Playback-Router sendet das Ergebnis unverändert weiter. Motivation und betroffene Specs stehen in `proposal.md`.

## Goals / Non-Goals

**Goals:**

- Die Verstärkung nach Multiplikator und Einholen auf `max_speed` Faderanteile pro Sekunde begrenzen.
- Überschuss verwerfen, nicht nachholen.
- Nie langsamer als die Rohdifferenz desselben Schritts werden.
- Das Budget je Gerät, Bank und Control führen, passend zum bestehenden Zustand.

**Non-Goals:**

- Relative Attribut-Encoder, physische Fader und Ziele ohne `accelerated`.
- Den Default von `max_multiplier` ändern.
- Die Senderate der Frames anfassen. Die bleibt beim bestehenden Token-Bucket.

## Decisions

### Budget statt festem Schritt

Jedes beschleunigte Control hält ein Weg-Budget. Es füllt sich mit `max_speed` pro verstrichener Sekunde und ist auf `max_speed * window` gedeckelt. Der gesendete Schritt ist das Minimum aus dem verstärkten Schritt und dem Maximum von Rohdifferenz und Budget. Verbraucht wird nur, was das Budget hergibt; die Rohdifferenz darf das Budget leeren, aber nicht negativ machen.

Eine Pause länger als `window` lässt damit höchstens ein Fenster an Geschwindigkeit zu. Ohne diese Decke würde der erste Schritt nach einer langen Pause das ganze angesparte Budget auf einmal ausgeben.

Betrachtet und verworfen: ein fester Höchstschritt je Ereignis. Der hängt von der Ereignisdichte ab und ist keine Geschwindigkeit. Verworfen auch: den Überschuss in eine Warteschlange legen. Der Fader liefe dann weiter, nachdem der Knopf schon steht.

### Nur der beschleunigte Pfad

Die Grenze sitzt in `apply`, nachdem Einholen den Schritt vergrößert hat und bevor auf 0..1 geklemmt wird. `accelerate=False` addiert die Rohdifferenz wie bisher. Damit bleiben Bank-Übernahme und unbeschleunigte Ziele außerhalb der Grenze.

### Vorgabe 2.0

`max_speed = 2.0` heißt: volle Skala in einer halben Sekunde, wenn der Knopf selbst langsamer ist. In der Aufnahme lagen etwa 94 Ereignisse pro Sekunde, das ist roh etwa 0,74 pro Sekunde und verstärkt etwa 6 pro Sekunde. Die Grenze lässt davon etwa 2,7-fach übrig statt 8-fach. Eine Vorgabe von 1.0 ließe bei derselben Drehung nur etwa 1,3-fach und nähme der Beschleunigung die Wirkung. Wer den alten Ruck will, setzt `max_speed` hoch; die Datei auf dem Pi muss dafür nicht angefasst werden, fehlender Schlüssel gilt als 2.0.

### Konfiguration

`max_speed` wird ein Feld von `ValueAccelerationSettings`, vom Parser verlangt als `> 0`, im Katalog der Gruppe `mapping.value_acceleration` mit demselben Minimum, in `serialize` mit ausgegeben und in `i18n_en.py` übersetzt. `docs/configuration.md` und der Kommentar in `config.toml` nennen die Vorgabe. Die Katalog-Fixture `web/src/lib/settings/schema.fixture.json` wird neu erzeugt, weil sie den ganzen Katalog spiegelt.

## Risks / Trade-offs

- [Tests, die in wenigen Millisekunden bei 1.0 ankommen] → Sie beschreiben die unbegrenzte Verstärkung. Anpassen auf die neue Grenze; der volle Rohweg 0..127 erreicht die Enden weiter, siehe `tests/test_playback.py`.
- [Einholen wird mitbegrenzt] → Eine langsame Rückdrehung füllt pro Schritt ein ganzes Fenster Budget. Die bestehenden Schritte unter 0,1 bleiben darunter. Eine schnelle Rückdrehung läuft höchstens mit `max_speed`.
- [Sehr hohe Ereignisrate] → Liegt die Rohgeschwindigkeit über `max_speed`, fällt die Extra-Verstärkung weg und der Fader folgt dem Knopf 1:1. Das ist die Untergrenze aus der Spec, kein Hängenbleiben.

## Migration Plan

Kein Schreibvorgang an `/var/lib/ma2pi`. Der nächste Prozessstart wendet 2.0 auf jede Config ohne den Schlüssel an. Zurücknehmen heißt den Commit zurücksetzen; die Config-Datei bleibt gültig, ein gesetztes `max_speed` wird dann als unbekanntes Feld abgelehnt und muss vorher aus der Datei.
