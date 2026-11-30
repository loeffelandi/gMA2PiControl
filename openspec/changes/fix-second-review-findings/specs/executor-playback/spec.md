# Spec Delta

## ADDED Requirements

### Requirement: Begrenzter Fader-Warte-Puffer

Der Playback-Router MUST wartende Encoder-Bewegungen je Ziel begrenzen (Deckel
oder Timeout) und bei Verbindungsverlust verwerfen. Meldet die Konsole einen
Executor nie, MUST NOT eine unbegrenzte Warteliste wachsen oder eine
Endlosschleife aus Anfragen entstehen.

#### Scenario: Verbindungsverlust leert Wartende

- **WHEN** die MA2-Session abbricht, während Encoder-Bewegungen auf einen
  unbekannten Fader warten
- **THEN** verwirft der Router die wartenden Bewegungen und fordert nach dem
  Reconnect frisch an

#### Scenario: Nie gemeldeter Executor

- **WHEN** die Konsole einen Executor dauerhaft nicht meldet und der Bediener
  weiter dreht
- **THEN** bleibt die Warteliste begrenzt (älteste Bewegungen fallen heraus oder
  veralten), und es entsteht keine unbegrenzte Anfrage-Schleife

#### Scenario: Begrenztes Replay

- **WHEN** der Fader-Wert nach begrenztem Warten eintrifft
- **THEN** replayt der Router höchstens die behaltenen Bewegungen und emittiert
  den Endwert