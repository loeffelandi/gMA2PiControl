# Proposal

## Why

Das periodische Auffrischen der ENC-LEDs (`refresh_interval_ms = 1500`) lässt
echte Zustandsänderungen hinter sich warten: Die Ausgabe sendet strikt in
Einreihungsreihenfolge mit 20 ms Abstand, eine Runde reiht 15 LEDs ein, und
eine Änderung für eine bereits aufgefrischte LED landet hinten. Im Betrieb
hing die LED dadurch spürbar hinter der MA her; das Auffrischen ist deshalb
in der `config.toml` vorläufig abgeschaltet (`refresh_interval_ms = 0`). Damit
fehlt aber wieder das richtige LED-Bild direkt nach einem Bankwechsel am ENC,
den das Gerät nicht meldet (auch laut Midicraft-Doku keine Bank-Change-Nachricht).

Zusätzlich müllen die Auffrisch-Frames das Terminal-Log auf der Statusseite
mit TX-Zeilen zu; es fehlt eine Möglichkeit, die Anzeige nach Gerät und
Richtung einzugrenzen.

## What Changes

- Die LED-Ausgabe je Gerät erhält zwei Warteschlangen: echte Änderungen (inkl.
  Aus-Zustand unbelegter LEDs) und Auffrischung. Die Pumpe sendet immer zuerst
  echte Änderungen; Auffrisch-Frames gehen nur hinaus, wenn keine echte
  Änderung wartet. Eine echte Änderung verdrängt einen eingereihten
  Auffrisch-Frame derselben LED.
- Eine neue Auffrischrunde wird eingereiht, sobald die Auffrisch-Warteschlange
  leer ist, unabhängig davon, ob echte Änderungen warten.
- Das Terminal-Log auf der Statusseite bekommt einen Gerätefilter (Alle oder
  eine Gerätekennung aus dem Log bzw. den erkannten Geräten) und einen
  Richtungsfilter (Alle, RX, TX). Die Filter wirken nur auf die Anzeige.
- Nach dem Live-Test wird `refresh_interval_ms = 1500` im ENC-Profil der
  `config.toml` wieder eingeschaltet.

Nicht Teil dieses Changes: Ableiten der angezeigten Bank aus Eingaben am
Gerät, Bündeln mehrerer LED-Frames in einem Schreibzugriff, Änderungen am
20-ms-Frame-Abstand.

## Capabilities

### New Capabilities

_Keine._

### Modified Capabilities

- `executor-feedback`: „Periodisches Auffrischen“ reiht nicht mehr nur bei
  leerer Gesamtausgabe ein; neues Requirement „Vorrang echter LED-Änderungen
  vor der Auffrischung“ für alle Auffrisch-Frames eines Geräts, nicht nur die
  derselben LED.
- `config-ui`: neues Requirement „Filter im Terminal-Log“ – Geräte- und
  Richtungsfilter für die Anzeige.

## Impact

- `ma2pi/feedback/service.py`: getrennte Auffrisch-Warteschlange, Pumpe mit
  Vorrang, `_queue_refresh` und `_reset_device`/`_clear_output`.
- `web/src/lib/StatusPage.svelte` (+ Tests): Filter im Terminal-Log.
- `config.toml`, `tests/golden/config_redacted.json`: Auffrischen wieder an.
- Tests: `tests/test_feedback.py`, `web/src/lib/StatusPage.test.ts`.
- Keine API-Änderung am Status-Snapshot oder am `activity`-Event.
