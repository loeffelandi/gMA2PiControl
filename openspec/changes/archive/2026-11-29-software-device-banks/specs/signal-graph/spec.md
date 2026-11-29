# Spec Delta

## MODIFIED Requirements

### Requirement: Standard-Szenarien als impliziter Graph

Die Felder für Screen-Modus (`mapping.keys.*.screen_mode`,
`mapping.screen_encoders`, `mapping.screen_mode.momentary`), Auflösung
(`mapping.encoder_resolution`, `mapping.keys.*.encoder_press`), Modus-,
Fine- und Nipple-LED (`[led]`) sowie die Bank-Umschaltung
(`mapping.bank_select`) MUST in einen impliziten, schreibgeschützten Graphen
kompiliert werden, der das bisherige bzw. beschriebene Verhalten exakt erhält.
Mit `[graph] standard_scenarios = "off"` entfällt er.

#### Scenario: Konfiguration ohne Graphen

- **WHEN** eine Konfiguration ohne `[graphs]` geladen wird
- **THEN** verhalten sich Screen-Modus, momentaner MA-Modus, Auflösung und alle drei LEDs wie vor dieser Änderung

#### Scenario: Momentaner Modifier

- **WHEN** der momentane Modifier gehalten und ein Slot-Encoder gedreht wird
- **THEN** adressiert der Frame den zugeordneten Screen-Encoder und beim Loslassen wieder den Attribut-Encoder

#### Scenario: Modus-LED

- **WHEN** der effektive Screen-Modus wechselt
- **THEN** wechselt die Modus-LED innerhalb einer Sekunde auf Grün oder Rot

#### Scenario: Fine- und Nipple-LED

- **WHEN** die Fine- oder die Nipple-Taste gehalten und losgelassen wird
- **THEN** wechselt die jeweilige LED zwischen heller und gedimmter Stufe

#### Scenario: Modus-Toggle bei gehaltener Fine-Taste

- **WHEN** die Fine-Taste gehalten wird und der Screen-Modus umgeschaltet wird
- **THEN** ändert nur die Modus-LED ihre Farbe und die Fine-LED bleibt hell

#### Scenario: Screen-Modus überdauert Reconnect

- **WHEN** der feste Screen-Modus eingeschaltet ist und die onPC-Verbindung neu aufgebaut wird
- **THEN** bleibt der Screen-Modus eingeschaltet wie vor dieser Änderung

#### Scenario: Bank-Umschaltung mit Modifier

- **WHEN** `mapping.bank_select` den Modifier `ma` und die Zeile `u1` → `midicraft-enc` Bank 1 enthält und MA gehalten U1 gedrückt wird
- **THEN** wird die aktive Bank von `midicraft-enc` 1, U1 erreicht weder Playback-Router noch Mapping, und MA wird unverändert an die onPC gesendet

#### Scenario: Taste ohne Modifier

- **WHEN** dieselbe Belegung gilt und U1 ohne gehaltenes MA gedrückt und losgelassen wird
- **THEN** führt das Mapping U1 mit Press und Release aus wie ohne Bank-Umschaltung, und die Bank bleibt unverändert

#### Scenario: Modifier losgelassen während U1 gehalten

- **WHEN** MA gehalten U1 gedrückt, dann MA und danach U1 losgelassen wird
- **THEN** erreicht auch das Release von U1 das Mapping nicht

#### Scenario: Leerer Modifier

- **WHEN** `mapping.bank_select` keinen Modifier nennt
- **THEN** schaltet jeder Druck einer belegten Taste die Bank, und die Taste erreicht das Mapping nie

#### Scenario: Eine Taste, zwei Geräte

- **WHEN** zwei Zeilen `u2` auf ENC und PUSH mit Bank 2 legen und der Modifier gehalten wird
- **THEN** setzen beide Geräte ihre aktive Bank auf 2
