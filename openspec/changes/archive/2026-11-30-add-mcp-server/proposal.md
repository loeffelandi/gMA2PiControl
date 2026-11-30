# Proposal

## Why

Die beiden Hauptaufgaben beim Einrichten sind das Mapping (welche Taste, welcher
Fader, welcher Encoder macht was auf der grandMA2) und die Verdrahtung (Graphen
für Ebenen, Umschalter und LED-Logik). Beides geht heute nur in der Oberfläche
oder in der TOML-Datei. Ein Agent (Cursor, Claude Desktop) hat keinen sicheren,
strukturierten Zugang: Er müsste JSON-API, Zuweisungsmodell mit Bänken und
Vererbung und die TOML-Form selbst zusammensetzen; Fehlerpfade und
Schreibgrenzen wären unklar. Ein MCP-Zugang im Daemon macht beides für Agenten
bedienbar, mit denselben Regeln wie Geräte-Tab und Editor.

## What Changes

- **Neuer MCP-Endpunkt** `POST /mcp` im Daemon (gleicher Port wie die Oberfläche),
  ohne neue Abhängigkeit.
- **Neue Capability `mcp-server`:** Protokoll (Revision 2026-07-28 und ältere
  mit `initialize`), Zugriff mit optionalem Bearer-Token und Werkzeuge in drei
  Bereichen:
  - **Gemeinsam:** Status, Geräte mit Controls und Bänken, Hardkey-Namen.
  - **Mapping:** effektive Belegung je Gerät und Bank lesen, Belegung prüfen,
    setzen und entfernen (Hardkey, Command, Executor, Encoder, Modifier; global
    oder nur für eine Bank).
  - **Verdrahtung:** Überblick, Knotenkatalog, Beispiele, Graph lesen, prüfen,
    live beobachten, speichern, ein- und ausschalten, löschen.
- **Abschnitt `[mcp]`** in der Konfiguration: `write` (Standard aus) erlaubt
  Speichern; `allow_commands` (Standard aus) erlaubt zusätzlich frei
  geschriebene MA-Befehle auf Tasten und in Graphen; optionales `token`. Wirkt
  ohne Dienstneustart.
- **Katalog und Oberfläche:** Felder `mcp.write` und `mcp.allow_commands`,
  Token wie PIN als Geheimnis, Abschnitt „KI-Zugriff (MCP)“ in den
  Einstellungen mit URL und kopierbarer Client-Konfiguration.
- **Zuweisungsmodell in Python:** Auflösung und Patches des Geräte-Tabs bekommen
  ein Python-Gegenstück; gemeinsame Fälle prüfen beide Seiten.
- **BREAKING:** keine. Bestehende Konfigurationen ohne `[mcp]` laufen
  unverändert mit Schreiben aus und ohne Token.
- **Nicht enthalten:** Geräte anlegen, Profile, Noten anlernen, Bank-Einstellungen,
  Feedback und LED-Ausgabe, Netzwerk, Backups, Ausschalten; Übernahme der
  Standard-Szenarien; Lernen über MCP; MCP-Resources, Prompts,
  `subscriptions/listen`, OAuth, stdio-Transport.

## Capabilities

### New Capabilities

- `mcp-server`: MCP-Zugang zum Daemon für Mapping und Verdrahtung – Endpunkt,
  Protokollrevisionen, Zugriff, Werkzeuge zum Lesen, Prüfen, Beobachten und
  Speichern, freie MA-Befehle hinter eigenem Schalter, Geheimnis- und
  Protokollregeln.

### Modified Capabilities

- `runtime-config`: neuer Abschnitt `[mcp]` (`write`, `allow_commands`,
  `token`), Hot-Reload.
- `config-catalog`: Felder `mcp.write` und `mcp.allow_commands`; Token gehört
  zu den Geheimnissen und zur Ausnahmeliste.
- `config-ui`: Abschnitt „KI-Zugriff (MCP)“; Token nur schreiben, nie lesen
  (`token_set`).

## Impact

- **Backend:** neues Paket `ma2pi/mcp/` (Protokoll, Werkzeuge, Beobachten,
  Zuweisungsmodell), Route in `ma2pi/web/routes/`, Parser und Katalog für
  `[mcp]`, Redaktion des Tokens wie bei der PIN.
- **Frontend:** Abschnitt in den Einstellungen (`AdvancedPage`), Client-Snippet;
  gemeinsame Belegungsfälle als Fixture, die `assignment.test.ts` mitprüft.
- **API/Doku:** `docs/mcp.md`, Ergänzungen in `docs/api.md`,
  `docs/configuration.md`, README; ADR-0034.
- **Abhängigkeiten:** keine neuen Python-Pakete; Protokoll von Hand in aiohttp.
  Keine Überschneidung mit `retire-mapping-tab`: Der MCP schreibt dasselbe
  Zuweisungsmodell, die Oberfläche bleibt unberührt.
- **Tests:** Protokoll, Token, Werkzeuge, beide Schalter, Belegungsfälle gegen
  TypeScript, Beobachten mit Uhr, Vorlagen gegen Fixture; Abnahme mit Cursor
  gegen `--dry-run` und Pi.
- **Rollback:** Ältere Programmversionen lehnen `[mcp]` ab; zurück geht es mit
  einem Backup oder nach Entfernen von `[mcp]` (wie schon bei `[graphs]`).
