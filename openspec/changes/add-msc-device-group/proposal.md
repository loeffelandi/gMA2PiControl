# Proposal

## Why

grandMA2 adressiert Ethernet-MSC über die Device-ID im SysEx: Device 0–111, Group 1–15 oder All. Der Pi schreibt heute immer All (`7F`) und nimmt jede Device-ID an. Dadurch reagieren Konsole und Pi auf dieselben Pakete, sobald beide den UDP-Port hören. Device und Group sollen einstellbar sein, damit MSC an die Konsole und MSC an den Pi auseinanderfallen.

## What Changes

- MSC zur Konsole (`osc.msc`) bekommt `send` (`all`, `device` oder `group`), `device` (0–111) und `group` (1–15). `all` bleibt der Default und schreibt weiter `7F`.
- MSC vom Pi (`osc.out`) bekommt `device` und `group`. Angenommen wird die eigene Device-ID, die eigene Group-ID und All (`7F`). Jede andere Device-ID wird verworfen.
- Command Format bleibt `7F` (All) und ist keine Einstellung. Der MIDI-Kanal bleibt außen vor.
- Das UDP-Ziel ändert sich nicht: MSC zur Konsole bleibt Unicast an den MSC-Host. Device und Group wählen den Empfänger im SysEx, nicht die IP.
- Die OSC-Seite zeigt die Felder im MSC-Bereich von Eingang und Ausgang, mit denselben Grenzen wie die Konsole.

## Capabilities

### New Capabilities

- Keine.

### Modified Capabilities

- `osc-receiver`: Das MSC-Paket trägt die gewählte Device-ID statt fest `7F`.
- `osc-output`: Der Lauscher verwirft MSC, dessen Device-ID weder All noch die konfigurierte Device- oder Group-ID ist.
- `runtime-config`: `[osc.msc]` und `[osc.out]` nehmen die neuen Schlüssel an; Apply übernimmt sie ohne Neustart.
- `config-ui`: Der OSC-Tab erfasst Senden-an, Device und Group für den Eingang und Device und Group für den Ausgang.

## Impact

- `ma2pi/osc/msc.py` baut und liest die Device-ID. `ma2pi/config/osc.py`, Serialisierung, `docs/configuration.md`, OSC-Seite und Übersetzungen.
- Bestehende Konfiguration ohne die neuen Schlüssel bleibt gültig und verhält sich wie bisher, solange die Konsole All sendet. Eine fremde Device-ID, die der Ausgang heute noch übersetzt, fällt danach weg.
- Keine neuen Abhängigkeiten. Der Einstellungskatalog bleibt ohne `osc.*`.
