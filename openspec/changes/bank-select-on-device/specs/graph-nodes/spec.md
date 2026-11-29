# Spec Delta

## ADDED Requirements

### Requirement: Bank-Anzeige halten

Der Knoten „Bank-Anzeige halten“ (`bank.indicator`) SHALL, solange sein bool-Eingang
`in` wahr ist, die Bank-Anzeige des eingestellten Geräts dauerhaft zeigen und
mit dem Wechsel zu falsch beenden. Parameter ist das Gerät; ein unbekanntes Gerät
oder eines ohne `software_banks = true` MUST die Validierung mit dem Pfad
`device` ablehnen. Beim Tausch oder Stoppen des Graphen MUST die Anzeige enden.

#### Scenario: Halten und Loslassen

- **WHEN** ein Knoten mit Gerät `midicraft-enc` an einem Eingang liegt, der wahr und danach falsch wird
- **THEN** zeigt `midicraft-enc` die Bank-Anzeige, solange der Eingang wahr ist, und nach dem Wechsel zu falsch wieder den Executor-Zustand

#### Scenario: Gerät ohne Software-Bänke

- **WHEN** der Knoten ein Gerät ohne `software_banks = true` nennt
- **THEN** lehnt die Validierung den Parameter `device` ab

#### Scenario: Graph-Tausch

- **WHEN** die Anzeige gehalten wird und der Graph getauscht oder gestoppt wird
- **THEN** endet die Anzeige und die Executor-LEDs erscheinen wieder
