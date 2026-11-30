## Context

- Graphen stehen unter `[graphs.<id>]` und haben ein eigenes `enabled`. Es können
  beliebig viele gleichzeitig laufen. Daneben gibt es den impliziten Graphen
  `standard` (`ma2pi/graph/standard.py`), der aus den Feldern der Geräteseite
  (`mapping.keys.*.screen_mode`, `mapping.bank_select`, `[led]`, …) kompiliert
  wird. Mit `[graph] standard_scenarios = "on"` erledigt die eingebaute
  Python-Implementierung dieselben Aufgaben; die Bank-Umschaltung läuft als
  eigener Graph `standard_banks`; der Standard-Graph wird nur angezeigt (zusätzlich
  seit kurzem als beobachtbarer Schattengraph).
- „Zum Bearbeiten übernehmen“ kopiert den Standard-Graphen unter neuer ID und
  schaltet die eingebaute Logik ab. Der kopierte Graph läuft dann neben allen
  anderen. Der Standard belegt (mit `consume`) fast alle Tasten, ein weiterer
  Graph bekommt sie nie zu sehen.
- Praxis (Pi): Standard-Logik an, keine eigenen Graphen.
- Der frühere Entwurf `add-config-scenarios` erfand dafür Szenariodateien. Er ist
  umgesetzt, in `main` gemerged und auf den Pi ausgerollt (die laufende
  Konfiguration ist dort bereits umgewandelt). Er wird zurückgebaut.

## Goals / Non-Goals

**Goals:**

- Ein Begriff, ein Ort: Graphen, in der Verdrahtung.
- Genau ein Graph wirkt; Wechsel ist atomar und sauber.
- Der Standard-Graph lässt sich direkt bearbeiten und auf die Vorgabe
  zurücksetzen.
- Das Verhalten der laufenden Konfiguration bleibt beim Übergang unverändert.
- Möglichst wenig neue Mechanik: Vorhandenes wiederverwenden (Tausch im Betrieb,
  Backups, Schemamigration, Kompilierung des Standards).

**Non-Goals:**

- Eigene Tastenbelegung je Graph; die Belegung im Geräte-Tab bleibt gemeinsam.
- Entfernen der eingebauten Standard-Implementierung.
- Wechsel per Taste, Import/Export, Zeitpläne.

## Decisions

### 1. `[graph] active` statt `enabled` je Graph

Ein Schlüssel nennt den wirkenden Graphen (`"standard"` oder eine Graph-ID,
Standard `"standard"`). `graphs.<id>.enabled` und `graph.standard_scenarios`
entfallen und werden nur noch von der Migration gelesen. Die Validierung prüft
Namen (Status-Signale) und LED-Noten nur für den aktiven Graphen; zwei Graphen
dürfen dieselbe LED-Note haben.

*Alternative:* `enabled` behalten und „höchstens einer“ erzwingen. Verworfen: Zwei
Zustände für dasselbe, Wechsel brauchte immer zwei Schreibvorgänge, und es ist
möglich, dass keiner läuft.

### 2. `standard` ist immer vorhanden, mit gespeicherter Überschreibung

`standard` ist ein reservierter Name. Solange kein `[graphs.standard]` existiert,
gilt der implizite Graph aus den Feldern (heutiges Verhalten, eingebaute
Implementierung, `standard_banks`). Das erste gespeicherte Bearbeiten legt
`[graphs.standard]` an; ab dann läuft dieser gespeicherte Graph wirklich und
die eingebaute Logik ruht. „Zurücksetzen“ entfernt `[graphs.standard]` und gibt
die Vorgabe zurück, mit Backup davor.

So wirken die Einstellungen der Geräteseite (Toggle-Tasten, Bank-Zeilen, LEDs)
weiter auf den Standard, bis jemand dessen Struktur selbst gezeichnet hat. Das ist
die vorhandene „Übernahme“, nur unter fester ID und ohne Abschalten.

*Alternative:* Den Standard von Anfang an als gespeicherten Graphen ausliefern.
Verworfen: Er hängt von Geräten, Bänken und LED-Noten der Konfiguration ab und wäre
nach jeder Änderung der Geräteseite veraltet; die Felder der Geräteseite würden
wirkungslos.

### 3. Laufzeit lädt genau den aktiven Graphen

- aktiv = `standard`, kein `[graphs.standard]`: wie heute (eingebaute Logik,
  `standard_banks`, Schattengraph zum Beobachten).
- aktiv = `standard`, `[graphs.standard]` vorhanden: dieser Graph läuft als echter
  Graph, eingebaute Logik und `standard_banks` ruhen.
- aktiv = andere ID: nur dieser Graph läuft; eingebaute Logik, `standard_banks`
  und Schattengraph ruhen.

Der Wechsel ist ein Apply mit anderem `active` über den vorhandenen Tausch im
Betrieb: Freigeben, neu aufbauen, kein Zustand aus dem alten Graphen
(Zustandsübernahme `carry_state` nur für denselben Graphen derselben Kennung).

### 4. Zurücksetzen und Löschen

`POST /api/graph/standard/reset` entfernt `[graphs.standard]` (Backup davor, ein
atomarer Schreibvorgang, `config`-Ereignis). Der aktive Graph und `standard`
lassen sich nicht löschen; der Patch dafür wird mit Feldfehler abgelehnt, die
Oberfläche bietet die Aktion nicht an.

### 5. Übergang

Schemaversion steigt. Die Migration beim Laden (Backup davor, vorhandene
Migrationsstelle):

| alte Form | neue Form |
|---|---|
| `standard_scenarios = "on"` (oder fehlt), keine Graphen | `active = "standard"` |
| `"on"`, eigene Graphen eingeschaltet | `active = "standard"`; die Graphen bleiben gespeichert und laufen nicht mehr (Hinweis im Protokoll) |
| `"off"`, ein eingeschalteter Graph | `active = <dieser>` |
| `"off"`, mehrere eingeschaltet | `active = <erster in Dateireihenfolge>`, Rest gespeichert, Protokoll |
| `"off"`, kein eingeschalteter | `active = "standard"` (Hinweis im Protokoll) |

Die dritte und fünfte Zeile ändern das Verhalten; beides sind Randfälle, auf dem
Pi trifft nur die erste Zeile zu.

### 6. Oberfläche

Alles in der Verdrahtung. Die Graphenliste zeigt „Standard“ zuerst, dann die
übrigen; der aktive trägt die Markierung „aktiv“, jeder andere die Aktion
„Aktivieren“. Beim Standard steht „Auf Standard zurücksetzen“, wenn ein gespeicherter
Graph `standard` besteht. Nichts davon in den Einstellungen oder in der Kopfzeile.
Aktivieren nutzt `PUT /api/config` mit `If-Match`; offene Entwürfe führen zu einer
Rückfrage.

### 7. MCP

`wiring_set_enabled` wird zu `wiring_activate` (`graph`, `expected_generation`,
`mcp.write`, Journal). `wiring_overview` und `wiring_get_graph` nennen `active`.
`wiring_save_graph` legt neue Graphen inaktiv an; `wiring_delete_graph` lehnt den
aktiven Graphen ab. Die Spec und Doku von `add-mcp-server` werden entsprechend
angepasst, noch bevor diese Änderung archiviert wird.

### 8. Rückbau von `add-config-scenarios`

Reihenfolge: (a) Merges von `change/scenarios-api`, `change/scenarios-ui` und
`change/scenarios-core` zurücknehmen (`git revert -m 1`), ADR 0035 und die
zugehörigen Dokuabschnitte entfallen, (b) Oberfläche neu bauen, (c) Pi: Code
ausrollen und die Konfiguration aus dem Backup vor der Umwandlung zurückholen
(`/var/lib/ma2pi/backups/config-20261130-013751`), Verzeichnis `scenarios.d`
entfernen, (d) Plan `add-config-scenarios` löschen. Die Änderung am Schattengraphen
(`change/standard-shadow`) und die Layoutänderung der Statusseite bleiben.

## Risks / Trade-offs

- **Verhaltensänderung bei mehreren Graphen:** Wer bisher Standard-Logik und eigene
  Graphen zusammen laufen ließ, bekommt nur noch einen. → gewollt; Migration
  erhält die Graphen und protokolliert; Standard als aktiv.
- **Kein „nichts aktiv“:** Man kann den Betrieb nicht ganz auf „nur Mapping“
  stellen. → ein leerer eigener Graph leistet das.
- **Rückbau mit Konflikten:** Die Revert-Merges berühren Dateien, die später
  weitergeändert wurden (`StandardView.svelte`, `WiringPage.svelte`,
  `docs/api.md`). → Konflikte von Hand lösen, danach volle Suite.
- **Pi in Zwischenzustand:** Die Konfiguration dort ist umgewandelt, bis der Rückbau
  ausgerollt ist. → Rollback-Reihenfolge in Entscheidung 8, Backup vorhanden.
- **Gleiche Taste, anderer Graph:** Wechselt man zu einem Graphen, der eine Taste
  nicht übernimmt, gilt das Mapping der Geräteseite. → so gewollt.

## Migration Plan

1. Rückbau (Entscheidung 8) vollständig auf `main` und dem Pi.
2. Änderung umsetzen; Migration läuft beim ersten Start.
3. Rückweg: Backup der Konfiguration aus dem Backup-Verzeichnis (vor der
   Migration angelegt) wiederherstellen und die vorige Version ausrollen.

## Open Questions

- Soll der Name `standard` für den Standard-Graphen so bleiben, oder soll die
  Oberfläche „Standard“ nur als Titel zeigen und die ID technisch bleiben?
  Annahme: ID `standard`, Titel „Standard“.
- Die Oberflächentexte „Standard-Szenarien“ in Verdrahtung und Geräteseite
  sollten zu „Standard-Graph“ werden. Annahme: kleine Folgearbeit in derselben
  Änderung (Aufgabe 6.3), keine Anforderung.
