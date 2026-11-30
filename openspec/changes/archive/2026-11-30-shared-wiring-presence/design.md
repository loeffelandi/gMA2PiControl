# Design

## Context

Siehe proposal.md. Heute kennt der Daemon Geräte-Presence und einen Ereignisstrom je Browser (`/api/events`), aber keine Schreib-Sitzung. Eingehende WebSocket-Rahmen werden nur verworfen. Graphen liegen in einem gemeinsamen Speicher; jeder Tab hält einen Entwurf im Speicher des Browsers. MCP schreibt über `wiring_save_graph`, `wiring_activate` und `wiring_delete_graph` mit `expected_generation`. Ein sauberer Tab lädt nach einer fremden Generation nach, ein unsauberer behält den Entwurf und warnt, auch wenn nur ein Einstellungsentwurf offen ist.

## Goals / Non-Goals

**Goals:**

- Sitzungen für Tabs und MCP-Schreibvorgänge auf dem bestehenden Ereignisstrom.
- Überlappung aus dem Entwurf-Patch und dem fremden Patch erkennen und nur dann fragen.
- Die Fläche nach einer sauberen Übernahme auf den Graphen rücken, solange kein Filter aktiv ist.

**Non-Goals:**

- Cursor, die einer Ziehbewegung folgen.
- Konten, CRDT oder das Ersetzen von `expected_generation`.
- Presence der MIDI- und HID-Geräte ändern.

## Decisions

### Sitzung über HTTP, nicht über WebSocket-Rahmen

Der Tab sendet einen Herzschlag `POST /api/wiring/presence` mit Sitzungskennung, Anzeigename, Graph und optional dem zuletzt angefassten Knoten oder der Leitung. Der Daemon hält die Sitzungen im Speicher, vergibt die Farbe und veröffentlicht höchstens einmal pro Sekunde `{ "type": "presence", "data": { "sessions": [...] } }` auf dem bestehenden Bus. Abmelden ist ein Herzschlag mit leerem Graphen; ohne Herzschlag fällt die Sitzung nach 15 Sekunden weg.

Die WebSocket-Verbindung bleibt lesend. Eingehende Rahmen weiter zu interpretieren würde den Bus und die PIN-Regeln der Schreibpfade vermischen.

Der Herzschlag eines Tabs hängt nur am offenen Graphen. Auswahl und Anzeigename gehen als eigener Aufruf über dieselbe Sitzung und schicken keinen leeren Graphen. Die Aufrufe eines Tabs laufen nacheinander: der nächste wartet auf den vorherigen, ein Fehlschlag wird geschluckt und hält die Kette nicht an. Der Wechsel des Graphen stellt das Abmelden vor die Anmeldung des neuen Graphen. Ein fehlgeschlagener Herzschlag zeigt keinen Toast.

Alternative: Presence als WebSocket-Nachricht vom Browser. Verworfen, weil der Strom heute kein Client-Protokoll hat und Schreibregeln am HTTP hängen. Alternative: eine laufende Nummer je Herzschlag, damit ein verspätetes Abmelden verfällt. Verworfen, weil die Kette die Reihenfolge schon festlegt.

### Name und Kennung liegen im Browser

Die Kennung liegt in `sessionStorage`, der Anzeigename in `localStorage`. Der Name ist in der Verdrahtung änderbar und fällt auf eine kurze Vorgabe zurück. Die Farbe wählt der Daemon und bleibt für dieselbe Kennung stabil, solange die Sitzung lebt. Zwei gleichzeitige Sitzungen teilen sich keine Farbe; nach dem Abgang darf die Farbe neu vergeben werden.

### MCP ist eine kurze Sitzung je Schreibvorgang

`wiring_save_graph`, `wiring_activate` und `wiring_delete_graph` melden eine Sitzung mit dem Namen „MCP“ und dem Werkzeug. Die Markierung bleibt der letzte geänderte Knoten, sonst die letzte geänderte Leitung. Zusätzlich führt die Sitzung alle Knoten und Leitungen dieses Schreibvorgangs in `written`. Ein Browser-Herzschlag setzt `written` auf das gerade angefasste Stück, sonst auf eine leere Liste. Die Sitzung hält 15 Sekunden und verschwindet ohne weiteren Schreibvorgang. Das Token bleibt auf dem bestehenden Prüfpfad und steht nicht in der Sitzung. Die Kennung `mcp` ist für den Daemon reserviert.

Alternative: ein langlebiger MCP-Herzschlag über die Verbindung des Agenten. Verworfen, weil der MCP-Endpunkt zustandslos ist und der Schreibvorgang der einzige Moment ist, in dem der Agent den Graphen anfasst.

### Überlappung ist der Schnitt der beiden Patches

Der Entwurf merkt sich den Stand, auf dem er beruht. Nach dem Nachladen vergleicht die Fläche die vom Entwurf geänderten Knoten und Leitungen mit denen, die sich im gespeicherten Graphen geändert haben. Position zählt als Änderung des Knotens, aber nur im Entwurf: Ziehen und Anordnen unter einem Filter schreiben keine Position. Der Schnitt ist leer: der Entwurf wird auf den neuen Stand gesetzt, die eigenen Abweichungen bleiben, keine Frage. Der Schnitt ist nicht leer: eine Meldung je Graph, Schlüssel `wiring-overlap:<graphId>`, mit „Entwurf behalten“ und „Fläche übernehmen“. Bis zur Antwort bleibt der Entwurf dieses Graphen. Die Meldung nennt jede fremde Sitzung, deren `touch` oder `written` ein überlappendes Stück dieses Graphen enthält, und sie nennt das Stück. Eine Sitzung, die den Graphen nur offen hat, bleibt ungenannt. Die Antwort ändert nur diesen Graphen. Verwirft der Nutzer den Entwurf, schließt die Meldung dieses Graphen und die Fläche zeigt den gespeicherten Stand.

Der Reload der Fläche liest die Konfiguration neu. Ist der Entwurf dieses Graphen sauber, übernimmt und rückt die Ansicht. Ist er unsauber, stellt er dieselbe Frage, ohne auf eine Überlappung zu warten, weil der Nutzer den gespeicherten Stand ausdrücklich holt. Entwürfe anderer Graphen bleiben.

Ein offener Einstellungsentwurf löst weder die Frage noch die Warnung für die Fläche aus.

### Ein abgerissenes Speichern prüft den Patch

Bleibt die Antwort eines Schreibens aus, liest der Speicher die Konfiguration neu. Das Speichern gilt als gelungen, wenn der gesendete Merge-Patch auf dem nachgelesenen Stand nichts mehr ändert. Eine höhere Generation allein reicht nicht: ein fremdes Schreiben in derselben Lücke lässt „Speichern fehlgeschlagen“ stehen und den Entwurf ungespeichert. Schlägt das Nachlesen fehl, bleibt dieselbe Meldung. Der Pfad gilt für jedes Speichern über denselben Speicher, auch für Einstellungen.

### Ansicht rücken ist `fit` der Fläche

Nach einer sauberen Übernahme und nach „Fläche übernehmen“ rückt die vorhandene Einpassen-Funktion die Ansicht auf alle Knoten, wenn kein Filter aktiv ist. Ein stilles Nachladen, das die Knoten weit vom bisherigen Ausschnitt ablegt, sieht sonst aus wie eine leere Fläche.

Ist ein Geräte- oder Funktionsfilter aktiv, bleibt er. Die Blockanordnung und der Ausschnitt bleiben beim stillen Nachladen; ein Knoten außerhalb des Filters wird nicht eingeblendet und zieht den Ausschnitt nicht mit. Der Reload der Fläche rückt nur auf die sichtbaren Blöcke.

## Risks / Trade-offs

- [Herzschläge von mehreren Tabs] → Ein Sammelereignis pro Sekunde, dieselbe Obergrenze der Warteschlange wie heute. Ein langsamer Client wird weiter getrennt und holt den Stand neu.
- [Zwei Personen speichern dasselbe] → Die zweite Speicherung bleibt `expected_generation` und schlägt fehl. Presence zeigt nur, wer da ist; sie führt die Schreibvorgänge nicht zusammen.
- [MCP-Sitzung ist kurz] → Wer den Tab erst nach dem Schreibvorgang öffnet, sieht die Sitzung nicht mehr. Der gespeicherte Graph ist dann der Nachweis, nicht die Presence.
- [Farbe geht aus] → Mehr gleichzeitige Sitzungen als Paletteneinträge bekommen eine wiederholte Farbe erst, nachdem jede Farbe einmal vergeben wurde. Die Kennung bleibt eindeutig.

## Migration Plan

Keine gespeicherten Daten. Alte Tabs ignorieren das unbekannte Ereignis `presence`. Rollback ist das Entfernen von Herzschlag, Sitzungsliste und der Frage; das bisherige Nachladen bleibt lauffähig.

## Open Questions

Keine. Ein nachziehender Cursor während des Ziehens bleibt außerhalb dieser Änderung.
