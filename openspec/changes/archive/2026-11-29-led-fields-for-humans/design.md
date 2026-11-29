# Design

## Context

- Farben: `ma2pi/palette.py` (`PALETTE`, `PALETTE_RGB`),
  `feedback/encoders.py` (`ASL_DEFAULT_COLORS`, Profil-`colors` überschreiben
  einzelne). Midicraft sendet die Palettenposition, das ASL einen Index 0–127
  (RGB mit 2 Bit je Kanal).
- Helligkeit: ASL nutzt 0–127 direkt; Midicraft bildet `level` auf aus
  (`<= 0`), gedimmt (`< 64`) und hell ab (`FeedbackService._graph_state`).
- `graph/leds.py`: `led_device()` (Gerät der `[led]`-Funktionen) und
  `led_protocol()` (Protokoll aus `led_feedback` oder ASL für das
  `[led]`-Gerät).
- Der Knoten „LED“ führt `device` als `text`, `note`, Farben und Helligkeit als
  `integer`. `check_param` behandelt `color-index` bisher als Zeichenkette
  (kein Knoten nutzt den Typ).

## Goals / Non-Goals

**Goals:** verständliche Felder ohne Änderung an gespeicherten Werten oder
Laufzeit; eine Feldkomponente je Typ, die in Einstellungen und Inspektor
gleich aussieht.

**Non-Goals:** neue Palettenfarben, Farbwahl per RGB-Rad, Änderungen an der
LED-Ausgabe.

## Decisions

### 1. Gerätebezug als Katalogattribut `led_device`

`FieldSpec.led_device` nennt die Quelle des Geräts: einen Knotenparameter
(`"device"`), `"@led"` für das `[led]`-Gerät oder `"@profile"` für das Profil
im Pfad (`profiles.<name>.…`). Die Oberfläche löst das mit einer Hilfsfunktion
auf und übergibt dem Feld die LED-Angaben des Geräts.

*Alternative:* neue Typen je Protokoll. Verworfen, weil das Protokoll erst mit
dem gewählten Gerät feststeht.

### 2. LED-Angaben in `GET /api/devices`

`led = {protocol, palette: [{name, index, css}], notes, levels, output}` je
Gerät, berechnet mit `led_protocol()` und derselben Tabelle wie
`AslEncoder`. `css` für das ASL aus der 2-Bit-Formel (wie die bisherige
Vorschau), für Midicraft aus `PALETTE_RGB`. `notes`: `led_notes` des Profils,
sonst alle Noten des Profils. Ein Kontext in der Oberfläche
(`provideDevices`) macht die Geräteliste für Felder zugänglich.

### 3. Feldkomponenten

- `ColorField`: Mit Palette ein Raster von Farbfeldern (Radiogruppe,
  tastaturbedienbar), Name des gewählten Eintrags daneben, für Werte außerhalb der Palette beim ASL ein Name aus der
  Anzeigefarbe (gleiche untere sechs Bits wie eine Palettenfarbe, sonst Farbton
  mit „hell“/„dunkel“), sonst „eigene Farbe“, beim ASL „weitere Farben“ (aufklappbar, 128 Felder). Ohne
  Palette die bisherige Indexeingabe.
- `LevelField` (`led-level`): `percent` → Schieberegler und Zahl in %
  (`round(v*100/127)` ↔ `round(p*127/100)`); `steps` → Auswahl aus (0),
  gedimmt (25), hell (127), gelesen über die Schwellen der Laufzeit.
- `NoteField` mit LED-Angaben: Auswahl der Tasten, deren Note in `notes`
  liegt, Label aus dem Layout; sonst Zahl wie bisher. Der Konflikthinweis
  bleibt.
- `DeviceField` (`device-ref`): Auswahl der Geräte; `ref_kind = "led"`
  filtert auf Geräte mit `led`; `nullable` bzw. Default `""` ergibt
  „automatisch“ bzw. „jedes Gerät“.

### 4. Katalog und Knoten

- `[led]`: Farben `color-index`, Helligkeiten `led-level`, Noten `note`, alle
  mit `led_device="@led"`; `led.device` wird `device-ref` (`ref_kind="led"`).
- `profile.led_feedback`: `bright_level`/`dark_level` `led-level`,
  `colors.*` `color-index`, jeweils `led_device="@profile"`.
- Knoten „LED“: `device` `device-ref` (`ref_kind="led"`), `note` `note`,
  Farben `color-index`, Helligkeit `led-level`, alle mit `led_device="device"`.
  „Control“ (`input.control`): `device` `device-ref` mit Default `""`.
- `check_param`: `color-index`, `led-level` als ganze Zahl im Bereich;
  `device-ref` als Zeichenkette (leer erlaubt, wenn der Default leer ist).

## Risks / Trade-offs

- [ASL-Anzeigefarbe ist eine Näherung (2 Bit je Kanal)] → wie bisher; der
  Name ist maßgeblich, der Index steht im Tooltip.
- [Gerät im Knoten noch leer] → Felder fallen auf Zahleneingabe zurück.
- [Prozent rundet: 50 % ↔ 64] → beide Richtungen getestet; der gespeicherte
  Wert bleibt die Quelle.
