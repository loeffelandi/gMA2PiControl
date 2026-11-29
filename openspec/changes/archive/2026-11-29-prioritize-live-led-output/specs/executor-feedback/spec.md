# Spec Delta

## MODIFIED Requirements

### Requirement: Periodisches Auffrischen

Ein Profil SHALL mit `[profiles.<id>.led_feedback] refresh_interval_ms` (`0` =
aus, sonst 200–60000, Default `0`) festlegen, in welchem Takt `ma2pi` alle
bekannten LED-Zustände des Geräts erneut sendet. `ma2pi` MUST dabei kanalweise
reihum vorgehen und eine neue Auffrischrunde erst einreihen, wenn die
vorherige gesendet ist.

#### Scenario: Bankwechsel am Gerät

- **WHEN** der Bediener am ENC auf Bank 2 wechselt und `refresh_interval_ms`
  1500 ist
- **THEN** zeigt das ENC die Farben von Bank 2 spätestens nach rund
  einem Intervall, ohne dass sich ein Executor geändert hat

#### Scenario: Aus

- **WHEN** `refresh_interval_ms = 0` ist
- **THEN** sendet `ma2pi` keine Auffrisch-Frames

## ADDED Requirements

### Requirement: Vorrang echter LED-Änderungen vor der Auffrischung

Geänderte LED-Zustände und Aus-Zustände unbelegter LEDs SHALL vor jedem
wartenden Auffrisch-Frame desselben Geräts gesendet werden. Ein geänderter
Zustand MUST einen eingereihten Auffrisch-Frame derselben LED ersetzen, und
eine unveränderte Poll-Antwort MUST einen eingereihten Auffrisch-Frame nicht
verwerfen.

#### Scenario: Änderung während einer Auffrischrunde

- **WHEN** eine Auffrischrunde für 15 LEDs läuft, mehrere Frames davon noch
  warten und ein Executor seinen Zustand ändert
- **THEN** sendet `ma2pi` den geänderten Zustand als nächsten Frame an das
  Gerät, also spätestens nach einem Frame-Abstand, und setzt danach die
  Auffrischung fort

#### Scenario: Änderung einer LED aus der laufenden Runde

- **WHEN** ein Auffrisch-Frame für Note 65 wartet und sich der Zustand dieser
  LED ändert
- **THEN** geht für Note 65 nur der geänderte Zustand hinaus und kein
  Auffrisch-Frame mit dem alten Zustand

#### Scenario: Unveränderte Poll-Antwort

- **WHEN** ein Auffrisch-Frame für Note 65 wartet und eine Poll-Antwort den
  unveränderten Zustand dieser LED meldet
- **THEN** bleibt der Auffrisch-Frame eingereiht und wird gesendet

#### Scenario: Dauerlast an echten Änderungen

- **WHEN** echte Änderungen in kürzeren Abständen anfallen, als die Ausgabe sie
  senden kann
- **THEN** warten die Auffrisch-Frames, und es geht keine echte Änderung
  verloren
