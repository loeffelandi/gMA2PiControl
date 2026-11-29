# Proposal

## Why

Das ENC verwirft LED-Noten von Bänken, die es gerade nicht zeigt, und meldet
keinen Bankwechsel. Das periodische Auffrischen (`refresh_interval_ms`) hält
deshalb alle Bank-Kanäle warm – und verzögert echte LED-Änderungen spürbar
hinter der MA. Gleichzeitig kennt ma2pi die angezeigte Bank nicht und kann sie
weder anzeigen noch gezielt ansteuern. Die Lösung: Die Bank intern führen und
per Modifier + Taste (MA + U1–U4) umschalten, statt die Hardware-Bänke zu
nutzen. Damit entfällt das Auffrischen.

## What Changes

- **Software-Bänke je Gerät** (`[mapping.device_banks.<dev>] software_banks =
  true`): Das Gerät bleibt physisch auf einer Hardware-Bank. ma2pi führt je
  Gerät eine **aktive** Bank (Mapping-Ebene) und eine **angezeigte** Bank
  (Kanal und Noten am Gerät). Eingaben der angezeigten Bank tragen die aktive
  Bank; Mapping, Playback-Router und Graph sehen damit die aktive Bank. Eine
  bekannte Note auf dem Kanal einer anderen Bank erkennt einen Hardware-Wechsel.
- **Umschaltung über den Graph:** neuer Ausgangsknoten „Bank wählen“
  (`bank.select`) und Eingangsknoten „Bank“ (`input.bank`). Die einfache
  Belegung `[mapping.bank_select]` (Modifier + Tasten → Gerät/Bank) wird wie
  der Screen-Modus in den impliziten Standard-Graphen übersetzt. Eigene Layouts
  lassen sich im Verdrahtungs-Editor bauen; dort kommt eine Vorlage
  „Bank per Modifier + Taste“ hinzu.
- **LED-Feedback:** Software-Geräte führen nur die aktive Bank auf dem Kanal
  der angezeigten Bank. Beim Wechsel sofort pollen und Differenzen senden;
  danach leuchtet kurz Spalte n der LED-fähigen Reihen als Bank-Anzeige.
- **MA-Page beim Umschalten:** Hat die neue Bank eine MA-Page hinterlegt, geht
  `Page <n>` direkt beim Wechsel hinaus, nicht erst beim ersten Ereignis.
- **Auffrischen entfällt.** `refresh_interval_ms` wird noch gelesen, aber
  ignoriert, als veraltet gemeldet und beim nächsten Speichern entfernt.
  Geräte ohne Software-Bänke senden weiter die LEDs aller Bänke, aber ohne
  Auffrischen.
- **Beobachtung:** aktive und angezeigte Bank im Status-Snapshot, im Bus-Event
  `bank`, als Badge in der Web-UI und im Aktivitäts-Log.
- Der offene Change `prioritize-live-led-output` ist auf den Terminal-Log-
  Filter gekürzt; dessen Auffrisch-Vorrang ist mit diesem Change hinfällig.
- **BREAKING:** Geräte ohne Software-Bänke zeigen nach einem Hardware-
  Bankwechsel erst mit dem nächsten Executor-Ereignis die richtigen Farben.

Nicht Teil dieses Changes: dauerhafte Bank-Anzeige auf den LEDs, Fangfunktion
(Pickup) für Fader nach einem Bankwechsel, Speichern der aktiven Bank über
einen Dienstneustart.

## Capabilities

### New Capabilities

_Keine._

### Modified Capabilities

- `device-banks`: Software-Bänke, Erkennung eines Hardware-Wechsels, Zustand
  über Neuladen und Wiederverbinden; Editorauswahl unabhängig von der
  Laufzeit-Bank; MA-Page-Bindung beim Umschalten.
- `mapping-engine`: Die Bank der Auflösung stammt bei Software-Bänken aus dem
  Gerätezustand.
- `executor-feedback`: Auffrischen entfernt; Software-Geräte nur aktive Bank;
  Bank-Anzeige auf den LEDs.
- `graph-nodes`: neue Knoten `input.bank` und `bank.select`.
- `signal-graph`: `[mapping.bank_select]` wird Teil der Standard-Szenarien.
- `runtime-config`: neue Schlüssel und ihre Prüfung; `refresh_interval_ms`
  veraltet.
- `config-ui`: aktive Bank anzeigen, Editor für `bank_select`, Wegfall des
  Auffrisch-Feldes.

Zusätzlich ergänzt der offene Change `wiring-graph-editor` seine Vorlagen um
„Bank per Modifier + Taste“ (Capability `graph-editor` entsteht erst dort).

## Impact

- Neu: `ma2pi/banks.py` (Bank-Zustand je Gerät, Umschreiben der Ereignisse);
  Einbindung in `ma2pi/pipeline.py` vor dem Graph.
- Graph: `graph/nodes/sources.py` (`input.bank`), `graph/nodes/effects.py`
  (`bank.select`), `graph/sinks.py`, `graph_bridge.py`, `graph/standard.py`.
- Feedback: `feedback/service.py`, `feedback/targets.py`, `poller.py`
  (dynamische Ziele, Soll-Zustand, Overlay, Rückbau Auffrischen).
- Playback: `playback.py` (Page beim Umschalten).
- Config: `config/mapping/*`, `config/profiles/led_feedback.py`, Katalog,
  Checks, `web/serialize.py`, `snapshots.py`.
- Web: StatusPage, DevicesPage, BankSettings, Mapping-Editor.
- Doku/Tests: README, `docs/api.md`, Tests, Golden-Dateien, `config.toml`
  (ENC mit `bank_size = 10`), `profiles.d/midicraft-enc.toml`.
- ADR 0032; Changes `prioritize-live-led-output` (gekürzt) und
  `wiring-graph-editor` (Vorlage).
