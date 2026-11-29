# Design

## Context

Siehe proposal.md – Why. Ist-Stand:

- `midi_input` ordnet die Bank über `profile.bank_for_channel` zu; Mapping,
  Playback-Router und Graph lesen `event.bank`. Gehaltene Tasten merken ihre
  Press-Bank (Mapping, Playback-Router, `Held` im Graph).
- Der Graph (archivierter Change `signal-graph-runtime`) sitzt nach Learn,
  Geräte-Learn und Shutdown-Filter und vor Playback-Router und Mapping. Feste
  Szenarien werden aus Feldern in den impliziten Standard-Graphen übersetzt
  (`graph/standard.py`). Eine „Weiche“ bindet bool-Signale beim Drücken, die
  „Standard-Belegung“ reicht ein übernommenes Ereignis an Playback-Router und
  Mapping weiter.
- Das Feedback führt LEDs aller Bänke und frischt sie über `_refresh_out` auf.
  Graph-LED-Knoten und `[led]` sind eigene LED-Verwender.
- Am ENC liegen Fader auf Executor 1–5 und Encoder/Klicks auf 6–10. Ohne
  `bank_size` rechnet der Offset mit 5 (Zahl der Fader), und Bank 2 überlappt
  Bank 1.

## Goals / Non-Goals

**Goals:**

- Ein Bank-Zustand je Gerät, der Eingabe, LEDs, MA-Page und Anzeige treibt.
- Umschaltung als Graph-Anwendung, wie die übrigen Standard-Szenarien.
- Feedback ohne Auffrischen, mit kurzem LED-Overlay zur Bank-Anzeige.
- Bestehende Pi-Konfigurationen starten weiter.

**Non-Goals:**

- Aktive Bank über einen Dienstneustart speichern.
- Fangfunktion für Fader nach einem Wechsel.
- Ändern der Graph-Position im Eingabepfad.

## Decisions

### D1: `active` und `shown` je Gerät

`BankState` (neu, `ma2pi/banks.py`) hält je Gerät mit Software-Bänken
`shown` (Kanal und Noten am Gerät) und `active` (Mapping-Ebene).

Umschreiben eines Ereignisses (`retag`):

1. Kanal = Kanal von `shown`: Control über die Noten von `shown`,
   `event.bank = active`.
2. Anderer Kanal, Note in dieser Bank bekannt: `shown = active = diese Bank`,
   dann wie 1.
3. Sonst: Ereignis verwerfen (wie heute bei unbekannten Noten).

`midi_input` liefert dafür den Kanal mit (oder die Kanal-Bank), `BankState`
setzt die Bank. Der Bezug ist `shown`, nicht `hardware_bank`: sonst würde ein
Software-Wechsel nach einem Hardware-Ausflug beim nächsten Druck zurückfallen.

Lebenszyklus: Start → beide = `hardware_bank`. Config-Reload und Graph-Tausch
→ `active` bleibt, wenn noch gültig. Neu geöffnetes Gerät (Handle-Generation
wie im Feedback) → `shown = hardware_bank`, `active` bleibt.

*Alternative:* ein einziger Wert. Verworfen, weil Software-Wechsel den Kanal
behalten, Hardware-Wechsel ihn aber ändern.

### D2: Umschreiben vor dem Graph, Umschalten im Graph

Das Umschreiben läuft in `pipeline.process_input` nach Learn und
Shutdown-Filter, direkt vor `dispatch`, damit Graph, Playback-Router und
Mapping dieselbe Bank sehen. Gehaltene Tasten behalten ihre Press-Bank über
die vorhandenen Mechanismen.

Umgeschaltet wird nur über den Effekt `bank.select` (neuer Effekt
`bank_select` in `GraphSinks`, umgesetzt in `GraphBridge` über `BankState.set`).
Ein Wechsel, der während einer Graph-Auswertung entsteht, wird erst nach deren
Ende veröffentlicht (Listener, `input.bank`), damit keine Rückkopplung innerhalb
einer Auswertung entsteht.

*Alternative:* eigener Chord-Filter vor dem Graph (erster Entwurf). Verworfen:
doppelte Logik neben der Weiche, Konflikt mit `consume` auf dem Modifier, nicht
im Verdrahtungs-Editor sichtbar oder änderbar.

### D3: Übersetzung von `[mapping.bank_select]` in den Standard-Graphen

`compile_standard` erzeugt je belegtem Control:

```
input.control(control, consume).held ─► route.switch(signal = bool).in
input.control(modifier).held          ─► route.switch.select   (ohne consume)
route.switch.out0 ─► mapping.default(signal = bool)
route.switch.out1 ─► logic.edge.in ; logic.edge.rising ─► bank.select(device, bank)  (je Zeile)
```

Ohne Modifier entfallen Weiche und Standard-Belegung: Flanke direkt auf
`bank.select`. Die Weiche bindet beim Drücken, also bleibt auch das Release
von U1 bei `bank.select` (kein verirrtes Release ins Mapping), und Verlust
oder Learn-Start räumen über „Gehaltene Eingänge bei Verlust“ auf. Der Modifier
wird nur gelesen, MA geht unverändert an die onPC. `GET /api/graph/standard`
liefert diese Knoten mit; die Übernahme mit `standard_scenarios = "off"` bleibt
verhaltensgleich.

### D4: Feedback nur aktive Bank, Soll-Zustand, Overlay

- `build_feedback_targets` nimmt für Software-Geräte die Controls und Noten von
  `shown` und löst die Ziele mit `active` auf (`resolve_playback_target`).
- Bank-Listener: Ziele und Poll-Blöcke des Geräts neu setzen, Poller sofort
  anstoßen (nicht auf das Intervall warten). Ändert sich `shown`, den
  LED-Cache des Geräts verwerfen.
- `_desired` hält den Soll-Zustand ohne Overlay; `_last` bleibt „zuletzt
  gesendet“. Overlay aktiv → `_apply` schreibt nur `_desired`. Ablauf → Differenz
  `_desired` gegen `_last` einreihen.
- Overlay-Spalte aus dem Layout des Geräts (Control → Spalte, aus Musterzellen
  oder `col`); nur Feedback-eigene Noten, ohne `[led]` und Graph-LEDs.
- Rückbau: `_refresh_out`, `_queue_refresh`, `_refresh_intervals`.

*Alternative:* weiter alle Bänke führen und nur den angezeigten Kanal senden.
Verworfen: unnötige Poll-Last, und die Ziele stimmen nach einem
Software-Wechsel nicht.

### D5: MA-Page beim Umschalten

Der Playback-Router hört auf den Bank-Listener und sendet `Page <n>`, wenn die
neue aktive Bank eine MA-Page hat. `_last_bank` wird dabei gesetzt, damit das
erste Ereignis nicht erneut sendet. Ohne Software-Bänke bleibt das Verhalten
beim ersten Ereignis.

### D6: `refresh_interval_ms` veraltet statt verboten

Wie bei den veralteten Bindungsfeldern des Graph-Changes: lesen, Bereich prüfen,
ignorieren, einmal warnen, im Katalog `deprecated`, beim Speichern weglassen.
So startet der Pi mit seiner bestehenden Konfiguration.

### D7: Beobachtung

Status-Snapshot `banks`, Bus-Event `bank`, Aktivitäts-Log `bank-change`,
Graph-Quelle `input.bank`. Alle hängen an demselben Listener von `BankState`.

### D8: Auslieferung am ENC

`config.toml`: `[mapping.device_banks.midicraft-enc]` mit `software_banks =
true` und `bank_size = 10` (Fader 1–5 und Encoder 6–10 je Bank, Reihe 3 bei
101–105 → Bank 2 bei 111–115), `[mapping.bank_select]` mit `modifier = "ma"`
und U1–U4 → Bank 1–4.

## Risks / Trade-offs

- [Risiko] Der Bediener schaltet das ENC physisch um → bis zur ersten
  bekannten Note der neuen Bank stimmen LEDs und Zuordnung nicht.
  *Mitigation:* Hinweis im README („ENC auf Bank 1 lassen“); Erkennung setzt
  den Zustand beim ersten Treffer.
- [Risiko] Ein Fader übernimmt nach dem Wechsel bei der ersten Bewegung seine
  physische Stellung → der Executor springt. *Mitigation:* README-Hinweis;
  Fangfunktion als eigener Change.
- [Trade-off] MA erreicht die onPC auch beim Umschalten. MA allein drücken und
  loslassen hat dort keine Wirkung; gewollt, damit der Modifier für andere
  Kombinationen unverändert bleibt.
- [Trade-off] Geräte ohne Software-Bänke verlieren das Auffrischen.
  *Mitigation:* nur der ENC war betroffen und wird umgestellt.
- [Risiko] Ein eigener Graph übernimmt dasselbe Control wie `bank_select`.
  *Mitigation:* die bestehende Validierung meldet das doppelte `consume` wie
  bei anderen Standard-Szenarien.
- [Trade-off] Bank über der Spaltenzahl hat keine LED-Anzeige; das Web-Badge
  zeigt sie trotzdem.

## Live-Test

Am ENC auf dem Pi am 2026-11-29, Software-Bänke mit `bank_size = 5` (siehe
unten), MA + U1–U4 → Bank 1–4:

- **Umschalten:** MA + U1 bis U4 schalten zuverlässig um, auch schnell
  hintereinander; die Executor-LEDs folgen ohne spürbaren Verzug, die Spalte
  der aktiven Bank leuchtet magenta.
- **Anzeigedauer:** 2000 ms waren zu lang; `bank_indicator_ms = 800` passt.
- **`bank_size`:** `bank_size = 10` für alle 16 Bänke ergibt 290
  MIDI-Remote-Ziele bei nur 256 freien Adressen (`midi_remote.channels = 2`);
  die Validierung lehnt das ab. Live läuft deshalb `bank_size = 5`. D8 gilt erst,
  wenn mehr Adressraum zur Verfügung steht.
- **Abfragetakt:** Bei `feedback.interval_ms = 250` zeigten die LEDs schnelle
  Tastendrücke (Exec 101/102) nicht immer. Gemessen im Journal: die Web Remote
  antwortet im Median nach 8 ms (95 %: 28 ms, maximal 83 ms), keine Anfrage
  blieb ohne Antwort; der Takt war die Grenze, weil eine Taste zwischen zwei
  Abfragen gedrückt und losgelassen werden kann. Mit 100 ms (Minimum des
  Pollers) zeigt der Bediener „viel besser“.
- **`frame_interval_ms`:** Ohne Auffrisch-Polling läuft der ENC bei 20, 10, 5
  und 2 ms sauber (je Runde mit mehreren Bankwechseln und schnellen
  Tastendrücken; keine verlorenen LED-Frames, keine USB- oder MIDI-Fehler im
  Kernel-Log, keine Ausgabe-Staus im Journal). Das mitgelieferte
  ENC-Profil nutzt 5 ms; der Code-Default für andere Geräte bleibt 20 ms, weil
  nur der ENC gemessen wurde.
- **Noch nicht bestätigt:** Badge „Bank 2“ in der Web-UI, U1 ohne MA verhält
  sich wie bisher, ein physischer Bankwechsel mit bekannter Note setzt die
  Bank.

## Migration Plan

1. Umsetzen in der Reihenfolge der Tasks; jede Gruppe mit eigenen Tests.
2. Deploy auf den Pi: bestehende Konfiguration mit `refresh_interval_ms`
   startet mit Warnung.
3. ENC-Konfiguration nach D8 übernehmen und live testen.
4. Rollback: `software_banks = false` und `bank_select` entfernen; sonst
   vorherige Version aus dem Backup unter `/opt/ma2pi`.
