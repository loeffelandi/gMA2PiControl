# 0034. MCP-Zugang zu Verdrahtung und Mapping im Daemon

* Datum: 2026-11-29
* Entscheider: Andreas
* Konsultiert: –
* Informiert: –

## Status

Proposed

Ergänzt [8. Eingebettete Web-UI im Daemon-Prozess](0008-eingebettete-web-ui-im-daemon-prozess.md)

Related to [13. LAN-Zugriffsmodell mit einfacher PIN-Sperre](0013-lan-zugriffsmodell-mit-pin.md)

Related to [25. Gemeinsames Zuweisungsmodell für Mapping- und Geräte-Tab](0025-gemeinsames-zuweisungsmodell-fuer-mapping-und-geraete-tab.md)

Related to [31. Verdrahtungsgraph als Logikschicht über dem Mapping](0031-verdrahtungsgraph-als-logikschicht-ueber-dem-mapping.md)

## Kontext und Problemstellung

Die beiden Hauptaufgaben beim Einrichten sind das Mapping der Controls und die
Verdrahtung mit Graphen. Ein Agent (Cursor, Claude Desktop) hat dafür keinen
strukturierten Zugang; ohne eigenen Endpunkt müsste er JSON-API,
Zuweisungsmodell mit Bänken und Vererbung und die TOML-Form selbst
zusammensetzen. Gewollt ist ein MCP-Zugang auf dem Pi, der dieselben Regeln
nutzt wie Geräte-Tab, Editor und Validierung, ohne zweiten Dienst und ohne neue
Abhängigkeit.

## Entscheidungstreiber

* Agenten sollen Belegungen und Graphen lesen, prüfen und beobachten können,
  ohne Show-Risiko.
* Gleiche Ergebnisse wie in der Oberfläche: dieselbe Auflösung, dieselben
  Patches.
* Kein zweiter Prozess auf dem Pi (Update- und Sicherheitspfad).
* LAN-Modell (ADR-0013) und PIN bleiben gültig; Schreiben ist opt-in.
* Keine neuen Python-Abhängigkeiten; Fußabdruck des Daemons bleibt klein.

## Betrachtete Optionen

* MCP-Endpunkt im Daemon (`POST /mcp` auf Port 8080), Protokoll von Hand
* Eigener stdio-Prozess auf dem Laptop mit offiziellem MCP-SDK gegen die JSON-API
* Beides: gemeinsame Werkzeugschicht, zwei Transporte

## Entscheidung

Gewählt: **MCP-Endpunkt im Daemon als `POST /mcp`**, ohne neue Abhängigkeit.

* Protokollrevisionen `2026-07-28` und `2025-03-26` bis `2025-11-25`; immer
  JSON, kein SSE.
* Optionaler Bearer-Token; mit aktiver PIN und ohne Token ist `/mcp` gesperrt.
* Lesen und Prüfen immer; Speichern nur mit `[mcp] write = true` (Default aus).
  Frei geschriebene MA-Befehle auf Tasten und in Graphen zusätzlich nur mit
  `[mcp] allow_commands = true` (Default aus).
* Schreibwerkzeuge ändern nur Graphen und die Belegung von Controls; `[mcp]`,
  Bank-Einstellungen, Geräte, Profile und Zugangsdaten sind über MCP nicht
  erreichbar. Neue Graphen entstehen ausgeschaltet.
* Das Zuweisungsmodell bekommt ein Python-Gegenstück; eine gemeinsame Fixture
  prüft TypeScript und Python auf dieselbe Auflösung und dieselben Patches.
* Die Schreibgrenze gilt für den MCP-Kanal. Gegen einen Agenten, der die übrige
  API direkt aufruft, schützt nur die PIN; PIN plus Token beschränkt ihn auf MCP.

### Konsequenzen

* Gut, weil Agenten denselben Stand sehen wie Geräte-Tab, Editor und Laufzeit.
* Gut, weil kein zweiter Dienst und kein SDK auf dem Pi nötig sind.
* Gut, weil Schreiben bewusst und eng begrenzt ist.
* Schlecht, weil das Protokoll selbst gepflegt werden muss (Client-Drift).
* Schlecht, weil das Zuweisungsmodell zweimal existiert und nur die Fixture
  Drift verhindert.
* Schlecht, weil ältere Parser `[mcp]` ablehnen (Rollback braucht Backup).
* Schlecht, weil die Schreibgrenze ohne PIN keine echte Sandbox ist.

### Bestätigung

Bestätigt, wenn der Smoke-Test mit Cursor gegen `--dry-run` und die
Pi-Abnahme (Tasks 9.2 und 9.3 des Changes `add-mcp-server`) bestanden sind.

## Vor- und Nachteile der Optionen

### stdio-Prozess mit SDK

* Gut, weil offizielles SDK und kein Protokoll-Handwerk.
* Schlecht, weil der Agent die Pi-API kennen und Auth selbst führen muss;
  zwei Welten (Laptop-Prozess und Daemon).

### Beide Transporte

* Gut, weil Flexibilität.
* Schlecht, weil doppelter Pflegeaufwand ohne Nutzen in der ersten Stufe.

## Weitere Informationen

* OpenSpec-Change `add-mcp-server`.
* Specs: `mcp-server`, Deltas an `runtime-config`, `config-catalog`, `config-ui`.
