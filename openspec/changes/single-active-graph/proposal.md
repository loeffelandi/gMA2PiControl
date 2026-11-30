## Why

Die Verdrahtung hat heute einen Standard-Graphen, den man nur ansehen und
„zum Bearbeiten übernehmen“ kann, und daneben beliebig viele eigene Graphen,
die gleichzeitig laufen. Beides passt nicht zusammen: Der Standard-Graph belegt
schon fast alle Tasten, ein zweiter Graph sieht sie nie oder verdrängt sie
halb, und niemand sieht, was gerade wirklich wirkt.

Gewünscht ist ein einfaches Bild, ganz in der Verdrahtung: Es gibt den
**Standard-Graphen**. Man kann direkt an ihm arbeiten und ihn jederzeit auf die
Vorgabe **zurücksetzen**. Daneben legt man **weitere Graphen** an, jeder eine
komplett andere Verdrahtung. **Immer genau einer ist aktiv**, nie mehrere.

Ein früherer Entwurf (`add-config-scenarios`) hat daraus ein eigenes Konzept
„Szenarien“ mit Dateien, Kopfzeilen-Auswahl und Einstellungsabschnitt gemacht.
Das war falsch, ist umgesetzt und ausgerollt worden und wird vollständig
zurückgebaut.

## What Changes

- **Genau ein aktiver Graph:** Neuer Schlüssel `[graph] active` (Standard
  `"standard"`). Nur dieser Graph wirkt. Alle anderen bleiben gespeichert und
  tun nichts. Das Einschalten mehrerer Graphen entfällt (`enabled` je Graph
  und `[graph] standard_scenarios` entfallen).
- **Aktivieren:** Ein Wechsel ist ein atomarer Austausch im Betrieb: Wirkungen
  und gehaltene Ausgänge des bisherigen Graphen werden freigegeben, der neue
  beginnt mit frischem Zustand.
- **Standard-Graph direkt bearbeiten:** Der Standard-Graph (bisher
  schreibgeschützt) wird in der Verdrahtung wie jeder Graph bearbeitet. Das
  erste Speichern legt ihn als gespeicherten Graphen `standard` ab; ab dann
  ersetzt dieser die eingebaute Standard-Logik. „Zum Bearbeiten übernehmen“
  entfällt.
- **Standard zurücksetzen:** Löscht den gespeicherten Graphen `standard`; es gilt
  wieder die Vorgabe, die aus den Einstellungen der Geräteseite entsteht.
- **Liste in der Verdrahtung:** Der aktive Graph ist markiert, jeder andere hat
  „Aktivieren“. Der aktive Graph und `standard` lassen sich nicht löschen.
- **Übergang:** Beim ersten Laden einer alten Konfiguration (`enabled`,
  `standard_scenarios`) schreibt der Daemon sie in die neue Form um, mit Backup.
  Die laufende Konfiguration auf dem Pi (Standard-Logik an, keine eigenen
  Graphen) verhält sich danach unverändert.
- **MCP:** `wiring_set_enabled` wird zu `wiring_activate`; Übersicht nennt den
  aktiven Graphen; der aktive Graph ist nicht löschbar.
- **Rückbau von `add-config-scenarios`:** Szenariodateien, `/api/scenarios`,
  Szenario-Auswahl in der Kopfzeile und in den Einstellungen, MCP-Werkzeuge
  `scenario_list`/`scenario_activate`, ADR 0035 und die umgewandelte
  Konfiguration auf dem Pi.

### Nicht enthalten

- Eigene Tastenbelegung (Geräte-Tab) je Graph: die Belegung bleibt gemeinsam.
- Wechsel per Taste am Gerät, Zeitpläne, Import und Export von Graphen.
- Umbenennung der Oberflächentexte „Standard-Szenarien“ ist kleine Folgearbeit,
  keine Anforderung dieses Plans.
- Entfernen der eingebauten Python-Implementierung der Standard-Logik: sie bleibt
  als Vorgabe, solange der Standard-Graph nicht überschrieben ist.

## Capabilities

### New Capabilities

Keine.

### Modified Capabilities

- `signal-graph`: ein aktiver Graph statt mehrerer eingeschalteter; Standard-Graph
  mit gespeicherter Überschreibung und Zurücksetzen; Übergang alter Konfigurationen.
- `graph-editor`: Aktivieren in der Liste; Standard-Graph direkt bearbeiten und
  zurücksetzen.

## Impact

- Konfiguration: neuer Schlüssel `[graph] active`; `graph.standard_scenarios` und
  `graphs.<id>.enabled` entfallen (Schemaversion steigt, Migration beim Laden).
- Python: `ma2pi/config/graphs.py`, Laufzeitauswahl in `ma2pi/graph/validate.py`
  und `runtime.py`, Migration in `ma2pi/config_store/migrate.py`, Endpunkt zum
  Zurücksetzen, MCP-Werkzeuge.
- Oberfläche: Graphenliste der Verdrahtung, Standardansicht.
- Rückbau der drei Merges von `add-config-scenarios` und Ausrollen auf den Pi.
- Betrifft `add-mcp-server` (noch nicht archiviert): `wiring_set_enabled` wird
  umbenannt; dessen Spec und Doku sind mit anzupassen.
