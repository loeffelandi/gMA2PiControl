# 0035. Szenarien als austauschbare Konfigurationen

* Datum: 2026-11-30
* Entscheider: Andreas
* Konsultiert: –
* Informiert: –

## Status

Proposed

Ergänzt [31. Verdrahtungsgraph als Logikschicht über dem Mapping](0031-verdrahtungsgraph-als-logikschicht-ueber-dem-mapping.md)
und [30. Geräteprofile in Dateien und kompakte Deklaration](0030-geraeteprofile-in-dateien-und-kompakte-deklaration.md)

## Kontext und Problemstellung

Belegung (`[mapping]`), Verdrahtung (`[graphs.*]`, `[graph]`) und LED-Logik (`[led]`) liegen
in einer einzigen Konfiguration. Die eingebaute Standard-Logik (früher „Standard-Szenarien“)
belegt dabei 20 Tasten. Ein eigener Graph, der eine dieser Tasten übernimmt, sieht sie nie
(die Standard-Logik nimmt sie vorher weg); entfernt man die Belegung, ist die Taste tot.
Der Praxisversuch („alles am Midicraft-ENC rot“) hat das gezeigt. Man kann keine zweite,
ganz andere Belegung bereithalten und umschalten, ohne die Konfiguration von Hand zu
überschreiben.

## Entscheidungstreiber

* Ein Wechsel darf nie Reste des alten Zustands hinterlassen (gehaltene Tasten, Modifier,
  Graph-Zustände).
* Alles unterhalb der Konfiguration (Engine, Graph-Laufzeit, Oberfläche, MCP) soll
  unverändert bleiben.
* Bestehende Installationen laufen ohne Eingriff weiter.
* Geräte, Verbindung und Zugang gehören nicht zu einem Szenario.

## Betrachtete Optionen

* Szenarien als Dateien in einem eigenen Verzeichnis (ein aktives, vollständig ersetzend)
* Szenarien als Abschnitte der Hauptdatei
* Mehrere vollständige Konfigurationskopien
* Das Standard-Szenario als sichtbare Graphen speichern

## Entscheidung

Ein **Szenario** ist eine komplette, austauschbare Einheit aus Belegung, Verdrahtung,
Standard-Logik-Schalter und LED-Logik. Es liegt als Datei `scenarios.d/<kennung>.toml`
(Verzeichnis über `scenarios_dir`, wie `profiles_dir` bei Profilen). Genau eines ist aktiv
(`[scenario] active`); beim Wechsel wird die wirksame Konfiguration vollständig ersetzt,
nichts wird gemischt. Die wirksame `AppConfig` bleibt eine einzige; Laufzeit, Oberfläche
und MCP sehen weiter genau eine Belegung.

Das mitgelieferte Standard-Szenario ist ein normales Szenario mit eingebauter
Standard-Logik **an**, damit das Verhalten gleich bleibt. Es lässt sich bearbeiten, ersetzen
(anderes Szenario aktivieren) und über „Standard wiederherstellen“ aus einer mit dem Paket
gelieferten Kopie (`ma2pi/defaults/standard.toml`) zurücksetzen. Die Logik selbst wird
weiterhin über „Zum Bearbeiten übernehmen“ zu eigenen Graphen, jetzt innerhalb des
Szenarios.

Der Wechsel läuft über den vorhandenen Konfigurationsweg (`PUT /api/config`, Generation,
Backup, `config`-Ereignis); Verwaltung (Kopieren, Titel, Löschen, Umwandeln,
Wiederherstellen) liegt unter `/api/scenarios`. Konfigurationen ohne `scenarios_dir` bleiben
gültig (ein implizites Szenario `standard`) und lassen sich verlustfrei umwandeln. MCP
bekommt `scenario_list` und `scenario_activate`.

### Konsequenzen

* Gut, weil man mehrere komplett verschiedene Belegungen bereithalten und sicher wechseln
  kann, ohne dass sich Tasten gegenseitig wegnehmen.
* Gut, weil Engine, Graph-Laufzeit, Oberfläche und MCP unverändert bleiben und alle
  bestehenden Prüfungen weiter gelten.
* Gut, weil der Wechsel ein einziger atomarer Schreibvorgang ist: bei Stromausfall ist die
  Konfiguration davor und danach gültig.
* Schlecht, weil der Wechsel wegen des MIDI-Remote-Abgleichs in der MA einige Sekunden
  dauern kann.
* Schlecht, weil Modifier und Graph-Zustände beim Wechsel neu beginnen (gewollt).
* Schlecht, weil „Standard wiederherstellen“ auf anderer Hardware an unpassenden Controls
  scheitern kann; es wird dann nichts geschrieben.
* Begriff: „Szenario“ meint nur noch diese Einheit. Die eingebaute Logik heißt
  „Eingebaute Standard-Logik“ (Schlüssel `graph.standard_scenarios` bleibt). Das „Szenario“
  in [33](0033-ein-zuweisungsort-szenario-parameter-am-knoten.md) (Parameter am Knoten) ist
  die frühere Bezeichnung der Standard-Logik.

### Bestätigung

Auf dem Pi: Umwandlung der laufenden Konfiguration ohne Verhaltensänderung, zweites
Szenario durch Kopieren anlegen und dort eine Taste anders belegen, Wechsel hin und zurück
(Tasten und LEDs am Gerät, MIDI-Remotes in der MA), „Standard wiederherstellen“, Wechsel
per MCP. Danach wird der Status auf Accepted gesetzt.

## Vor- und Nachteile der Optionen

### Dateien in einem eigenen Verzeichnis

* Gut, weil es dem bewährten Muster der Profile folgt (Prüfungen, Backups, Schreibreihenfolge).
* Gut, weil Hardware- und Szenario-Konfiguration getrennt bleiben.
* Schlecht, weil das Schreiben nun mehrere Dateien betrifft (atomar in fester Reihenfolge).

### Abschnitte der Hauptdatei

* Gut, weil nur eine Datei existiert.
* Schlecht, weil die Datei groß wird und Hardware und Szenarien vermischt.

### Vollständige Konfigurationskopien

* Gut, weil einfach zu verstehen.
* Schlecht, weil Geräte, Profile und Zugangsdaten je Kopie dupliziert würden.

### Standard-Szenario als sichtbare Graphen

* Gut, weil alles bearbeitbar wäre.
* Schlecht, weil der kompilierte Graph von Geräten, Bänken und LED-Noten abhängt und bei
  anderer Hardware nicht mehr passt (verworfen).

## Weitere Informationen

* OpenSpec-Change `add-config-scenarios`
* [33. Ein Zuweisungsort, Szenario-Parameter am Knoten](0033-ein-zuweisungsort-szenario-parameter-am-knoten.md)
* [34. MCP-Zugang zu Verdrahtung und Mapping im Daemon](0034-mcp-zugang-zu-verdrahtung-und-mapping-im-daemon.md)
