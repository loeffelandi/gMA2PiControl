# MCP-Server für KI-Agenten

Der Daemon bietet unter `POST /mcp` einen MCP-Server an (Model Context Protocol,
HTTP ohne Sitzung). Ein Agent wie Cursor kann damit die Verdrahtung (Signal-Graphen)
und die Belegung der Tasten, Fader und Encoder lesen, prüfen und – wenn du es
erlaubst – speichern. Der Server läuft im selben Prozess wie die Weboberfläche, auf
demselben Port (Standard `8080`), und braucht keine zusätzliche Software.

Sicherheitsvoreinstellung: **Lesen und Prüfen geht immer, Speichern ist aus.**

## Verbinden

Cursor (`~/.cursor/mcp.json` oder `.cursor/mcp.json` im Projekt):

```json
{
  "mcpServers": {
    "ma2pi": {
      "url": "http://<pi-adresse>:8080/mcp",
      "headers": { "Authorization": "Bearer <token>" }
    }
  }
}
```

Ohne Token fällt `headers` weg. Die Oberfläche zeigt unter
**Erweitert → KI-Zugriff (MCP)** die URL und ein fertiges Snippet.

Unterstützt sind die Protokollrevisionen `2026-07-28` (zustandslos, `server/discover`)
und `2025-03-26` bis `2025-11-25` (`initialize`, ohne Sitzung). Der Daemon bietet
kein OAuth an: `/.well-known/…` antwortet mit `404`.

Wer den Server von Hand mit `curl` prüft: Bei Revision `2026-07-28` müssen die Header
`MCP-Protocol-Version` und `Mcp-Method` zum Inhalt passen, und die Version steht
zusätzlich in `params._meta["io.modelcontextprotocol/protocolVersion"]`, sonst
antwortet der Server mit `-32020` (Header passt nicht zum Inhalt). Bei den älteren
Revisionen genügt der Header `MCP-Protocol-Version`.

```bash
curl -s -X POST http://<pi-adresse>:8080/mcp \
  -H 'Content-Type: application/json' -H 'Authorization: Bearer <token>' \
  -H 'MCP-Protocol-Version: 2026-07-28' -H 'Mcp-Method: server/discover' \
  -d '{"jsonrpc":"2.0","id":1,"method":"server/discover","params":{"_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28"}}}'
```

## Zugriff und Schalter

| Einstellung | Standard | Wirkung |
|---|---|---|
| `mcp.write` („KI darf speichern“) | aus | Ohne diesen Schalter lehnen alle Schreibwerkzeuge ab. Lesen und Prüfen bleibt möglich. |
| `mcp.allow_commands` („Freie MA-Befehle“) | aus | Erlaubt, einer Taste oder einem Graph-Knoten `ma.command` eine frei getippte Befehlszeile an die grandMA2 zu geben. Bestehende Befehle bleiben unverändert erlaubt; neue oder geänderte brauchen den Schalter. |
| `mcp.token` | leer | Leer oder mindestens 16 Zeichen. Gesetzt: jede Anfrage braucht `Authorization: Bearer <token>`. Das Token wird nie zurückgegeben (`mcp.token_set` zeigt nur, ob eins gesetzt ist). |

```toml
[mcp]
write = false
allow_commands = false
token = ""
```

Zugriffsschutz:

* Ohne PIN und ohne Token ist `/mcp` wie die übrige API im LAN offen.
* Ist ein Token gesetzt, braucht jede Anfrage es (zeitkonstant geprüft, sonst `401`).
* Ist die PIN der Weboberfläche aktiv und **kein** Token gesetzt, antwortet `/mcp`
  mit `401`. Mit PIN **und** Token bleibt der Agent auf MCP beschränkt.
* Ein fremder `Origin` wird mit `403` abgelehnt.

### Schreibgrenze

Schreibwerkzeuge ändern ausschließlich `graphs.<id>`, `graph.active`, die
Belegung von Controls (`keys`, `playbacks`, `modifiers`, `encoders`,
`screen_encoders` unter `mapping`, global und je Bank) und den OSC-Empfänger
(`osc.enabled`, `bind`, `port` und `osc.msc` ohne Befehlszeilen). Das
Speichern des Graphen `standard`, `[mcp]`, Bank-Einstellungen, Geräte,
Profile, Zugangsdaten und OSC-Befehlszeilen sind über MCP nicht erreichbar.
Die Grenze gilt nur für MCP; die übrige API schützt die PIN.

Jedes Speichern nutzt denselben Pfad wie `PUT /api/config`: Prüfung, Backup,
`expected_generation`, `config`-Ereignis an verbundene Oberflächen. Jeder Schreibvorgang
steht im Journal (`ma2pi.mcp`), freie Befehle samt Text; nie das Token.

## Werkzeuge

`tools/list` liefert immer dieselben 18 Werkzeuge in derselben Reihenfolge, unabhängig
von den Schaltern. Schreibwerkzeuge bleiben sichtbar und lehnen bei `mcp.write = false` ab.

### Gemeinsames (`ma2pi_`)

| Werkzeug | Zweck |
|---|---|
| `ma2pi_status` | Verbindung zur grandMA2, erkannte Geräte, letzte Aktivität, Generation, Stand beider Schalter. |
| `ma2pi_controls` | Geräte mit Profil, Bänken und Bankgröße; Controls mit Art, Encoder-Kennung, Ports und LED-Noten. |
| `ma2pi_hardkeys` | Gültige Hardkey-Namen und Aliase. |

### Belegung (`mapping_`)

| Werkzeug | Zweck |
|---|---|
| `mapping_get` | Effektive Belegung je Control für ein Gerät und eine Bank: Aktion, Ziel, Herkunft, Bank-Offset, Konflikt. Dieselbe Auflösung wie im Geräte-Tab. |
| `mapping_validate` | Prüft eine Belegung ohne zu schreiben: vorher, nachher, ersetzter Eintrag, verdeckende Bänke, Patch. |
| `mapping_assign` | Setzt eine Belegung (global oder eine Bank). Schreibt. |
| `mapping_clear` | Entfernt den eigenen Eintrag eines Controls in einem Scope. Schreibt. |

Argumente von `mapping_assign` und `mapping_validate`: `device`, `control`, `scope`
(`global` oder `bank`, dann `bank` ab 1) und `action` mit den passenden Feldern:

| `action` | Felder |
|---|---|
| `hardkey` | `hardkey` |
| `command` | `command` (braucht `mcp.allow_commands`) |
| `screen_mode` | – |
| `screen` | `screen` |
| `encoder_press` | `encoder_press` (1–4) |
| `executor` | `page` (ab 1 oder `"current"`), `executor`, `target` (`button`/`fader`), `button`, `accelerated`, `transport` |
| `encoder` | `slot` oder `attribute`, `screen_encoder` |
| `modifier` | `hardkey` oder `local`; nur global |

### OSC (`osc_`)

| Werkzeug | Zweck |
|---|---|
| `osc_get` | Lausch-Port und MSC-Übersetzung (an/aus, Host, Port, Art, Protokolle) plus Generation. |
| `osc_setup` | Empfänger und MSC setzen. `mode` `cue` oder `exec_page`, `protocols` `qlab` und/oder `cue`. Schreibt. Befehlszeilen bleiben außen vor. |

Der Executor wird so gespeichert, wie angegeben; der Bank-Offset gilt nur für geerbte
globale Ziele. `replace_override_in` (nur global) ersetzt zugleich den eigenen Eintrag
einer Bank, damit die Änderung nicht dahinter verborgen bleibt.

### Verdrahtung (`wiring_`)

| Werkzeug | Zweck |
|---|---|
| `wiring_overview` | Regeln in Kurzform, alle Graphen (auch `standard`) mit `active`/`fault`, Kennung des aktiven Graphen, Generation. |
| `wiring_node_types` | Knotenkatalog, Kurzliste oder mit `types` die Vollform. |
| `wiring_examples` | Editor-Vorlagen als fertige Graphen mit den vorausgesetzten Controls. |
| `wiring_get_graph` | Einen Graphen (oder `standard`) mit aufgelösten Ports und `active` lesen. |
| `wiring_validate` | Entwurf prüfen, Feldpfad bei Fehler, Zusammenfassung der Änderung. |
| `wiring_observe` | Live beobachten: `graph` und `seconds` (0–10). Impulse und Änderungen der Ausgänge. Nur der aktive Graph. |
| `wiring_save_graph` | Entwurf speichern und wie Anordnen ausrichten. Neue Graphen sind inaktiv. Schreibt. Die Fläche sieht danach die Sitzung `MCP1`. |
| `wiring_activate` | Einen Graphen aktivieren (`graph`, `expected_generation`). Schreibt. Die Fläche sieht danach die Sitzung `MCP1`. |
| `wiring_delete_graph` | Graph löschen. Der aktive Graph und `standard` werden abgelehnt. Schreibt. Die Fläche sieht danach die Sitzung `MCP1`. |

Ein Entwurf ist der gewünschte Endzustand eines Graphen (`title`, `nodes`, `wires`);
was fehlt, wird gelöscht. `enabled` im Entwurf wird ignoriert (gehört nicht zum Graphen).

## Typische Abläufe

**Eine Taste belegen**

1. `ma2pi_controls` – Gerät und Control-Namen, `ma2pi_hardkeys` – gültiger Name.
2. `mapping_get` (Gerät, Bank) – was die Taste jetzt tut, dazu `generation`.
3. `mapping_validate` – Vorschau, auch ob eine Bank die Änderung verdeckt.
4. `mapping_assign` mit `expected_generation` (nur bei `mcp.write = true`).
5. `mapping_get` – kontrollieren. Ein Bank-Eintrag lässt sich mit `mapping_clear` wieder entfernen.

**Einen Graphen bauen**

1. `wiring_overview`, `wiring_examples`, `wiring_node_types` – Vorlage und Knotentypen.
2. `wiring_validate` – bis der Entwurf gültig ist.
3. `wiring_save_graph` (legt ihn inaktiv an). Eine Änderung am Standard ist eine Kopie unter neuer Kennung. Vor `wiring_activate` den Benutzer fragen.
4. `wiring_observe` während einer Taste gedrückt wird – kommt das Signal an?

## Fehler

Werkzeugfehler kommen als Ergebnis mit `isError: true` und einer Meldung auf Deutsch,
die den Grund nennt: Schalter (`mcp.write`, `mcp.allow_commands`), veraltete
`expected_generation` (mit der aktuellen Generation), Feldpfad oder Argument.
Ein unbekanntes Werkzeug ist ein JSON-RPC-Fehler `-32602`.
