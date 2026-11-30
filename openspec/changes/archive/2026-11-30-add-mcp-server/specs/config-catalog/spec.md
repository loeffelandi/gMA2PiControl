# Spec Delta

## ADDED Requirements

### Requirement: MCP-Schalter im Katalog

Der Katalog SHALL die Felder `mcp.write` und `mcp.allow_commands` in der
Gruppe `mcp` mit Scope `global`, Typ `boolean`, Default `false`, Label und
Hilfe beschreiben. Das MCP-Token MUST NOT im Katalog erscheinen.

#### Scenario: Schalter sichtbar

- **WHEN** `GET /api/config/schema` abgerufen wird
- **THEN** enthält der Katalog genau je einen Eintrag `mcp.write` und `mcp.allow_commands` mit Scope `global`

#### Scenario: Token fehlt im Katalog

- **WHEN** der Katalog gegen die Konfigurationsfelder geprüft wird
- **THEN** ist `mcp.token` nicht enthalten und steht in der Ausnahmeliste der Geheimnisse

## MODIFIED Requirements

### Requirement: Veröffentlichter Konfigurationskatalog

Der Daemon SHALL unter `GET /api/config/schema` einen Katalog aller
editierbaren Konfigurationsfelder ausliefern. Jeder Eintrag MUST Pfad, Gruppe,
Scope (`device`, `mapping` oder `global`), Typ, Default, Label und Hilfe
enthalten. Geheimnisse wie das MA2-Passwort, die PIN oder das MCP-Token MUST
NOT im Katalog erscheinen.

#### Scenario: Katalog abrufen

- **WHEN** die Oberfläche `GET /api/config/schema` aufruft
- **THEN** erhält sie je Feld Pfad, Gruppe, Scope, Typ, Default, Label und Hilfe

#### Scenario: Geheimnis bleibt verborgen

- **WHEN** das MA2-Passwort, die PIN oder das MCP-Token gesetzt ist
- **THEN** enthält die Antwort weder Feld noch Wert

#### Scenario: Neues Feld ist enthalten

- **WHEN** die Konfiguration um ein editierbares Feld erweitert wird
- **THEN** erscheint es genau einmal im Katalog, ohne dass die Oberfläche angepasst wurde
