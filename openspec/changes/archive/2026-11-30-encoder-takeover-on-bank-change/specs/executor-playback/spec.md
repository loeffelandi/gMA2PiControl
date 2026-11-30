# Spec Delta

## MODIFIED Requirements

### Requirement: Beschleunigte Werte auf Executor-Fadern

Der Playback-Router SHALL bei einem Fader-Ziel mit `accelerated = true` den
virtuellen Wert nach der Wert-Beschleunigung vor Klemmung und Deduplizierung
senden. Ein Control mit `kind = "fader"` oder `kind = "poti"` MUST den
Rohwert senden, auch beim Bankwechsel. Ein absoluter Encoder ohne
`accelerated` MUST den Rohwert senden, solange diese Bank keinen
übernommenen Wert hat. Button-Ziele MUST unberührt bleiben. Der
Zustand MUST je Gerät, Bank und Control getrennt geführt werden.

#### Scenario: Zwei Encoder mit unterschiedlicher Geschwindigkeit

- **WHEN** zwei beschleunigte Encoder gleichzeitig bewegt werden, einer langsam
  und einer schnell
- **THEN** wird nur der schnell bewegte Encoder verstärkt und beide behalten
  ihren eigenen virtuellen Wert

#### Scenario: Beschleunigter Wert wird geklemmt

- **WHEN** die verstärkte Änderung den Wert 1.0 überschreitet
- **THEN** enthält der gesendete Frame `faderValue = 1.0`

#### Scenario: Kein doppelter Frame

- **WHEN** die Beschleunigung denselben Wert ergibt, der zuletzt für dieses Ziel
  gesendet wurde
- **THEN** sendet `ma2pi` keinen weiteren Frame

#### Scenario: Fader ohne Opt-in

- **WHEN** ein Fader oder ein Potentiometer auf einer anderen Bank einen
  Rohwert sendet, oder ein absoluter Encoder ohne `accelerated` in derselben
  Bank von 0 auf 2/127 gedreht wird
- **THEN** entspricht der gesendete Wert dem normalisierten Rohwert

#### Scenario: Button-Ziel

- **WHEN** ein Control ein Button-Ziel hat
- **THEN** wird die Wert-Beschleunigung nicht angewendet und die bestehende
  Press-/Release-Logik bleibt unverändert

#### Scenario: Bankwechsel verursacht keinen Fader-Sprung

- **WHEN** `mc_encoder_1` auf Bank 1 bei Rohwert `1.0` steht, die Bank auf 2
  wechselt, die Web-Remote für das Ziel der Bank 2 `0.35` meldet und der
  Encoder mit Rohwert `0.2` ankommt
- **THEN** wird `0.2` nicht gesendet und der Wert der Bank 2 ist `0.35`

## ADDED Requirements

### Requirement: Übernahme absoluter Encoder beim Bankwechsel

Ein absoluter Encoder (`kind = "encoder"`) mit Fader-Ziel SHALL beim Wechsel
der aktiven Bank den Faderwert der Web-Remote für dieses Executor-Ziel
übernehmen und keinen Frame senden. Die Rohposition MUST der Nullpunkt werden.
Die nächste Änderung MUST nur die Differenz seit dem Nullpunkt auf diesen Wert
addieren, mit dem bestehenden Multiplikator oder 1:1.

#### Scenario: Bankwechsel sendet nichts

- **WHEN** die aktive Bank wechselt und kein neuer Rohwert eintrifft
- **THEN** sendet `ma2pi` keinen Fader-Frame für den Encoder

#### Scenario: Rückkehr läuft vom übernommenen Wert weiter

- **WHEN** die Web-Remote für Bank 1 den Wert 0.4 meldet, der Encoder auf
  Bank 2 bis Rohwert 0.9 gedreht wurde und auf Bank 1 der Rohwert um 1/127 steigt
- **THEN** liegt der gesendete Wert bei 0.4 plus dieser einen Schritt und nicht
  bei 0.9

#### Scenario: Encoder ohne Beschleunigung übernimmt ebenfalls

- **WHEN** ein absoluter Encoder ohne `accelerated` auf Bank 1 den Wert 0.4
  gespeichert hat und nach einem Bankwechsel der Rohwert um 1/127 steigt
- **THEN** ist der gesendete Wert 0.4 plus 1/127

#### Scenario: Nachricht des Bankwechsels setzt den Fader nicht

- **WHEN** die Nachricht, die den Wechsel auf eine Bank mit gespeichertem Wert
  0.4 auslöst, selbst den Rohwert 0.9 trägt
- **THEN** wird 0.9 nicht gesendet und 0.9 ist der neue Nullpunkt

#### Scenario: Wert noch nicht gemeldet

- **WHEN** die Bank wechselt und die Web-Remote für das Executor-Ziel noch
  keinen Faderwert geliefert hat
- **THEN** sendet der Encoder keine Knopfposition

#### Scenario: Fader und Poti behalten die Position

- **WHEN** ein Fader oder ein Potentiometer nach einem Bankwechsel den Rohwert
  0.8 sendet und die vorige Bank einen anderen Wert hatte
- **THEN** ist der gesendete Wert 0.8
