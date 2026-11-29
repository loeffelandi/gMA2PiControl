# Proposal

## Why

Das Terminal-Log auf der Statusseite wird von RX- und TX-Zeilen vieler Geräte
zugemüllt; es fehlt eine Möglichkeit, die Anzeige nach Gerät und Richtung
einzugrenzen. (Das ursprüngliche Auffrisch-Problem der ENC-LEDs löst der Change
`software-device-banks` durch Software-Bänke; Auffrisch-Vorrang ist dort
hinfällig.)

## What Changes

- Das Terminal-Log auf der Statusseite bekommt einen Gerätefilter (Alle oder
  eine Gerätekennung aus dem Log bzw. den erkannten Geräten) und einen
  Richtungsfilter (Alle, RX, TX). Die Filter wirken nur auf die Anzeige.
- Nicht mehr Teil dieses Changes: getrennte Auffrisch-Warteschlange, Vorrang
  echter LED-Änderungen, Wiedereinschalten von `refresh_interval_ms` (folgt
  über `software-device-banks` als Entfernung des Auffrischens).

## Capabilities

### New Capabilities

_Keine._

### Modified Capabilities

- `config-ui`: Requirement „Filter im Terminal-Log“ – Geräte- und
  Richtungsfilter für die Anzeige.

## Impact

- `web/src/lib/StatusPage.svelte` (+ Tests): Filter im Terminal-Log.
- Keine API-Änderung am Status-Snapshot oder am `activity`-Event.
- Keine Änderung an `ma2pi/feedback/service.py` in diesem Change.
