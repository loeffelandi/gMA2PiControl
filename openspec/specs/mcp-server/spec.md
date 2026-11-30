# mcp-server Specification

## Purpose

Beschreibt den MCP-Zugang zum Daemon mit den beiden Schwerpunkten Verdrahtung
und Mapping: Endpunkt, Protokollrevisionen, Zugriff, Werkzeuge zum Lesen,
Prüfen, Beobachten und Speichern von Signal-Graphen und Control-Belegungen
sowie Regeln für freie MA-Befehle, Geheimnisse und Protokoll.


## Requirements

### Requirement: MCP-Endpunkt

Der Daemon SHALL unter `POST /mcp` auf demselben Bind und Port wie die
Oberfläche JSON-RPC-Nachrichten des Model Context Protocol annehmen. Eine
Anfrage ohne `Content-Type: application/json` MUST mit `415` abgelehnt werden.
Eine Benachrichtigung (Nachricht ohne `id`) MUST mit `202 Accepted` ohne Körper
beantwortet werden. GET und DELETE auf `/mcp` MUST mit `405 Method Not Allowed`
antworten. Ein Fehler in einem Werkzeug MUST weder den Daemon noch den
Eingabepfad stören.

#### Scenario: POST mit gültiger Anfrage

- **WHEN** ein Client eine gültige JSON-RPC-Anfrage an `POST /mcp` sendet
- **THEN** antwortet der Daemon mit `Content-Type: application/json` und einem JSON-RPC-Ergebnis oder -Fehler

#### Scenario: Falscher Content-Type

- **WHEN** ein Client `POST /mcp` mit `Content-Type: text/plain` sendet
- **THEN** antwortet der Daemon mit Status `415` und führt nichts aus

#### Scenario: Benachrichtigung

- **WHEN** ein Client `notifications/initialized` sendet
- **THEN** antwortet der Daemon mit Status `202` ohne Körper

#### Scenario: GET und DELETE

- **WHEN** ein Client `GET /mcp` oder `DELETE /mcp` aufruft
- **THEN** antwortet der Daemon mit Status `405`

#### Scenario: Werkzeugfehler isoliert

- **WHEN** ein Werkzeug eine Ausnahme wirft
- **THEN** erhält der Client ein Werkzeugergebnis mit `isError: true` und einer Meldung ohne Traceback, und der Eingabepfad läuft weiter

### Requirement: Fehler als Werkzeugergebnis

Ablehnungen eines Werkzeugs SHALL als Werkzeugergebnis mit `isError: true` und
einer verständlichen Meldung zurückkommen, damit der Agent sie lesen und darauf
reagieren kann. Dazu gehören ungültige Argumente, Validierungsfehler,
ausgeschaltete Schalter, veraltete Generation, laufendes Apply und unbekannte
Graphen, Geräte oder Controls. JSON-RPC-Fehler MUST Protokollfehlern
vorbehalten bleiben, etwa einem unbekannten Werkzeugnamen (`-32602`) oder einer
unbekannten Methode.

#### Scenario: Validierungsfehler

- **WHEN** `wiring_save_graph` einen ungültigen Graphen erhält
- **THEN** ist die Antwort ein Ergebnis mit `isError: true`, das den Feldpfad nennt, und kein JSON-RPC-Fehler

#### Scenario: Unbekanntes Werkzeug

- **WHEN** `tools/call` einen Namen nennt, den `tools/list` nicht enthält
- **THEN** antwortet der Server mit JSON-RPC-Fehlercode `-32602`

#### Scenario: Apply läuft

- **WHEN** ein Schreibwerkzeug aufgerufen wird, während ein anderes Apply läuft
- **THEN** ist die Antwort ein Ergebnis mit `isError: true`, das zum erneuten Versuch rät, und die Konfiguration bleibt unverändert

### Requirement: Protokollrevisionen

Der Endpunkt SHALL die Revision `2026-07-28` (zustandslos, `server/discover`)
und die älteren Revisionen `2025-03-26` bis `2025-11-25` (`initialize` ohne
Session-ID, `ping`) unterstützen. Eine unbekannte Version im Header MUST mit
der Liste der unterstützten Revisionen abgelehnt werden. Antworten der
Revision `2026-07-28` MUST `resultType` tragen; `server/discover` und
`tools/list` MUST zusätzlich `ttlMs` und `cacheScope` tragen. Ein fehlender
Versions-Header gilt als `2025-03-26`.

#### Scenario: Discover

- **WHEN** ein Client der Revision `2026-07-28` `server/discover` aufruft
- **THEN** liefert der Server die unterstützten Versionen, die Capability `tools` und die Server-Identität

#### Scenario: Ältere Revision mit initialize

- **WHEN** ein Client einer Revision `2025-03-26` bis `2025-11-25` `initialize` aufruft
- **THEN** antwortet der Server ohne Session-ID und akzeptiert danach `tools/list` und `tools/call`

#### Scenario: Unbekannte Version

- **WHEN** ein Client eine nicht unterstützte Protokollversion angibt
- **THEN** lehnt der Server mit Status `400` und Fehlercode `-32022` ab und nennt die unterstützten Versionen

#### Scenario: Pflicht-Header der neuen Revision

- **WHEN** ein Client der Revision `2026-07-28` anfragt
- **THEN** trägt jede Anfrage `MCP-Protocol-Version` und `Mcp-Method`, `tools/call` zusätzlich `Mcp-Name`, und die Version steht auch in `params._meta["io.modelcontextprotocol/protocolVersion"]`

#### Scenario: initialize mit unbekannter Version

- **WHEN** ein Client `initialize` mit einer unbekannten Version aufruft
- **THEN** antwortet der Server mit einer unterstützten älteren Revision

#### Scenario: Header passt nicht zum Body

- **WHEN** `Mcp-Method`, `MCP-Protocol-Version` oder bei `tools/call` `Mcp-Name` vom JSON-RPC-Body abweicht oder fehlt
- **THEN** lehnt der Server mit Status `400` und Fehlercode `-32020` ab

#### Scenario: Unbekannte Methode

- **WHEN** ein Client eine unbekannte JSON-RPC-Methode aufruft
- **THEN** antwortet der Server mit Status `404` und JSON-RPC-Fehlercode `-32601`

### Requirement: Zugriffsschutz

Ohne aktive PIN-Sperre SHALL `/mcp` wie die übrige API im LAN erreichbar sein
(ADR-0013). Ist ein MCP-Token gesetzt, MUST jede Anfrage es als
`Authorization: Bearer` mitführen; der Vergleich MUST zeitkonstant sein. Mit
aktiver PIN und ohne gesetztes Token MUST `/mcp` mit `401` antworten. Ein
fremder Origin MUST mit `403` abgelehnt werden. Der Daemon bietet kein OAuth
an: Pfade unter `/.well-known/` MUST mit `404` antworten und nicht mit der
Oberfläche.

#### Scenario: Ohne PIN und ohne Token

- **WHEN** die PIN-Sperre aus ist und kein Token gesetzt ist
- **THEN** akzeptiert `POST /mcp` Anfragen ohne Authentifizierung

#### Scenario: Token gesetzt

- **WHEN** ein Token gesetzt ist und die Anfrage kein gültiges Bearer-Token trägt
- **THEN** antwortet der Daemon mit `401`

#### Scenario: PIN aktiv ohne Token

- **WHEN** die PIN-Sperre aktiv ist und kein MCP-Token gesetzt ist
- **THEN** antwortet `POST /mcp` mit `401`

#### Scenario: Fremder Origin

- **WHEN** die Anfrage einen Origin trägt, der nicht zum Host passt
- **THEN** antwortet der Daemon mit `403`

#### Scenario: Keine OAuth-Metadaten

- **WHEN** ein Client nach einem `401` `GET /.well-known/oauth-protected-resource` aufruft
- **THEN** antwortet der Daemon mit `404` statt mit `index.html`

### Requirement: Werkzeugliste

`tools/list` SHALL immer dieselben Werkzeuge in gleichbleibender Reihenfolge
liefern, unabhängig von den Schaltern. Die Namen tragen ihren Bereich als
Präfix: `ma2pi_` für Gemeinsames, `wiring_` für die Verdrahtung, `mapping_`
für die Belegung, `osc_` für den OSC-Empfänger. Schreibwerkzeuge bleiben in der Liste sichtbar und lehnen
Aufrufe bei ausgeschaltetem Schreiben ab.

#### Scenario: Liste bei write aus

- **WHEN** `mcp.write = false` gilt und der Client `tools/list` aufruft
- **THEN** enthält die Liste auch `wiring_save_graph`, `wiring_activate`, `wiring_delete_graph`, `mapping_assign` und `mapping_clear`

#### Scenario: Reihenfolge stabil

- **WHEN** `tools/list` zweimal hintereinander aufgerufen wird
- **THEN** sind Name und Reihenfolge der Werkzeuge identisch

### Requirement: Status

`ma2pi_status` SHALL die MA-Verbindung, erkannte Geräte, die letzte Aktivität,
die Konfigurationsgeneration und den Stand von `mcp.write` und
`mcp.allow_commands` liefern, ohne Geheimnisse.

#### Scenario: Status abrufen

- **WHEN** ein Agent `ma2pi_status` aufruft
- **THEN** sieht er Verbindungszustand, Gerätenamen, die jüngsten Aktivitätszeilen, Generation und beide Schalter, aber weder Passwort noch PIN noch Token

### Requirement: Controls und Hardkeys

`ma2pi_controls` SHALL Geräte mit Profil, Bänken und Bankgröße sowie ihre
Controls mit Art, Encoder-Kennung, Ports für die Verdrahtung und LED-Noten
liefern. `ma2pi_hardkeys` SHALL die gültigen Hardkey-Namen liefern, die die
Validierung akzeptiert. Beide Bereiche nutzen dieselben Angaben.

#### Scenario: Control mit Ports

- **WHEN** ein Gerät eine Taste `asl_click_1` hat
- **THEN** nennt `ma2pi_controls` die Art `button` und die Ports `held`, `pressed`, `released`

#### Scenario: Gerät mit Bänken

- **WHEN** ein Gerät Software-Bänke mit Bankgröße 5 hat
- **THEN** nennt `ma2pi_controls` die Bänke und die Bankgröße, die der Bank-Offset der Executoren nutzt

#### Scenario: Unbekannter Hardkey

- **WHEN** ein Agent einen Namen prüft, der weder Keyname noch Alias ist
- **THEN** ist er in `ma2pi_hardkeys` nicht enthalten und die Validierung lehnt ihn ab

### Requirement: Überblick und Knotenkatalog

`wiring_overview` SHALL Regeln in Kurzform, alle Graphen mit Zustand und
Fehler, die Kennung des aktiven Graphen und die Konfigurationsgeneration liefern.
`wiring_node_types` SHALL dieselben Typbeschreibungen liefern, die Validierung
und Laufzeit nutzen; ohne Argument eine Kurzliste, mit `types` die vollen
Parameter und Anschlussregeln der genannten Typen.

#### Scenario: Überblick

- **WHEN** ein Agent `wiring_overview` aufruft
- **THEN** sieht er je Graph Kennung, Titel, `active`, `fault`, dazu die Kennung des aktiven Graphen und die Generation

#### Scenario: Standard-Graph in der Liste

- **WHEN** ein Agent `wiring_overview` aufruft
- **THEN** steht `standard` als schreibgeschützte Zeile in der Graph-Liste, mit `active` gemäß `graph.active`

#### Scenario: Kurzliste der Typen

- **WHEN** `wiring_node_types` ohne `types` aufgerufen wird
- **THEN** enthält die Antwort je Typ Kennung, Kategorie, Art, Label und Hilfe, aber keine vollständigen Parameterlisten

#### Scenario: Volle Typbeschreibung

- **WHEN** `wiring_node_types` mit `types = ["route.switch"]` aufgerufen wird
- **THEN** enthält die Antwort Parameter und Anschlussregeln, die mit dem Knotenkatalog der API übereinstimmen

### Requirement: Beispiele

`wiring_examples` SHALL die Editor-Vorlagen als fertige Graphen liefern, mit
den Controls und Geräten, die jede Vorlage voraussetzt. Die Vorlagen MUST im
Python-Paket liegen, weil die Quellen der Oberfläche nicht auf den Pi
installiert werden; ein Test MUST scheitern, wenn sie von der Fixture der
Oberfläche abweichen.

#### Scenario: Vorlage abrufen

- **WHEN** ein Agent `wiring_examples` aufruft
- **THEN** erhält er unter anderem „Zweitbelegung per Ebenen-Taste“ mit Knoten, Leitungen und den vorausgesetzten Controls

#### Scenario: Vorlage ist gültig

- **WHEN** eine gelieferte Vorlage gegen eine Konfiguration geprüft wird, die ihre vorausgesetzten Controls und Geräte enthält
- **THEN** akzeptiert die Validierung den Graphen

#### Scenario: Abweichung von der Fixture

- **WHEN** eine Vorlage im Editor geändert wird, ohne die Kopie im Paket nachzuziehen
- **THEN** scheitert ein Test

### Requirement: Graph lesen

`wiring_get_graph` SHALL einen gespeicherten Graphen oder den Standard-Graphen
(`standard`) mit aufgelösten Anschlüssen je Knoten und der aktuellen Generation
liefern. Ein unbekannter Graph MUST abgelehnt werden.

#### Scenario: Gespeicherten Graphen lesen

- **WHEN** der Graph `layers` existiert und `wiring_get_graph` mit dieser Kennung aufgerufen wird
- **THEN** enthält die Antwort Titel, `active`, Knoten mit Typ und Parametern, Leitungen, aufgelöste Ports und die Generation

#### Scenario: Standard-Graph

- **WHEN** `wiring_get_graph` mit `graph = "standard"` aufgerufen wird
- **THEN** liefert es denselben Graphen wie `GET /api/graph/standard`, schreibgeschützt

#### Scenario: Unbekannter Graph

- **WHEN** die Kennung nicht geladen ist
- **THEN** lehnt das Werkzeug mit einer verständlichen Fehlermeldung ab

### Requirement: Entwurf prüfen

`wiring_validate` SHALL einen Graph-Entwurf gegen die aktive Konfiguration
prüfen, ohne zu schreiben. Bei Fehler MUST der erste Fehler mit Feldpfad
genannt werden; bei Erfolg MAY Hinweise auf offene optionale Anschlüsse
erscheinen.

#### Scenario: Typfremde Leitung

- **WHEN** der Entwurf einen `pulse`-Ausgang an einen `bool`-Eingang legt
- **THEN** liefert `wiring_validate` ungültig und nennt den Leitungspfad

#### Scenario: Gültiger Entwurf

- **WHEN** der Entwurf denselben Regeln genügt wie `PUT /api/config`
- **THEN** liefert `wiring_validate` gültig und schreibt nichts

#### Scenario: Offener Pflichtanschluss

- **WHEN** ein Pflichteingang nicht verdrahtet ist
- **THEN** nennt die Antwort den Knoten und den Eingang

### Requirement: Live beobachten

`wiring_observe` SHALL den Live-Stand eines Graphen liefern und optional für
ein Fenster von 0 bis 10 Sekunden Impulse und Drehschritte sammeln. Die
Live-Ansicht des Editors MUST dadurch keine Ereignisse verlieren. Beobachtbar
sind nur Graphen, die in der Laufzeit aktiv sind; für einen inaktiven
oder fehlerhaften Graphen MUST das Werkzeug den Grund nennen statt eines leeren Stands
und auf `wiring_activate` verweisen.

#### Scenario: Sofortiger Stand

- **WHEN** `wiring_observe` mit Fenster `0` aufgerufen wird
- **THEN** enthält die Antwort die aktuellen Knotenausgänge und Status-Signale

#### Scenario: Fenster mit Impulsen

- **WHEN** das Fenster 2 Sekunden beträgt und in dieser Zeit eine Taste gedrückt wird
- **THEN** enthält die Antwort die Impulse unter den Ereignissen

#### Scenario: Editor bleibt unberührt

- **WHEN** parallel eine Live-Ansicht im Editor einen Graphen beobachtet
- **THEN** erhält sie weiterhin `graph_signals` mit denselben Änderungen

#### Scenario: Graph nicht aktiv

- **WHEN** `wiring_observe` für einen inaktiven Graphen aufgerufen wird
- **THEN** ist die Antwort ein Ergebnis mit `isError: true`, das den Graphen als nicht aktiv nennt und auf `wiring_activate` verweist

### Requirement: Belegung lesen

`mapping_get` SHALL für ein Gerät und eine Bank die effektive Belegung jedes
Controls liefern, optional auf ein Control beschränkt. Je Control MUST die
Antwort Aktion und Ziel, die Herkunft (expliziter Bank-Eintrag, expliziter
globaler Eintrag, geerbt, geerbt mit Bank-Offset oder Default), den Offset und
einen Konflikt zwischen Ebenen nennen. Die Auflösung MUST dieselbe sein wie im
Geräte-Tab.

#### Scenario: Geerbter Executor mit Bank-Offset

- **WHEN** global Executor 1 auf Page 1 gemappt ist und `mapping_get` für Bank 2 eines Geräts mit Bankgröße 5 aufgerufen wird
- **THEN** nennt die Antwort Executor 6 mit Herkunft „geerbt mit Bank-Offset“ und Offset 5

#### Scenario: Expliziter Bank-Eintrag

- **WHEN** für Bank 2 ein eigener Hardkey gespeichert ist
- **THEN** nennt die Antwort diesen Hardkey mit Herkunft „expliziter Bank-Eintrag“

#### Scenario: Unbelegtes Control

- **WHEN** ein Control weder global noch in der Bank belegt ist
- **THEN** nennt die Antwort die Aktion `none` mit Herkunft „Default“

#### Scenario: Gleiche Auflösung wie die Oberfläche

- **WHEN** die gemeinsamen Belegungsfälle der Oberfläche gegen `mapping_get` geprüft werden
- **THEN** stimmen Aktion, Ziel, Herkunft, Offset und Konflikt in jedem Fall überein

### Requirement: Belegung prüfen

`mapping_validate` SHALL eine Belegung mit denselben Argumenten wie
`mapping_assign` prüfen, ohne zu schreiben. Die Antwort MUST nennen, ob die
Konfiguration danach gültig ist, die effektive Belegung danach, welche
bisherige Belegung ersetzt würde und welche Bänke die Änderung mit eigenem
Eintrag verdecken. `mapping_validate` MUST auch bei `mcp.write = false`
funktionieren.

#### Scenario: Vorschau einer Executor-Belegung

- **WHEN** `mapping_validate` eine Taste global auf Executor 5, Page 1, Button 1 legen soll
- **THEN** nennt die Antwort die neue Belegung, die ersetzte Belegung und schreibt nichts

#### Scenario: Verdeckt durch Bank-Eintrag

- **WHEN** eine globale Belegung geprüft wird und Bank 3 für dieses Control einen eigenen Eintrag hat
- **THEN** nennt die Antwort Bank 3 als verdeckend

#### Scenario: Ungültige Belegung

- **WHEN** ein Encoder-Ziel für ein Control geprüft wird, das kein Attribut-Encoder ist
- **THEN** ist die Antwort ein Ergebnis mit `isError: true`, das das Feld nennt

### Requirement: Belegung setzen und entfernen

`mapping_assign` SHALL einem Control in einem Scope (`global` oder Gerät plus
Bank) jede Aktion des Geräte-Tabs zuweisen: Hardkey, Command, Screen-Modus,
Screen-Auswahl, Encoder-Klick, Executor-Ziel, Encoder-Ziel oder Modifier.
`mapping_clear` SHALL den expliziten Eintrag eines Controls in einem Scope
entfernen. Beide MUST dieselben Merge-Patches erzeugen wie der Geräte-Tab.

#### Scenario: Hardkey global

- **WHEN** `mapping_assign` die Taste `fix` global auf den Hardkey `GO` legt
- **THEN** enthält die Konfiguration unter `mapping.keys.fix` nur den Hardkey `GO` und kein anderes Aktionsfeld

#### Scenario: Nur diese Bank

- **WHEN** `mapping_assign` eine Taste mit Scope Gerät plus Bank 2 belegt
- **THEN** entsteht ein Eintrag unter `mapping.device_banks.<gerät>.2` und die globale Belegung bleibt unverändert

#### Scenario: Executor-Ziel

- **WHEN** `mapping_assign` einen Fader auf Executor 3, Page `current`, als Fader mit Beschleunigung legt
- **THEN** enthält `mapping.playbacks.<control>` Page, Executor, Art `fader` und `accelerated = true`

#### Scenario: Aktion wechseln

- **WHEN** eine Taste mit Executor-Ziel per `mapping_assign` auf einen Hardkey umgestellt wird
- **THEN** enthält die Konfiguration für dieses Control in diesem Scope nur noch den Hardkey; die ungenutzten Felder stehen im Patch auf `null`

#### Scenario: Encoder-Liste

- **WHEN** `mapping_assign` einem Attribut-Encoder einen anderen Slot gibt
- **THEN** ersetzt der Patch `mapping.encoders` als Ganzes, und die Einträge der anderen Encoder bleiben erhalten

#### Scenario: Bank-Eintrag entfernen

- **WHEN** `mapping_clear` einen expliziten Bank-Eintrag entfernt und ein globales Ziel existiert
- **THEN** liefert `mapping_get` für diese Bank wieder das geerbte globale Ziel

#### Scenario: Gleicher Patch wie die Oberfläche

- **WHEN** die gemeinsamen Belegungsfälle der Oberfläche gegen `mapping_assign` und `mapping_clear` geprüft werden
- **THEN** erzeugen beide in jedem Fall denselben Merge-Patch

#### Scenario: Nichts zu entfernen

- **WHEN** `mapping_clear` ein Control ohne eigenen Eintrag im gewählten Scope entfernen soll
- **THEN** schreibt das Werkzeug nichts, die Generation bleibt, und die Antwort sagt, dass es nichts zu entfernen gab

### Requirement: Schreibschalter

`wiring_save_graph`, `wiring_activate`, `wiring_delete_graph`,
`mapping_assign` und `mapping_clear` SHALL bei `mcp.write = false` abgelehnt
werden und die Einstellung nennen. Bei `mcp.write = true` MUST derselbe
Apply-Pfad wie bei `PUT /api/config` greifen.

#### Scenario: Speichern bei write aus

- **WHEN** `mcp.write = false` gilt und `wiring_save_graph` oder `mapping_assign` aufgerufen wird
- **THEN** lehnt das Werkzeug ab und nennt `mcp.write`

#### Scenario: Speichern bei write an

- **WHEN** `mcp.write = true` gilt und eine gültige Belegung mit passender Generation gespeichert wird
- **THEN** steht sie in der aktiven Konfiguration und die Generation steigt

### Requirement: Freie MA-Befehle

Eine frei geschriebene Befehlszeile an die grandMA2 (Aktion Command einer
Taste, Knoten `ma.command` im Graphen) SHALL über MCP nur mit
`mcp.allow_commands = true` neu gesetzt oder geändert werden können. Sonst MUST
das Schreibwerkzeug ablehnen; unveränderte Befehle und das Entfernen bleiben
erlaubt. Prüfwerkzeuge MUST den Fall melden, ohne abzulehnen.

#### Scenario: Command ohne Schalter

- **WHEN** `mcp.allow_commands = false` gilt und `mapping_assign` einer Taste den Befehl `Go Exec 1.1` geben soll
- **THEN** lehnt das Werkzeug ab, nennt `mcp.allow_commands` und die Konfiguration bleibt unverändert

#### Scenario: Command mit Schalter

- **WHEN** `mcp.write = true` und `mcp.allow_commands = true` gelten und `mapping_assign` einer Taste den Befehl `Go Exec 1.1` gibt
- **THEN** steht der Befehl unter `mapping.keys.<control>.command`

#### Scenario: Graph mit neuem Befehl

- **WHEN** `mcp.allow_commands = false` gilt und `wiring_save_graph` einen Knoten `ma.command` anlegt oder seinen Befehl ändert
- **THEN** lehnt das Werkzeug ab und nennt den Knoten und `mcp.allow_commands`

#### Scenario: Bestehender Befehl bleibt

- **WHEN** `mcp.allow_commands = false` gilt und ein Graph gespeichert wird, dessen vorhandener `ma.command`-Knoten unverändert bleibt
- **THEN** speichert das Werkzeug den Graphen

#### Scenario: Prüfen meldet Befehl

- **WHEN** `mcp.allow_commands = false` gilt und `mapping_validate` einen Command prüft
- **THEN** ist die Belegung gültig und die Antwort weist darauf hin, dass Speichern `mcp.allow_commands` braucht

### Requirement: Schreibgrenze

Schreibwerkzeuge SHALL ausschließlich `graphs.<id>`, `graph.active`, die
Belegung von Controls (`keys`, `playbacks`, `modifiers`, `encoders` und
`screen_encoders` unter `mapping`) und den OSC-Empfänger (`osc.enabled`,
`bind`, `port`, `osc.msc` ohne Befehlszeilen) ändern. Alles andere,
insbesondere Graph `standard`, `[mcp]`, Bank-Einstellungen, Geräte, Profile,
Zugangsdaten und OSC-Befehlszeilen, MUST über MCP unerreichbar sein.

#### Scenario: Standard nicht speicherbar

- **WHEN** `wiring_save_graph` mit der Kennung `standard` aufgerufen wird
- **THEN** lehnt das Werkzeug ab

#### Scenario: Aktiven Graphen nicht löschen

- **WHEN** `wiring_delete_graph` den aktiven Graphen löschen soll
- **THEN** lehnt das Werkzeug ab und nennt, dass zuerst ein anderer Graph mit `wiring_activate` aktiviert werden muss

#### Scenario: Patch nur im erlaubten Bereich

- **WHEN** ein Graph gespeichert oder eine Belegung gesetzt oder entfernt wird
- **THEN** berührt der Patch nur den betreffenden Graphen bzw. die Belegungseinträge des betreffenden Controls

#### Scenario: OSC einrichten

- **WHEN** `osc_setup` mit `mode` `exec_page` und Protokoll `cue` speichert
- **THEN** lauscht der Empfänger und MSC übernimmt Executor.Seite aus der Adresse, ohne Befehlszeilen zu ändern

#### Scenario: Bank-Einstellungen unerreichbar

- **WHEN** ein Agent über MCP Bankgröße oder Software-Bänke eines Geräts ändern will
- **THEN** gibt es dafür kein Werkzeug, und kein Schreibwerkzeug erzeugt einen Patch auf diese Felder

### Requirement: Neue Graphen inaktiv

`wiring_save_graph` SHALL den aktiven Graphen nicht verändern: Ein bestehender
Graph bleibt aktiv oder inaktiv, ein neu angelegter Graph MUST inaktiv
gespeichert werden, auch wenn der Entwurf `enabled` enthält. Aktiviert
wird ein Graph nur mit `wiring_activate`.

#### Scenario: Neuer Graph

- **WHEN** `wiring_save_graph` einen Graphen anlegt, der noch nicht existiert, und der Entwurf `enabled = true` enthält
- **THEN** steht der Graph inaktiv in der Konfiguration und die Antwort nennt `wiring_activate` als nächsten Schritt

#### Scenario: Bestehender Graph

- **WHEN** ein aktiver Graph mit geänderten Leitungen gespeichert wird
- **THEN** bleibt er der aktive Graph

### Requirement: Speichern mit Generation und Positionen

Alle Schreibwerkzeuge MUST `expected_generation` verlangen und bei veraltetem
Stand ablehnen. Vor dem Schreiben MUST ein Backup wie bei jedem Apply
entstehen. Nach Erfolg MUST ein `config`-Ereignis über den Event-Bus gehen.
Jeder Knoten MUST dabei `x` und `y` nach Requirement „Positionen beim
Speichern anordnen“ erhalten. Ein weggelassenes `y` übernimmt den bisher
gespeicherten Wert, damit die erste Spalte ihre Reihenfolge behält.

#### Scenario: Veraltete Generation

- **WHEN** `expected_generation` bei einem Schreibwerkzeug nicht der aktuellen Generation entspricht
- **THEN** lehnt das Werkzeug ab, nennt die aktuelle Generation und ändert nichts

#### Scenario: Erneutes Speichern ordnet neu

- **WHEN** ein vorhandener Knoten ohne neue Position gespeichert wird
- **THEN** erhält er `x` und `y` aus dem Anordnen; sein bisheriges `y` bestimmt nur die Reihenfolge in der ersten Spalte

#### Scenario: Oberfläche lädt neu

- **WHEN** das Speichern gelingt und eine Oberfläche verbunden ist
- **THEN** erhält sie ein `config`-Ereignis mit der neuen Generation

### Requirement: Positionen beim Speichern anordnen

`wiring_save_graph` MUST jeden Knoten mit `x` und `y` speichern, und diese
Koordinaten MUST vom Anordnen-Algorithmus des Editors kommen, auch wenn der
Entwurf eigene `x` und `y` mitgibt. Der Algorithmus legt Spalten nach der Tiefe
der Leitungen, richtet jeden Knoten an den Knoten aus, die ihn speisen, und
setzt `y` auf das Raster 20. Die `y`-Werte des Entwurfs ordnen nur die Knoten
der ersten Spalte.

#### Scenario: Mitgegebene Koordinaten werden angeordnet

- **WHEN** `wiring_save_graph` einen Graphen speichert, dessen Entwurf `x` und `y` enthält
- **THEN** steht an jedem Knoten die Position aus dem Anordnen, nicht die mitgegebene

#### Scenario: Knoten ohne Position wird angeordnet

- **WHEN** `wiring_save_graph` einen Knoten speichert, der weder `x` noch `y` hat und keine gespeicherte Position behält
- **THEN** erhält er `x` und `y` aus der Anordnung (Spalten nach Tiefe, Raster 20), in einer Spalte rechts von den Knoten, die ihn speisen

### Requirement: Geheimnisse und Schreibprotokoll

Antworten und Logs SHALL weder MA2-Passwort noch PIN noch MCP-Token enthalten.
Jeder erfolgreiche Schreibvorgang über MCP MUST im Journal stehen: mit
Werkzeugname und Graph-Kennung bzw. Gerät, Control und Scope, bei einem freien
MA-Befehl zusätzlich mit dem Befehlstext.

#### Scenario: Token nicht in der Antwort

- **WHEN** die Konfiguration gelesen oder ein Werkzeug aufgerufen wird
- **THEN** erscheint das Token in keiner Antwort und keinem Log

#### Scenario: Graph gespeichert

- **WHEN** `wiring_save_graph` einen Graphen erfolgreich speichert
- **THEN** enthält das Journal Werkzeugname und Graph-Kennung

#### Scenario: Befehl gesetzt

- **WHEN** `mapping_assign` einer Taste einen freien MA-Befehl gibt
- **THEN** enthält das Journal Werkzeugname, Gerät, Control, Scope und den Befehlstext

### Requirement: Argument-Schema-Validierung

Werkzeuge MUST Argument-Schlüssel ablehnen, die nicht im deklarierten
`inputSchema` stehen (`additionalProperties: false`). Unbekannte oder falsch
geschriebene Felder MUST als Werkzeugergebnis mit `isError: true` und Nennung
des Schlüssels zurückkommen, statt still ignoriert zu werden.

#### Scenario: Unbekanntes Argument

- **WHEN** `tools/call` ein Argument wie `replace_override_in` (Tippfehler)
  mitgibt, das das Schema nicht kennt
- **THEN** ist die Antwort ein Ergebnis mit `isError: true`, das den unbekannten
  Schlüssel nennt, und die Konfiguration bleibt unverändert

#### Scenario: Bekanntes Argument bleibt gültig

- **WHEN** ein Werkzeug nur deklarierte Argumente erhält
- **THEN** läuft es wie bisher
