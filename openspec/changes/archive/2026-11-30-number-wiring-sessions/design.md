# Design

## Context

Siehe proposal.md. Heute schickt der Tab einen Anzeigenamen aus `localStorage` (`ma2pi.presence.name`, Vorgabe `Browser`) und die Fläche bietet ein Feld dafür. Der Daemon speichert diesen Namen und färbt die Sitzung aus `PALETTE`. `announce_mcp` legt eine Sitzung mit der Kennung `mcp` und dem Namen `MCP · <Werkzeug>` an. Die Fläche listet nur fremde Sitzungen desselben Graphen; das Namensfeld steht immer.

## Goals / Non-Goals

**Goals:**

- Dieselbe Nummer auf jedem Tab, vergeben vom Daemon, stabil solange die Sitzung lebt.
- Kein Namensfeld und keine Liste, wenn dieser Tab die einzige Sitzung des Graphen ist.

**Non-Goals:**

- Mehrere gleichzeitige MCP-Verbindungen. Es bleibt eine MCP-Sitzung mit der Kennung `mcp`; die Nummerierung lässt eine zweite zu, legt sie aber nicht an.
- Die Frage bei überlappendem Entwurf umbauen. Sie nennt weiter `session.name`.
- Farben, Ablauf, `written` oder die Markierung fremder Knoten ändern.

## Decisions

### Der Daemon vergibt die Nummer, nicht der Tab

`beat` und `announce_mcp` ignorieren einen mitgeschickten Namen. Eine neue Sitzung bekommt die kleinste freie Nummer ihrer Art. Browser sind `User N` mit Leerzeichen, MCP ist `MCPN` ohne Leerzeichen. Eine bestehende Kennung behält Nummer und Farbe bei jedem weiteren Herzschlag. Nach dem Ablauf der Sitzung ist die Nummer frei, wie die Farbe heute.

Die Art hängt an der Kennung: `mcp` und ein Präfix `mcp` sind MCP, alles andere ist ein Browser. Der bestehende Pfad lehnt Browser-Kennungen mit diesem Präfix weiter ab.

Alternative: der Tab zählt selbst. Verworfen, weil zwei Tabs sich nicht auf `User 1` einigen. Alternative: Nummer je Graph. Verworfen, weil der Name beim Wechsel auf einen belegten Graphen springen würde. Die Nummer gilt über alle Graphen, die Liste filtert weiter nach dem offenen Graphen.

### Die Liste ist die Sitzungen dieses Graphen, aber nur zu zweit

Die Fläche sammelt die Sitzungen des offenen Graphen, die eigene eingeschlossen. Ist außer ihr niemand auf diesem Graphen, rendert sie weder Liste noch Feld. Ab der zweiten Sitzung zeigt sie jeden Namen in seiner Farbe. Die Markierung auf Knoten und Leitungen bleibt auf fremde Sitzungen beschränkt; der eigene Knoten bekommt keinen Ring.

Der Herzschlag schickt weiter Kennung, Graph, `touch` und `written`. `name` darf fehlen oder beliebig sein und wird nicht gespeichert. `presenceName`, `setPresenceName` und der Schlüssel `ma2pi.presence.name` entfallen. Ein liegen gebliebener Schlüssel wird nicht mehr gelesen.

### MCP heißt MCP1

`announce_mcp` setzt den Namen nicht mehr aus dem Werkzeug. Bei der einen Kennung `mcp` ist der Name `MCP1`. `written` und `touch` bleiben. `docs/mcp.md` und das Beispiel in `docs/api.md` nennen `User 1` und `MCP1`.

## Risks / Trade-offs

- [User 1 geht, User 2 bleibt] → Die Nummer wird nicht neu gepackt. Die Liste kann nur `User 2` zeigen. Das entspricht der Farbvergabe und vermeidet springende Namen.
- [Alte Tabs schicken noch einen Namen] → Der Daemon verwirft ihn. Die Liste zeigt `User N`, sobald der Tab den neuen Stand hat.
- [Eine MCP-Sitzung] → Sichtbar ist `MCP1`. `MCP2` entsteht erst, wenn eine zweite MCP-Kennung angemeldet wird. Diese Änderung legt keine zweite an.

## Migration Plan

Kein gespeicherter Stand. Der Schlüssel `ma2pi.presence.name` darf im Browser liegen bleiben. Rollback stellt Feld und den Namen `MCP · <Werkzeug>` wieder her; laufende Sitzungen fallen nach der bestehenden Frist weg.

## Open Questions

Keine.
