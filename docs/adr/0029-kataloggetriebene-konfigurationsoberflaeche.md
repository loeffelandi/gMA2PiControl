# 0029. Kataloggetriebene Konfigurationsoberfläche

* Datum: 2026-11-29
* Entscheider: Andreas
* Konsultiert: –
* Informiert: –

## Status

Proposed

Ergänzt [6. Konfigurationsschema in TOML](0006-konfigurationsschema-in-toml.md)

Related to [9. Konfigurationsspeicherung unter /var/lib/ma2pi](0009-konfigurationsspeicherung-unter-var-lib-ma2pi.md)

Related to [28. Modulstruktur: Pakete mit stabiler Fassade](0028-modulstruktur-pakete-mit-stabiler-fassade.md)

## Kontext und Problemstellung

Die Weboberfläche kennt jede Einstellung als handgebautes Formular. Die Grenzen
stehen zusätzlich als Literale in den Parsern (`screen_encoders` Slots 1–4 und
Ziele 5–10, `[led]`-Farben 0–127). Wer eine Einstellung ergänzt, ändert Parser,
Serializer, Svelte-Seite und Tests, und UI und Validierung laufen auseinander.
`[led]`, Auflösung und Beschleunigung sind konfigurierbar, aber in der Oberfläche
unsichtbar.

## Entscheidungstreiber

* Eine neue Einstellung soll einen Katalogeintrag brauchen, keine neue Seite.
* UI und Validierung dürfen nicht auseinanderlaufen.
* `PUT /api/config` bleibt der einzige Schreibpfad.
* Geheimnisse (MA2-Passwort, PIN) dürfen nie im Katalog erscheinen.

## Betrachtete Optionen

* Katalog im Backend (`FieldSpec`-Deskriptoren neben den Parsern), UI rendert daraus
* Schema aus den Dataclasses generieren (Pydantic oder Typannotationen)
* Weiter Formulare von Hand bauen

## Entscheidung

Gewählt: **Katalog im Backend, UI rendert daraus.**

* Der Katalog liegt in `ma2pi/config/catalog/` (je Abschnitt ein Modul), die
  benannten Grenzen in `ma2pi/config/limits.py`. Parser und Katalog verwenden
  dieselben Konstanten; `config` bleibt ein Blatt im Importgraphen (ADR-0028).
* Jeder Eintrag beschreibt Pfad, Gruppe, Scope (`device`, `mapping`, `global`),
  Typ, Default, Grenzen, Einheit, Label, Hilfe, Sichtbarkeit und die Flags
  `advanced`, `restart_required`, `secret`.
* `GET /api/config/schema` liefert den Katalog als eigene, cachebare Antwort.
  Werte und aufgelöste Bindungen kommen weiter aus `/api/config` und `/api/status`.
* Das Frontend rendert Abschnitte mit semantischen Feldtypen (`integer`,
  `number`, `boolean`, `text`, `enum`, `color-index`, `control-ref`, `note`,
  `note-list`, `path`). Ein unbekannter Typ erscheint schreibgeschützt.
* Zuweisungsbezogene Felder bleiben im gemeinsamen Zuweisungsmodell
  (ADR-0025); der Katalog beschreibt sie nur als Verweis.
* Ein Test prüft Grenzwerte (`min`, `max`, `min − 1`, Default) gegen
  `parse_config` und die Abdeckung (jedes editierbare Feld genau einmal, begründete
  Ausnahmeliste).

### Konsequenzen

* Gut, weil neue Einstellungen ohne Seitencode in der Oberfläche erscheinen.
* Gut, weil Katalog und Validierung aus denselben Konstanten stammen und ein Test
  Abweichungen findet.
* Schlecht, weil der Katalog eine zusätzliche Beschreibungssprache ist, die gepflegt werden muss.
* Schlecht, weil semantische Sonderfälle (Notenbesitz, Control-Referenz) eigene
  Feldkomponenten brauchen.

### Bestätigung

Proposed. Wird nach Umsetzung und Abnahme des Changes `encoder-mode-led-ui`
(Hardware-Smoke 7.3) auf Accepted gesetzt.

## Vor- und Nachteile der Optionen

### Katalog im Backend, UI rendert daraus

* Gut, weil die Quelle der Wahrheit neben den Parsern liegt.
* Schlecht, weil der Katalog zusätzlich gepflegt wird.

### Schema aus den Dataclasses generieren

* Gut, weil weniger Handarbeit.
* Schlecht, weil die Validierung regelbasiert ist (Bereiche, Abhängigkeiten,
  Control-Referenzen) und Pydantic die bestehenden Fehlermeldungen ersetzen würde.

### Weiter Formulare von Hand bauen

* Gut, weil nichts Neues entsteht.
* Schlecht, weil jede Einstellung Parser-, Serializer- und Seitenarbeit erzeugt und Drift bleibt.

## Weitere Informationen

* Change: `encoder-mode-led-ui`
* API: `GET /api/config/schema`
