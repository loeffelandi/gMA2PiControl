# Spec Delta

## ADDED Requirements

### Requirement: Abschnitt KI-Zugriff MCP

Die Einstellungen SHALL einen Abschnitt „KI-Zugriff (MCP)“ anbieten mit den
Schaltern `mcp.write` und `mcp.allow_commands`, einem Feld zum Setzen oder
Erzeugen eines Tokens, der MCP-URL und einer kopierbaren Client-Konfiguration.
Das Token MUST nur geschrieben werden; gelesen wird ausschließlich
`token_set`. Ohne gesetztes Token und mit aktiver PIN MUST der Abschnitt darauf
hinweisen, dass `/mcp` nicht erreichbar ist, bis ein Token gesetzt ist.

#### Scenario: Schalter speichern

- **WHEN** der Benutzer `mcp.write` einschaltet und speichert
- **THEN** enthält die Konfiguration `mcp.write = true` und die Schreibwerkzeuge akzeptieren Aufrufe

#### Scenario: Befehls-Schalter erklärt

- **WHEN** der Abschnitt geöffnet ist
- **THEN** steht beim Schalter `mcp.allow_commands`, dass die KI damit Tasten und Verdrahtungs-Bausteine mit frei geschriebenen MA-Befehlen belegen darf, und er ist nur bei eingeschaltetem `mcp.write` bedienbar

#### Scenario: Token setzen

- **WHEN** der Benutzer ein Token mit mindestens 16 Zeichen speichert
- **THEN** zeigt die Oberfläche danach `token_set` und nicht das Klartext-Token

#### Scenario: Client-Konfiguration kopieren

- **WHEN** der Abschnitt geöffnet ist
- **THEN** zeigt er die URL `http://<host>:<port>/mcp` und ein Snippet, das ein Client übernehmen kann

#### Scenario: Hinweis bei PIN ohne Token

- **WHEN** die PIN-Sperre aktiv ist und kein Token gesetzt ist
- **THEN** warnt der Abschnitt, dass Agenten `/mcp` erst nach dem Setzen eines Tokens erreichen

### Requirement: MCP-Schalter an einer Stelle

Die Schalter `mcp.write` und `mcp.allow_commands` SHALL nur im Abschnitt
„KI-Zugriff (MCP)“ erscheinen. Der kataloggetriebene Abschnitt „Allgemein“
MUST sie auslassen, wie die PIN-Sperre.

#### Scenario: Schalter nur einmal

- **WHEN** die Seite „Erweitert“ geöffnet ist
- **THEN** erscheinen `mcp.write` und `mcp.allow_commands` je genau einmal, im Abschnitt „KI-Zugriff (MCP)“

## MODIFIED Requirements

### Requirement: Schreibzugriffe und Geheimnisse

Schreibende API-Aufrufe MUST als JSON mit eigenem Anfrage-Header erfolgen; ein
Körper, der kein JSON-Objekt ist, MUST mit `400 invalid_json` abgelehnt werden.
Antworten und Logs — inklusive Python-Dicts, JSON und Exception-Tracebacks —
MUST NOT das MA2-Passwort, dessen Hash, Tokens, PSKs, die PIN oder das
MCP-Token enthalten. `GET /api/config` MUST statt des Tokens `token_set`
liefern.

#### Scenario: Einfacher Formular-POST wird abgelehnt

- **WHEN** ein schreibender Aufruf ohne JSON-Inhalt oder ohne den erwarteten Header eintrifft
- **THEN** wird er mit einem Client-Fehler abgelehnt und die Konfiguration bleibt unverändert

#### Scenario: Körper ist kein Objekt

- **WHEN** `POST /api/learn/start` einen JSON-Array- oder Zeichenketten-Körper
  erhält
- **THEN** antwortet die API mit `400 invalid_json` und startet keine Sitzung

#### Scenario: Geheimnis in Dict oder Traceback wird im Log geschwärzt

- **WHEN** eine Log-Meldung oder ein Traceback `{"password": "geheim"}`,
  `'pin': '1234'` oder `{"token": "…"}` enthält
- **THEN** erscheint im Log anstelle des Klartexts `***`

#### Scenario: Token nur als Kennzeichen

- **WHEN** ein MCP-Token gesetzt ist und `GET /api/config` aufgerufen wird
- **THEN** enthält die Antwort `mcp.token_set = true` und kein Klartext-Token
