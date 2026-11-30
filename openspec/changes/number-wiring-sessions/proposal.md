# Proposal

## Why

Die Verdrahtung verlangt einen Anzeigenamen, obwohl niemand sich anmelden soll. Das Feld steht immer da, auch wenn man allein auf dem Graphen ist, und der eingetippte Name sagt nichts darüber, wer sonst noch schreibt. MCP hängt zusätzlich den Werkzeugnamen an die Sitzung.

## What Changes

- **BREAKING** Der Daemon vergibt den Anzeigenamen. Ein Browser ist `User 1`, `User 2`, ein MCP-Schreibvorgang `MCP1`, `MCP2`. Ein mitgeschickter Name wird verworfen. Der Werkzeugname steht nicht mehr in der Sitzung.
- Die Fläche hat kein Namensfeld mehr. Die Liste der Sitzungen dieses Graphen, einschließlich der eigenen, erscheint nur, wenn noch eine andere Sitzung denselben Graphen offen hat. Allein bleibt die Leiste leer.
- Die eigene Sitzung wird weiter nicht als fremde Markierung auf Knoten oder Leitungen gezeichnet. Die Frage bei einem überlappenden Entwurf nennt den vergebenen Namen.
- Nummer und Farbe bleiben, solange die Sitzung lebt. Nach dem Abgang darf beides neu vergeben werden.

## Capabilities

### New Capabilities

### Modified Capabilities

- `wiring-presence`: Anzeigenamen kommen vom Daemon (`User N`, `MCPN`). Die Liste auf der Fläche erscheint nur, wenn eine weitere Sitzung denselben Graphen offen hat.

## Impact

- `POST /api/wiring/presence` ignoriert `name`. Der Ereignisstrom `presence` trägt die vergebenen Namen.
- Verdrahtungs-Tab (`GraphWorkspace`): Namensfeld und `localStorage`-Name entfallen.
- MCP-Schreibwerkzeuge melden weiter eine kurze Sitzung, jetzt als `MCP1`.
- `docs/api.md` und `docs/mcp.md` nennen die neuen Namen. Die Frage im Graph-Editor bleibt, sie übernimmt nur den neuen Namen.
