# Spec Delta

## ADDED Requirements

### Requirement: Abschnitt MCP

Die Konfiguration SHALL den Abschnitt `[mcp]` mit `write` (Bool, Default
`false`), `allow_commands` (Bool, Default `false`) und `token` (leer oder
mindestens 16 Zeichen) akzeptieren. Änderungen an `[mcp]` MUST ohne
Dienstneustart wirken. Ein Token kürzer als 16 Zeichen MUST mit Feldpfad
abgelehnt werden.

#### Scenario: Defaults

- **WHEN** `[mcp]` fehlt
- **THEN** gilt `write = false`, `allow_commands = false` und kein Token; Lesewerkzeuge funktionieren, Schreibwerkzeuge lehnen ab

#### Scenario: Schreiben einschalten

- **WHEN** `mcp.write = true` gesetzt und angewendet wird
- **THEN** akzeptieren die Schreibwerkzeuge gültige Aufrufe ohne Dienstneustart

#### Scenario: Befehle ohne Schreiben

- **WHEN** `mcp.allow_commands = true` und `mcp.write = false` gelten
- **THEN** ist die Konfiguration gültig und Schreibwerkzeuge lehnen weiterhin ab

#### Scenario: Token zu kurz

- **WHEN** `mcp.token` mit weniger als 16 Zeichen gesetzt wird
- **THEN** lehnt die Validierung mit Pfad `mcp.token` ab

#### Scenario: Token leer

- **WHEN** `mcp.token = ""` gesetzt wird
- **THEN** ist die Konfiguration gültig und kein Token verlangt
