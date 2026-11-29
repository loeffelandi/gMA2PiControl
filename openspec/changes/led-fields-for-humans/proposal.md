# Proposal

## Why

LED-Felder zeigen heute Protokollwerte: Farbe als Index 0–127, Helligkeit als
MIDI-Velocity, LED als Notennummer, Gerät als Freitext. Bei der Abnahme der
Verdrahtung war das im Inspektor des LED-Knotens unbedienbar („ich will eine
Farbe auswählen“). Die Daten für eine verständliche Darstellung gibt es schon:
Palette je Protokoll, Farbtabelle des ASL samt Profil-Überschreibungen,
Noten und Labels der Tasten.

## What Changes

- **Farbe:** Farbfelder werden ein Farbwähler mit den benannten Farben der
  Palette des betroffenen Geräts (Farbfeld und deutscher Name). Werte außerhalb
  der Palette erscheinen als „eigene Farbe“; beim ASL gibt es zusätzlich
  „weitere Farben“ mit allen Indizes. Der Index steht nur noch als Detail im
  Tooltip.
- **Helligkeit:** neuer Feldtyp `led-level`. ASL: Prozent mit Schieberegler.
  Midicraft: Auswahl „aus“, „gedimmt“, „hell“.
- **LED:** Notenfelder einer LED zeigen die Taste („LED von Taste …“) mit Label
  aus dem Layout statt einer Zahl.
- **Gerät:** neuer Feldtyp `device-ref`, eine Auswahl der konfigurierten
  Geräte (für LED-Knoten nur Geräte mit LEDs).
- **Katalog:** Felder nennen, welches Gerät ihre Palette bestimmt
  (`led_device`: Knotenparameter, `[led]`-Gerät oder Profil). Der Knoten
  „LED“ nutzt `device-ref`, `note`, `color-index` und `led-level`.
- **API:** `GET /api/devices` liefert je Gerät `led` (Protokoll, Palette mit
  Index, Name und Anzeigefarbe, LED-Noten, Helligkeitsart, ob es das
  `[led]`-Gerät ist).
- Gespeicherte Werte und Laufzeit bleiben unverändert (Index, 0–127, Note,
  Gerätename). **BREAKING:** keine.

## Capabilities

### New Capabilities

Keine.

### Modified Capabilities

- `config-ui`: Farbvorschau mit Index wird zur Farbwahl; neue Darstellungen für
  Helligkeit, LED-Taste und Gerät.
- `config-catalog`: neue Feldtypen `led-level` und `device-ref`, Gerätebezug
  von LED-Feldern, LED-Angaben je Gerät.

## Impact

- **Backend:** `ma2pi/config/catalog/spec.py` (Typen, `led_device`),
  `catalog/led.py`, `catalog/profiles.py`, `ma2pi/graph/nodes/display.py`,
  `ma2pi/graph/nodes/sources.py` (`device`), `ma2pi/graph/params.py`
  (Prüfung der Typen), `ma2pi/web/devices.py` (`led`), `docs/api.md`, Tests.
- **Frontend:** `settings/Field.svelte`, `fields/ColorField.svelte`, neue
  `fields/LevelField.svelte`, `fields/DeviceField.svelte`, `NoteField`,
  `settings/validate.ts`, Gerätekontext für Felder, `graph/Inspector.svelte`,
  `SettingsSection.svelte`, Tests.
- Wirkt auch auf die offenen Changes `wiring-graph-editor` (Inspektor) und
  `retire-mapping-tab` (Inspektor der Standard-Szenarien, Reiter „Feedback“):
  beide nutzen dieselben Feldkomponenten und bekommen die Darstellung mit.
