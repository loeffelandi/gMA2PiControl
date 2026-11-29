# Spec Delta

## REMOVED Requirements

### Requirement: Periodisches Auffrischen

**Reason:** Software-Bänke halten das Gerät auf einem bekannten Kanal; das
Auffrischen aller Bank-Kanäle ist damit überflüssig und verzögerte echte
LED-Änderungen.

**Migration:** `refresh_interval_ms` wird noch gelesen, aber ignoriert und beim
nächsten Speichern entfernt (siehe `runtime-config`). Geräte ohne
Software-Bänke zeigen nach einem Hardware-Bankwechsel erst mit dem nächsten
Executor-Ereignis die richtigen Farben; für den ENC Software-Bänke einschalten.

## MODIFIED Requirements

### Requirement: LEDs aller Bänke

Hat ein Gerät mit Feedback mehrere Bänke und ohne Software-Bänke, SHALL `ma2pi`
die LEDs aller Bänke gleichzeitig führen (Kanal, Noten, Offset, Overlays). Mit
`software_banks = true` MUST nur die aktive Bank auf Kanal und Noten der
angezeigten Bank geführt werden. Beim Wechsel MUST Ziele neu berechnet, sofort
gepollt und nur Differenzen gesendet werden; wechselt der angezeigte Kanal,
MUST der gesamte LED-Zustand auf dem neuen Kanal neu gesendet werden.

#### Scenario: Nicht angezeigte Bank

- **WHEN** das ENC Bank 1 zeigt und `software_banks` aus ist und der Executor von Bank 2, Taste 1, läuft
- **THEN** sendet `ma2pi` die LED für diese Taste auf Kanal 2

#### Scenario: Unbelegte Taste einer weiteren Bank

- **WHEN** eine LED-fähige Taste von Bank 3 kein Playback-Ziel hat und `software_banks` aus ist
- **THEN** erhält sie auf Kanal 3 den Aus-Zustand

#### Scenario: Software-Bank aktiv

- **WHEN** `software_banks = true`, angezeigte Bank 1 (Kanal 1), aktive Bank 2 und der Executor von Bank 2 Taste 1 läuft
- **THEN** sendet `ma2pi` die LED dieser Taste auf Kanal 1 mit der Note aus Bank 1

#### Scenario: Wechsel der aktiven Bank

- **WHEN** die aktive Bank von 1 auf 3 wechselt
- **THEN** fragt `ma2pi` die Executoren der Bank 3 ohne Warten auf das nächste Intervall ab und sendet nur LEDs, deren Zustand sich ändert

#### Scenario: Hardware-Wechsel ändert den Kanal

- **WHEN** die angezeigte Bank von 1 auf 2 wechselt (Kanal 2)
- **THEN** sendet `ma2pi` den aktuellen Zustand aller LEDs dieses Geräts auf Kanal 2 neu

## ADDED Requirements

### Requirement: Bank-Anzeige auf den LEDs

Nach jedem Wechsel der aktiven Bank eines Geräts mit Software-Bänken und aktivem
Feedback SHALL `ma2pi` für `bank_indicator_ms` (Default 2000, `0` = aus) die
LEDs der Layout-Spalte n in `bank_indicator_color` (Default `magenta`) zeigen
und die übrigen Feedback-LEDs ausschalten. LEDs, die `[led]` oder ein
LED-Knoten im Graph belegt, MUST unberührt bleiben. Danach MUST der aktuelle
Executor-Zustand erscheinen. Übersteigt n die Spaltenzahl, entfällt die Anzeige.

#### Scenario: Bank 2 gewählt

- **WHEN** die aktive Bank auf 2 wechselt, `bank_indicator_ms = 2000` und das Layout hat fünf Spalten
- **THEN** leuchten für zwei Sekunden die LED-fähigen Tasten der zweiten Spalte in Magenta, die übrigen Feedback-LEDs sind aus, danach erscheint der Executor-Zustand

#### Scenario: Executor ändert sich während der Anzeige

- **WHEN** während der Bank-Anzeige ein Executor der neuen Bank startet
- **THEN** zeigt die LED nach Ablauf der Anzeige den laufenden Zustand

#### Scenario: Graph-LED bleibt

- **WHEN** ein LED-Knoten im Graph eine Note des ENC belegt und die Bank wechselt
- **THEN** behält diese LED den Zustand des Graphen

#### Scenario: Anzeige aus

- **WHEN** `bank_indicator_ms = 0` ist und die Bank wechselt
- **THEN** erscheint keine Bank-Anzeige und nur die Executor-LEDs folgen

#### Scenario: Bank über der Spaltenzahl

- **WHEN** die aktive Bank 6 ist und das Layout fünf Spalten hat
- **THEN** erscheint keine Bank-Anzeige und die Executor-LEDs folgen ohne Unterbrechung
