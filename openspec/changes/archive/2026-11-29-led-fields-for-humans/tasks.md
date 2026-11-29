# Tasks

## 1. Backend

- [x] 1.1 `FieldSpec`: Typen `led-level`, `device-ref`, Attribut `led_device` in `to_payload`; `check_param` prüft `color-index`/`led-level` als ganze Zahl im Bereich und `device-ref` als Zeichenkette. Test: Katalog- und Parameter-Tests grün, neue Fälle für die Typen.
- [x] 1.2 Katalog `[led]` und `profile.led_feedback` sowie Knoten „LED“ und „Control“ auf die neuen Typen und `led_device` umstellen. Test: Schema- und Knotenkatalog-Tests; Grenzwerte bleiben gültig.
- [x] 1.3 `GET /api/devices`: `led` je Gerät (Protokoll, Palette mit Profil-Überschreibungen, Noten, Helligkeitsart, `[led]`-Gerät). Test: ASL mit `colors`, Midicraft, Gerät ohne LEDs; `docs/api.md` ergänzt.

## 2. Oberfläche

- [x] 2.1 Typen in `api.ts`, Gerätekontext für Felder und Auflösung von `led_device` (Parameter, `@led`, `@profile`); `validate.ts` kennt die neuen Typen. Test der Auflösung.
- [x] 2.2 `ColorField` als Farbwähler (Palette, eigene Farbe, weitere Farben beim ASL, Index im Tooltip). Test: Wahl speichert den Geräteindex, eigene Farbe, Midicraft ohne weitere Farben, Fallback ohne Gerät.
- [x] 2.3 `LevelField` (Prozent und Stufen) und `DeviceField`; `NoteField` mit Tastenwahl. Test: 50 % ↔ 64, gedimmt < 64, Gerätefilter, Note 11 als `asl_button_3`.
- [x] 2.4 `Field`, `SettingsSection` und `graph/Inspector` reichen das Gerät durch; svelte-autofixer ohne Befunde. Test: Inspektor eines LED-Knotens zeigt Farbwähler und Prozent.

## 3. Anschlüsse mit Klartext

- [x] 3.1 Backend: `PortRule.label`/`help` und Standardbezeichnungen nach Kennung, im Katalog für Regeln und Anschlüsse; Knoten LED, Encoder-Ziel, Skalieren, Takt, Flanke, Umschalter mit eigenen Texten. Test: jeder Anschluss hat eine Bezeichnung, Zähler und Knotentexte.
- [x] 3.2 Frontend: Inspektor, Fläche und Quellenliste zeigen Bezeichnung und Hilfe; Signalarten ohne englische Zusätze. Test: Inspektor nennt keine `(bool)`, `(number)`, `(pulse)`.

## 3b. Farbnamen

- [x] 3.3 Farben außerhalb der Palette beim ASL benennen (`colorNameOf`). Test: Index 8 „Dunkelgrün“, 116 „Orange“, 121 „Hellorange“, 123 „Rosa“.

## 4. Abschluss

- [x] 4.1 `pytest -q`, in `web/` `npm run check`, `npm run test`, `npm run build`, `npm run check:offline`; `openspec validate led-fields-for-humans --strict`.
- [x] 4.2 Deploy auf den Pi und Sichtprüfung im Inspektor eines LED-Knotens und in den LED-Einstellungen.

## Workflow follow-up

- Archivieren nach der Sichtprüfung durch den Benutzer.
