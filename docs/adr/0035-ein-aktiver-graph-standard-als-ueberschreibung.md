# 0035. Ein aktiver Graph, Standard als Überschreibung

* Datum: 2026-11-30
* Entscheider: Andreas
* Konsultiert: –
* Informiert: –

## Status

Proposed

Ergänzt [31. Verdrahtungsgraph als Logikschicht über dem Mapping](0031-verdrahtungsgraph-als-logikschicht-ueber-dem-mapping.md)

Related to [34. MCP-Zugang zu Verdrahtung und Mapping im Daemon](0034-mcp-zugang-zu-verdrahtung-und-mapping-im-daemon.md)

## Kontext und Problemstellung

Graphen hatten je einen eigenen Schalter `enabled`. Daneben lief der implizite
Graph `standard` (eingebaute Standard-Logik), solange
`graph.standard_scenarios = "on"` galt. Mehrere Graphen konnten gleichzeitig
wirken. Der Standard-Graph belegte fast alle Tasten (`consume`); ein zweiter
Graph sah sie nie oder verdrängte sie halb. Niemand sah, was gerade wirklich
wirkt.

Gewollt ist ein einfaches Bild: Es gibt den Standard-Graphen, den man direkt
bearbeiten und auf die Vorgabe zurücksetzen kann. Daneben legt man weitere
Graphen an. Immer genau einer ist aktiv.

## Entscheidungstreiber

* Ein Begriff, ein Ort: Graphen, in der Verdrahtung.
* Genau ein Graph wirkt; Wechsel ist atomar und sauber.
* Der Standard-Graph lässt sich direkt bearbeiten und auf die Vorgabe
  zurücksetzen.
* Das Verhalten der laufenden Konfiguration bleibt beim Übergang unverändert.
* Möglichst wenig neue Mechanik.

## Betrachtete Optionen

* Ein Schlüssel `[graph] active` statt `enabled` je Graph
* `enabled` behalten und „höchstens einer“ erzwingen
* Den Standard von Anfang an als gespeicherten Graphen ausliefern

## Entscheidung

Gewählt: **ein aktiver Graph über `[graph] active`, Standard als optionale
gespeicherte Überschreibung.**

### 1. `[graph] active` statt `enabled` je Graph

Ein Schlüssel nennt den wirkenden Graphen (`"standard"` oder eine Graph-ID,
Standard `"standard"`). `graphs.<id>.enabled` und `graph.standard_scenarios`
entfallen und werden nur noch von der Migration gelesen. Die Validierung prüft
Namen (Status-Signale) und LED-Noten nur für den aktiven Graphen; zwei Graphen
dürfen dieselbe LED-Note haben.

*Verworfen:* `enabled` behalten und „höchstens einer“ erzwingen. Zwei Zustände
für dasselbe, Wechsel brauchte immer zwei Schreibvorgänge, und es ist möglich,
dass keiner läuft.

### 2. `standard` ist immer vorhanden, mit gespeicherter Überschreibung

`standard` ist ein reservierter Name. Solange kein `[graphs.standard]` existiert,
gilt der implizite Graph aus den Feldern (eingebaute Implementierung,
`standard_banks`). Das erste gespeicherte Bearbeiten legt `[graphs.standard]`
an; ab dann läuft dieser gespeicherte Graph wirklich und die eingebaute Logik
ruht. „Zurücksetzen“ entfernt `[graphs.standard]` und gibt die Vorgabe zurück,
mit Backup davor.

So wirken die Einstellungen der Geräteseite (Toggle-Tasten, Bank-Zeilen, LEDs)
weiter auf den Standard, bis jemand dessen Struktur selbst gezeichnet hat.

*Verworfen:* Den Standard von Anfang an als gespeicherten Graphen ausliefern. Er
hängt von Geräten, Bänken und LED-Noten der Konfiguration ab und wäre nach jeder
Änderung der Geräteseite veraltet; die Felder der Geräteseite würden
wirkungslos.

### 3. Laufzeit lädt genau den aktiven Graphen

* aktiv = `standard`, kein `[graphs.standard]`: eingebaute Logik,
  `standard_banks`, Schattengraph zum Beobachten.
* aktiv = `standard`, `[graphs.standard]` vorhanden: dieser Graph läuft als
  echter Graph, eingebaute Logik und `standard_banks` ruhen.
* aktiv = andere ID: nur dieser Graph läuft; eingebaute Logik, `standard_banks`
  und Schattengraph ruhen.

Der Wechsel ist ein Apply mit anderem `active` über den vorhandenen Tausch im
Betrieb: Freigeben, neu aufbauen, kein Zustand aus dem alten Graphen
(Zustandsübernahme `carry_state` nur für denselben Graphen derselben Kennung).

### 4. Zurücksetzen und Löschen

`POST /api/graph/standard/reset` entfernt `[graphs.standard]` (Backup davor, ein
atomarer Schreibvorgang, `config`-Ereignis). Der aktive Graph und `standard`
lassen sich nicht löschen; der Patch dafür wird mit Feldfehler abgelehnt, die
Oberfläche bietet die Aktion nicht an.

### Konsequenzen

* Gut, weil immer klar ist, welcher Graph wirkt.
* Gut, weil der Standard direkt bearbeitbar bleibt, ohne die Geräteseite
  wirkungslos zu machen.
* Gut, weil Wechsel denselben Tausch im Betrieb nutzt wie jedes andere Apply.
* Schlecht, weil wer bisher mehrere Graphen zusammen laufen ließ, nur noch einen
  bekommt (gewollt; Migration erhält die Graphen).
* Schlecht, weil es kein „nichts aktiv“ gibt; ein leerer eigener Graph leistet
  das.

### Bestätigung

Bestätigt, wenn die volle Testsuites und die Abnahme auf dem Pi (Change
`single-active-graph`, Aufgaben 7.1 und 7.2) bestanden sind.

## Vor- und Nachteile der Optionen

### Ein Schlüssel `[graph] active`

* Gut, weil ein Zustand, ein Schreibvorgang beim Wechsel.
* Gut, weil immer genau einer aktiv ist.
* Schlecht, weil alte Dateien eine Migration brauchen.

### `enabled` behalten, höchstens einer

* Gut, weil das alte Feld bleibt.
* Schlecht, weil zwei Zustände für dasselbe und Wechsel zwei Schreibvorgänge
  braucht.
* Schlecht, weil niemand aktiv sein kann.

### Standard immer als gespeicherter Graph

* Gut, weil ein Graph-Modell ohne Sonderfall.
* Schlecht, weil der Graph nach jeder Änderung der Geräteseite veraltet wäre.

## Weitere Informationen

* OpenSpec-Change `single-active-graph`.
* Specs: Deltas an `signal-graph` und `graph-editor`.
