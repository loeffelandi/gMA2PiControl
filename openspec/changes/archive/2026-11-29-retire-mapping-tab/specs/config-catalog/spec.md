# Spec Delta

## ADDED Requirements

### Requirement: Platzierung nach Scope und Szenario

Jedes Feld MUST genau einen Scope besitzen. Felder, die die Standard-Szenarien
einem Knoten zuordnen, erscheinen im Inspektor dieses Knotens; übrige Felder
mit Scope `device` oder `mapping` im Geräte-Tab, und zwar bei den Controls, für
die sie gelten, oder in den Geräteeinstellungen; Scope `global` in einem
gemeinsamen Abschnitt. Jedes nicht veraltete Feld MUST einen dieser Orte haben.

#### Scenario: LED-Ausgabe gehört zum Gerät

- **WHEN** `led.enabled`, `led.device` oder ein Feld aus `[led.channels]` im Katalog geführt wird
- **THEN** erscheint es in den Geräteeinstellungen des LED-Geräts und nicht in der Verdrahtung

#### Scenario: Szenario-Parameter gehört zum Knoten

- **WHEN** ein Feld wie `led.nipple_note` von den Standard-Szenarien einem Knoten zugeordnet wird
- **THEN** erscheint es im Inspektor dieses Knotens und nicht im Geräte-Tab

#### Scenario: Auflösung gehört zum Encoder

- **WHEN** ein Feld aus `[mapping.encoder_resolution]` im Katalog geführt wird
- **THEN** erscheint es im Reiter „Control“ jedes Attribut-Encoders, gekennzeichnet als für alle Attribut-Encoder geltend

#### Scenario: Executor-Rückmeldung gehört zur Taste

- **WHEN** ein Feld aus `[feedback]` oder `led_feedback` eines Profils im Katalog geführt wird
- **THEN** erscheint es im Reiter „Feedback“ der Controls mit LED, gekennzeichnet als für das Gerät oder alle Geräte geltend

## REMOVED Requirements

### Requirement: Scope bestimmt die Platzierung

**Reason**: Der Mapping-Tab, dem Scope `mapping` zugeordnet war, entfällt, und
die Parameter der Standard-Szenarien wandern in die Verdrahtung.
**Migration**: Requirement „Platzierung nach Scope und Szenario“; der Scope im
Katalog bleibt unverändert.
