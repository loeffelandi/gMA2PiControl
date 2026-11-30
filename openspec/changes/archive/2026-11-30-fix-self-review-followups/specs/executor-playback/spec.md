# Spec Delta

## ADDED Requirements

### Requirement: Abgelaufener Fader-Wait sendet nichts

Läuft die Warte auf einen noch nicht gemeldeten Executor-Fader ab, MUST der
Router diese Bewegung verwerfen. Weitere Bewegungen desselben Ziels MUST NOT
einen Fader-Frame aus der Knopfposition senden und MUST NOT eine neue
Anfrage-Schleife starten, bis ein Faderwert eintrifft oder das Ziel neu
übernommen wird.

#### Scenario: Weiterdrehen nach Ablauf

- **WHEN** ein absoluter Encoder auf einen Executor wartet, die Konsole keinen
  Faderwert liefert, die Warte abläuft und der Encoder auf derselben Bank
  weiterbewegt wird
- **THEN** sendet `ma2pi` keinen Fader-Frame und startet keine neue Folge von
  Fader-Anfragen

#### Scenario: Später Wert wird zur Basis

- **WHEN** der Faderwert erst nach Ablauf der Warte eintrifft und der Encoder
  danach um einen Schritt steigt
- **THEN** geht der gesendete Wert vom gemeldeten Konsolenwert aus und nicht
  von der Knopfposition der abgelaufenen Warte

#### Scenario: Wert kommt vor Ablauf

- **WHEN** die Konsole den Faderwert liefert, bevor die Warte abläuft
- **THEN** übernimmt der Router den gemeldeten Wert und die noch behaltenen
  Bewegungen, und die abgelaufene Warte wird nicht nachträglich gesendet
