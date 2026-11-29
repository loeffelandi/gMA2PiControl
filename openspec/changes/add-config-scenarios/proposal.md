# Proposal

## Why

Das Standard-Szenario (Screen-Modus, MA-Taste, Bank-Umschaltung, LEDs) und das
Mapping belegen heute schon fast jede Taste. Ein eigener Graph, der dieselben
Tasten übernehmen will, kollidiert damit: Er sieht die Tasten nie, weil das
Standard-Szenario sie zuerst nimmt, und wer die Belegung entfernt, um Platz zu
machen, zerstört die normale Funktion (Praxistest am MIDICRAFT ENC). Das
Standard-Szenario ist außerdem ein schreibgeschützter, impliziter Graph; man kann
es nur kopieren und muss dabei den eingebauten Teil abschalten.

Gewünscht ist die Aufteilung nach Szenarien: Ein Szenario ist eine **komplette,
eigene Belegung und Verdrahtung**. Das mitgelieferte Standard-Szenario ist der
Ausgangspunkt, ist als normales Szenario gespeichert, lässt sich bearbeiten und
wird durch das Aktivieren eines anderen Szenarios abgelöst. Szenarien liegen
nicht übereinander, sondern ersetzen sich, deshalb gibt es keine Konflikte um
Tasten und LEDs.

## What Changes

- **Neue Capability `config-scenarios`:** Szenarien als je eine Datei in einem
  Szenarienverzeichnis (`scenarios_dir`, wie `profiles_dir`), genau ein aktives
  Szenario (`[scenario] active`), Anlegen, Kopieren, Umbenennen, Löschen und
  Aktivieren, Standard-Szenario als gespeicherte Vorgabe mit „Standard
  wiederherstellen“.
- **Inhalt eines Szenarios:** Belegung (`[mapping]` mit Tasten, Playbacks,
  Encodern, Bänken, Auflösung, Beschleunigung), Verdrahtung (`[graphs]`) und die
  Standard-Logik (`[graph] standard_scenarios`, `[led]`). Geräte, Profile, MA-
  Verbindung, Netzwerk, PIN, Executor-Feedback und `[mcp]` gehören nicht dazu und
  gelten für alle Szenarien.
- **Aktivieren ersetzt vollständig:** Das aktive Szenario bildet die wirksame
  Konfiguration; nichts wird mit anderen Szenarien gemischt. Beim Wechsel werden
  gehaltene Tasten und Ausgänge des alten Szenarios freigegeben, die Engine neu
  aufgebaut, MIDI-Remotes in der MA abgeglichen und LEDs neu gesendet.
- **Bearbeiten wirkt auf das aktive Szenario:** Geräte-Tab, Verdrahtungs-Editor
  und MCP schreiben unverändert über `PUT /api/config`; die Anteile des Szenarios
  landen in dessen Datei.
- **Bestehende Installationen bleiben gültig:** Ohne `scenarios_dir` gibt es ein
  einziges, implizites Szenario `standard` in der Hauptdatei, Verhalten
  unverändert. Eine Umwandlung („In Szenarien aufteilen“) legt die Dateien an,
  mit Backup und ohne Verhaltensänderung.
- **Oberfläche:** aktives Szenario in der Kopfzeile mit Auswahl; Verwaltung in
  den Einstellungen; Warnung bei ungespeicherten Änderungen vor dem Wechsel.
- **MCP:** Szenarien lesen und aktivieren; Mapping- und Verdrahtungswerkzeuge
  nennen das aktive Szenario in ihrer Antwort.
- **BREAKING:** keine. Das Schema bleibt lesbar; Konfigurationen ohne
  `scenarios_dir` laufen unverändert.
- **Nicht enthalten:** Szenario-Wechsel per Taste am Gerät (Graph-Knoten),
  Szenarien mit eigenen Geräten oder Profilen, Zeitpläne, Import/Export einzelner
  Szenarien, Anlegen, Umbenennen und Löschen über MCP, Warnung bei doppelt
  übernommenen Tasten innerhalb eines Szenarios.

## Capabilities

### New Capabilities

- `config-scenarios`: Szenarien als komplette, austauschbare Belegung und
  Verdrahtung – Dateiform, aktives Szenario, Verwalten, Aktivieren,
  Standard-Szenario als Vorgabe, Umwandlung bestehender Konfigurationen,
  Oberfläche und MCP-Zugriff.

### Modified Capabilities

- `runtime-config`: neue Schlüssel `scenarios_dir` und `[scenario] active`; Routing
  von Patches in die Szenariodatei; Backups schließen das Szenarienverzeichnis ein.
- `config-ui`: Szenario-Auswahl in der Kopfzeile und Verwaltung in den
  Einstellungen.

## Impact

- **Code:** `ma2pi/config` (Laden, Szenariodateien, Auflösung des aktiven
  Szenarios), `ma2pi/config_store` (Routing, Schreiben, Backups, Umwandlung),
  Laufzeit-Austausch beim Aktivieren (`runtime`, Engine, Graph-Laufzeit, Feedback,
  MIDI-Remote-Abgleich), `ma2pi/web` (Endpunkte), `ma2pi/mcp` (Werkzeuge),
  `web/src` (Kopfzeile, Einstellungen).
- **Mitgelieferte Dateien:** `deploy/install.sh` und das Repository bekommen ein
  Szenarienverzeichnis mit `standard.toml`; Schutz vor Überschreiben wie bei
  den Profildateien.
- **Abhängigkeit:** Die MCP-Werkzeuge hängen an `add-mcp-server`; dieser Change
  wird zuerst archiviert.
- **Doku:** `docs/configuration.md`, `docs/api.md`, `docs/mcp.md`, README, ADR.
