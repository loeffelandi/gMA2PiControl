# Design

## Context

Siehe `proposal.md` – Why. Mapping und Verdrahtung haben je eine fertige
Bedienung: den Geräte-Tab mit dem gemeinsamen Zuweisungsmodell (ADR-0025,
ADR-0033) und den Verdrahtungs-Editor mit Laufzeit (ADR-0031). Knotenkatalog,
Validierung, Apply und Live-Stand liegen als Python-Schicht und JSON-API bereit.
Das Zuweisungsmodell dagegen lebt nur in TypeScript
(`web/src/lib/assignment.ts`): Auflösung mit Herkunft, Bank-Offset, Konflikte
und die Merge-Patches. Python kennt nur die Laufzeitauflösung
(`playback_targets.py`, `playback.py`, `mapping.py`), die
`tests/fixtures/assignment_golden.json` gegen die TypeScript-Seite abgleicht.

Randbedingungen: eingebettete Web-UI im Daemon (ADR-0008), LAN mit optionaler
PIN (ADR-0013), keine neuen Abhängigkeiten, Modulgrenze 600 Zeilen
(`tests/test_module_structure.py`), Schreiben nur über `ConfigStore.apply`.

Geklärt vor dem Schreiben:

- Der Editor ordnet Knoten ohne `x`/`y` selbst an (`autoPositions` in
  `web/src/lib/graph/layout.ts`); Speichern ohne Positionen ist zulässig.
- `--dry-run` startet die Weboberfläche (`start_web` in `start_tasks`); die
  Abnahme kann lokal gegen den Daemon laufen.
- Keine Überschneidung mit `wiring-device-filter` (reine Editor-Ansicht) oder
  `retire-mapping-tab` (Geräte-Tab): beide ändern Oberfläche, nicht das
  Zuweisungsmodell oder das TOML-Format. Hardkeys kommen aus `ma2pi.hardkeys`
  (`KEYNAMES`/`ALIASES`, `is_known`).
- `deploy/install.sh` bringt nur `ma2pi/` und `web/dist` auf den Pi; nichts aus
  `web/src` steht zur Laufzeit bereit.

## Goals / Non-Goals

**Goals:**

- MCP-Endpunkt im bestehenden aiohttp-Prozess, nutzbar von Cursor und ähnlichen
  Clients über URL.
- Mapping: Belegung lesen, prüfen, setzen und entfernen mit derselben
  Auflösung und denselben Patches wie der Geräte-Tab.
- Verdrahtung: Katalog, Graphen und Live-Stand aus denselben Quellen wie API
  und Validierung; Graphen prüfen und speichern.
- Schreibschutz als Konfigurationsschalter, freie MA-Befehle hinter einem
  zweiten Schalter; über MCP kann ein Agent sich keine Rechte geben. Gegen
  einen Agenten, der die übrige API direkt aufruft, schützt nur die PIN.

**Non-Goals:**

- Offizielles MCP-SDK oder stdio-Transport in dieser Stufe.
- Resources, Prompts, `subscriptions/listen`, OAuth.
- Geräte, Profile, Anlernen von Noten, Bank-Einstellungen, Feedback,
  Netzwerk, Backups.
- Lernen über MCP („drück jetzt die Taste“); die jüngste Aktivität in
  `ma2pi_status` reicht vorerst, um ein gedrücktes Control zu erkennen.

## Decisions

### 1. Ort: im Daemon als `POST /mcp`

Gewählt: Endpunkt im bestehenden Web-Prozess auf Port 8080, ohne zweiten Dienst.

Alternativen: eigener stdio-Prozess mit offiziellem SDK auf dem Laptop (spricht
JSON-API); beides mit gemeinsamer Werkzeugschicht.

Begründung: kein zweiter Update- und Sicherheitspfad auf dem Pi (ADR-0031 hatte
„externen Dienst“ verworfen); Agent verbindet sich wie die Oberfläche mit dem
Gerät. Abgewogen gegen SDK-Komfort: die Werkzeugmenge ist klein und fest.

### 2. Protokoll von Hand, zwei Revisionen, kein SSE

Gewählt: schlanke JSON-RPC-Schicht in `ma2pi/mcp/protocol.py` ohne aiohttp;
Route liefert immer `application/json`. Unterstützt: `2026-07-28` (zustandslos,
`server/discover`, Pflicht-Header) und `2025-03-26` bis `2025-11-25`
(`initialize` ohne Session-ID, `ping`; `ping` gibt es in `2026-07-28` nicht
mehr). Kein SSE, kein GET-Stream. JSON-RPC-Batches nimmt nur `2025-03-26` an.

Alternative: nur eine Revision; oder volles Streamable-HTTP mit SSE.

Begründung: Cursor und andere Clients sprechen derzeit noch die älteren
Revisionen; die neue ist die Spec-Richtung. SSE und Sessions erhöhen Komplexität
ohne Nutzen für synchrone Werkzeuge. Protokolländerungen pflegen wir selbst –
Risiko, dafür keine Abhängigkeit und volle Kontrolle über den Pi-Fußabdruck.

Fehler: Ablehnungen eines Werkzeugs (Validierung, Schalter, Generation,
`apply_busy`, Unbekanntes) kommen als Ergebnis mit `isError: true`, so wie MCP
es für Ausführungsfehler vorsieht; nur so liest das Modell die Meldung und kann
den Entwurf korrigieren. JSON-RPC-Fehler bleiben Protokollfehlern vorbehalten.
Weil `request_guard` nur unter `/api/` greift, prüft die Route
`Content-Type: application/json` selbst (415).

### 3. Bearer-Token neben Cookie-PIN

Gewählt: optionales `mcp.token` (≥ 16 Zeichen). Ist es gesetzt, verlangt jede
Anfrage `Authorization: Bearer`; verglichen wird zeitkonstant
(`hmac.compare_digest`). Mit aktiver PIN und ohne Token antwortet `/mcp` mit
401 (Cookie-Sessions passen nicht zu MCP-Clients). Ohne PIN und ohne Token
bleibt `/mcp` offen wie die API (ADR-0013). Origin-Prüfung übernimmt der
bestehende `host_origin_guard`.

MCP-Clients suchen nach einem 401 nach OAuth-Metadaten unter `/.well-known/`.
Der SPA-Catch-all würde dort `index.html` mit 200 liefern; deshalb antworten
diese Pfade mit 404, damit der Client sauber bei „Token fehlt“ endet.

Alternative: PIN-Cookie auch für MCP; oder Token immer Pflicht.

Begründung: MCP-Clients haben typischerweise kein Cookie-Login; Token ist der
übliche Header. Im vertrauenswürdigen LAN ohne PIN bleibt der Komfort erhalten;
wer PIN nutzt, muss ein Token setzen.

### 4. Ein Schreibschalter, eine Schreibgrenze

Gewählt: `mcp.write` (Default `false`) gilt für Mapping und Verdrahtung.
Schreibwerkzeuge ändern nur `graphs.<id>` und die Belegungseinträge eines
Controls (`keys`, `playbacks`, `modifiers`, `encoders`, `screen_encoders`,
global und in `device_banks.<gerät>.<bank>`). `[mcp]`, `[graph]`,
Bank-Einstellungen, Geräte, Profile, Feedback, Zugangsdaten und Netzwerk sind
über MCP unerreichbar. `standard` ist nicht speicherbar. Die Grenze wird nach
dem Bau des Patches geprüft: Jeder Pfad außerhalb führt zur Ablehnung, auch
wenn der Patch aus dem eigenen Code stammt.

`wiring_save_graph` ändert `enabled` nie; neue Graphen entstehen
ausgeschaltet, eingeschaltet wird nur mit `wiring_set_enabled`. Ein Graph mit
`consume = true` übernimmt sonst Controls, sobald er gespeichert ist, auch
mitten in der Show.

Alternative: getrennte Schalter für Mapping und Verdrahtung; Schreiben immer
an; oder breiter Config-Zugang.

Begründung: Agenten sollen entwerfen und prüfen können, ohne versehentlich die
Show zu ändern; ein Schalter ist leichter zu verstehen als zwei. Die
Schreibgrenze verhindert, dass ein Agent über MCP sich Rechte gibt oder die PIN
abschaltet. Sie ist keine Sandbox: Ohne PIN erreicht ein Agent mit Shell- oder
HTTP-Zugang `PUT /api/config` direkt. Wer das ausschließen will, schaltet die
PIN ein und gibt dem Agenten nur das Token.

### 5. Freie MA-Befehle hinter `mcp.allow_commands`

Gewählt: Eine Taste mit Aktion Command und der Knoten `ma.command` schicken
beim Auslösen beliebigen Text an die Befehlszeile der grandMA2; der Daemon
prüft ihn nicht. Über MCP darf ein solcher Befehl nur mit
`mcp.allow_commands = true` neu gesetzt oder geändert werden (Default
`false`). Verglichen wird mit dem Stand vor dem Schreiben: unveränderte
Befehle in einem gespeicherten Graphen und das Entfernen einer Belegung bleiben
erlaubt. Prüfwerkzeuge melden den Fall als Hinweis. Das Journal hält jeden
gesetzten Befehl im Klartext fest.

Alternative: erlauben wie jede andere Aktion; oder über MCP nie erlauben.

Begründung: Hardkeys und Executor-Ziele haben feste, geprüfte Werte. Ein
freier Befehl kann `Delete Cue 1 Thru 100` sein und fällt erst auf, wenn
jemand die Taste drückt. Ein zweiter Schalter lässt die übliche Arbeit
(Hardkeys, Executoren, Encoder) offen und macht freie Befehle zur bewussten
Entscheidung.

### 6. Zuschnitt der Werkzeuge

Gewählt: sechzehn Werkzeuge, nach Bereich benannt.

| Bereich | Lesen und Prüfen | Schreiben |
|---|---|---|
| `ma2pi_` | `status`, `controls`, `hardkeys` | – |
| `mapping_` | `get`, `validate` | `assign`, `clear` |
| `wiring_` | `overview`, `node_types`, `examples`, `get_graph`, `validate`, `observe` | `save_graph`, `set_enabled`, `delete_graph` |

`ma2pi_controls` dient beiden Bereichen: Geräte mit Bänken und Bankgröße,
Controls mit Art, Encoder-Kennung, Ports und LED-Noten. Der Knotenkatalog kommt
in zwei Stufen (Kurzliste, Vollform) wegen der Antwortgröße.

Alternative: ein großes „alles“-Werkzeug; oder Resources statt Tools; oder
`dry_run` als Argument der Schreibwerkzeuge statt eigener Prüfwerkzeuge.

Begründung: Agenten brauchen gezielte, kurze Antworten. Eigene Prüfwerkzeuge
funktionieren auch bei `write = false` und sind in der Liste als lesend
erkennbar. Tools sind in allen unterstützten Revisionen stabil.

### 7. Zuweisungsmodell als Python-Gegenstück

Gewählt: `ma2pi/mcp/assignment/` portiert aus `web/src/lib/assignment.ts` die
Auflösung (`resolveAssignment` mit Herkunft, Offset und Konflikt), die
Prüfung (`validateAssignment`) und die Patches (`buildAssignPatch`,
`buildDeletePatch`). Die Argumente von `mapping_assign` folgen dem Typ
`Assignment` (Hardkey, Command, Screen-Modus, Screen, Encoder-Klick, Playback,
Encoder, Modifier) und dem `Scope` (`global` oder Gerät plus Bank). Eine neue
gemeinsame Fixture `tests/fixtures/assignment_patches.json` hält Fälle aus
Konfiguration, Scope, Control und Aktion mit erwarteter Auflösung und
erwartetem Patch; `assignment.test.ts` und ein pytest prüfen beide Seiten
dagegen. Die bestehende `assignment_golden.json` prüft zusätzlich die
Auflösung gegen die Laufzeit.

Bei einer globalen Belegung nennt die Antwort die Bänke, deren eigener Eintrag
sie verdeckt; das Pendant zu `replaceOverrideIn` (Bank-Eintrag gleich mit
ersetzen) ist ein optionales Argument `replace_override_in`.

Alternative: Agent schickt Merge-Patches unter `mapping` direkt; oder die
Laufzeitauflösung um Herkunft und Patches erweitern.

Begründung: Rohe Patches verlangen vom Agenten TOML-Wissen über Ebenen,
`null`-Felder und Encoder-Listen und hebeln die Regeln des Geräte-Tabs aus.
Die Laufzeitauflösung kennt keine Herkunft und keine Patches; sie umzubauen
würde den Eingabepfad berühren. Ein Port mit gemeinsamer Fixture folgt dem
Muster von `assignment_golden.json` und hält beide Seiten gleich.

### 8. Beobachten über eigenen Listener

Gewählt: `wiring_observe` registriert einen eigenen Change-Listener auf
`GraphRuntime` und sammelt Impulse/Deltas für 0–10 s. `GraphWatch` (Editor)
bleibt unberührt.

Alternative: Lease über `POST /api/graph/watch` und Warten auf Bus-Events.

Begründung: der Editor-Lease ist an HTTP-Polling und WebSocket gebunden; ein
zweiter Listener vermeidet Kollisionen und hält die MCP-Antwort synchron in
einem Request.

Beobachtbar ist nur, was in `GraphRuntime` aktiv läuft. Ausgeschaltete Graphen
sind geladen, liefern aber keine Signale; `standard` läuft bei
`standard_scenarios = "on"` im Mapping und nur mit den Bank-Knoten als Graph.
In beiden Fällen nennt das Werkzeug den Grund, statt einen leeren Stand als
„nichts passiert“ erscheinen zu lassen.

### 9. Graphen speichern als Merge-Patch

Gewählt: Python-Gegenstück zu `diffTree` aus `web/src/lib/graph/model.ts`;
Patch nur der geänderten Teile unter `graphs.<id>`. Alle Schreibwerkzeuge
verlangen `expected_generation`, damit auch Ein-/Ausschalten, Löschen und
Belegungen keinen gerade in der Oberfläche gespeicherten Stand überfahren.
Fehlende Positionen bleiben erhalten bzw. werden weggelassen (Editor legt sie
an).

Alternative: ganzen Graphen ersetzen; oder Positions-Auto-Layout serverseitig.

Begründung: derselbe Apply-Pfad und dieselben Konflikte wie die Oberfläche;
kein zweites Schreibmodell.

### 10. Beispiele als Kopie der Editor-Fixture

Gewählt: eine Kopie der Fixture im Paket (`ma2pi/mcp/examples.json`), weil
`web/src` auf dem Pi fehlt. Ein Test vergleicht die Kopie mit
`web/src/lib/graph/templates.fixture.json` und prüft jede Vorlage mit einer
Konfiguration, die ihre Controls enthält (wie `tests/test_graph_templates.py`
mit Software-Bänken auf `midicraft-enc`). Die Antwort nennt je Vorlage die
vorausgesetzten Controls, damit der Agent sie auf die echten Geräte umsetzt.

Alternative: Beispiele nur im Prompt-Text; Fixture zur Laufzeit aus `web/src`
lesen (fehlt auf dem Pi); oder eigene MCP-Vorlagen.

Begründung: eine Quelle im Repo plus Gleichheitstest verhindert Drift zwischen
Editor und Agent.

### 11. Schalter in der Oberfläche

Gewählt: Katalogfelder `mcp.write` und `mcp.allow_commands` in einer eigenen
Gruppe `mcp` mit Ort `advanced` (`PLACES` in `web/src/lib/settings/layout.ts`,
Titel „KI-Zugriff (MCP)“), beide in `MANAGED_ELSEWHERE`. Der Abschnitt
„KI-Zugriff (MCP)“ zeigt Schalter, Token, URL und Snippet zusammen; das Panel
„Allgemein“ lässt die Schalter aus.

Alternative: Schalter im Katalog-Panel, eigener Abschnitt nur für Token und
Snippet.

Begründung: Schalter und Token gehören zusammen, der Hinweis „PIN ohne Token“
braucht beide, und `allow_commands` braucht eine Erklärung mit Beispiel. Das
Muster ist dasselbe wie bei `web.pin_enabled`.

## Risks / Trade-offs

- [Weitere Angriffsfläche im LAN] → Token + Origin-Guard; Schreiben default aus;
  Schreibgrenze; Journal bei Schreibvorgängen.
- [Selbst gepflegtes Protokoll driftet von Clients] → zwei Revisionen abdecken;
  Smoke-Test mit Cursor; bei Spec-Bruch gezielt nachziehen.
- [Zuweisungsmodell zweimal (TypeScript und Python)] → gemeinsame Fixture mit
  Auflösung und Patches; jede Änderung am Modell braucht einen neuen Fall, sonst
  driftet eine Seite unbemerkt. Langfristig könnte die Oberfläche die
  Python-Seite über die API nutzen; nicht in diesem Change.
- [Agent belegt eine Taste falsch, mitten in der Show] → Schreiben default aus;
  `mapping_validate` zeigt vorher, was ersetzt wird; Generation verhindert
  Überschreiben; Backup vor jedem Apply.
- [Freie MA-Befehle] → eigener Schalter, Default aus; Journal mit Befehlstext.
- [Agent umgeht MCP über die JSON-API] → Schreibgrenze ist keine Sandbox; PIN
  plus Token ist der Weg, den Agenten auf MCP zu beschränken (Doku).
- [Große Antworten] → Kurzliste der Knotentypen default; `mapping_get` optional
  auf ein Control beschränkt.
- [Ältere Versionen lehnen `[mcp]` ab] → Backup vor Update; Rollback wie bei
  `[graphs]` (Migration Plan, Schritt 4).

## Migration Plan

1. Change umsetzen und Tests grün.
2. Deploy: bestehende Config ohne `[mcp]` behält Defaults (Schreiben aus,
   Befehle aus, kein Token).
3. Wer Agenten nutzen will: Token setzen (bei PIN Pflicht), optional `write`
   und `allow_commands` einschalten, Client-Snippet aus den Einstellungen
   übernehmen.
4. Rollback: Dienst mit voriger Version + Backup ohne `[mcp]`; oder `[mcp]` aus
   der Config entfernen und neuere Version behalten.

## Open Questions

- Welche Protokollrevision Cursor aktuell spricht und ob URL-Server dort eigene
  `headers` für das Bearer-Token erlauben – klärt der Abnahme-Smoke-Test
  (Task 9); bei Bedarf Snippet und Doku anpassen, Spec bleibt.
- Was Cursor bei `401` ohne OAuth-Metadaten anzeigt (Login-Dialog oder
  Fehlermeldung) – ebenfalls Smoke-Test.
- Lernen über MCP als Folge-Change, falls die jüngste Aktivität im Status zum
  Erkennen eines gedrückten Controls nicht reicht.

## Weitere Informationen

- ADR-0034 (Proposed): MCP-Zugang zu Verdrahtung und Mapping im Daemon.
