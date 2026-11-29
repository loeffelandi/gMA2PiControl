# Proposal

## Why

Mit `software-device-banks` schaltet MA + U1–U4 die Bank des ENC um. Die Bank
bleibt dabei nur für 800 ms sichtbar, und die Umschaltung liegt auf einer
fremden Tastatur. Am Gerät selbst soll der Bediener umschalten können: Modifier
halten, die aktive Bank sehen und mit einer Taste in der gewünschten Spalte
wechseln. Als Modifier eignet sich die Nipple-Taste der ASL (`asl_button_3`)
besser als MA, weil sie in Reichweite der Hände am Pult liegt und MA für andere
Kombinationen frei bleibt.

## What Changes

- **Auswahltasten am ENC selbst:** `[mapping.bank_select.assign]` nimmt die
  Tasten der Reihen 1–3 (`mc_row1_n`, `mc_row2_n`, `mc_row3_n`, n = 1–5) als
  Zeilen „Spalte n → Bank n“ auf, zusätzlich zu U1–U4. Das erlaubt die
  bestehende Prüfung bereits; neu ist die mitgelieferte Belegung.
- **Nipple als Modifier:** `asl_button_3` wird in `[mapping.modifiers]` mit
  `hardkey = "NIPPLE"` geführt (statt in `[mapping.keys]`) und ist der
  `modifier` von `[mapping.bank_select]`. MA schaltet keine Bänke mehr. Die
  Nipple-LED und die NIPPLE-Taste der onPC bleiben erhalten.
- **Bank-Anzeige solange der Modifier gehalten wird:** Neuer
  Ausgangsknoten „Bank-Anzeige halten“ (`bank.indicator`). Solange sein Eingang
  wahr ist, leuchtet die Spalte der aktiven Bank des Geräts dauerhaft in
  `bank_indicator_color`; sie wandert beim Wechsel mit und endet mit dem
  Loslassen. Der Standard-Graph verdrahtet den Modifier mit einem Knoten je
  Gerät aus `bank_select`. Das einmalige Aufleuchten (`bank_indicator_ms`)
  bleibt für Wechsel ohne gehaltenen Modifier (Web-UI, Hardware-Wechsel).

## Capabilities

### New Capabilities

_Keine._

### Modified Capabilities

- `graph-nodes`: Knoten `bank.indicator`.
- `executor-feedback`: dauerhafte Bank-Anzeige solange der Modifier gehalten wird.
- `signal-graph`: Standard-Graph verdrahtet `bank.indicator` für `bank_select`.
- `runtime-config`: mitgelieferte Umschaltung (Nipple-Modifier, Spaltentasten).

Die Deltas hängen am Change `software-device-banks` und werden als neue
Requirements (ADDED) geführt; der Change `software-device-banks` MUSS vor dem
Archivieren dieses Changes archiviert sein.

## Impact

- `ma2pi/graph/nodes/effects.py`, `ma2pi/graph/standard.py`,
  `ma2pi/graph/runtime.py`/`sinks.py` (Wirkung), `ma2pi/feedback/indicator.py`
  und `service.py` (Halten statt Ablauf), `ma2pi/daemon.py` (Verdrahtung).
- `config.toml` (Nipple als Modifier, 15 Spaltenzeilen), Tests, Goldens,
  README, `docs/configuration.md`.
- Wiring-Editor: neuer Knoten erscheint automatisch über den Knotenkatalog;
  Vorlage „Bank per Modifier + Taste“ erhält den Anzeige-Knoten.
- Live-Konfiguration auf dem Pi muss per Patch umgestellt werden
  (`mapping.modifiers`, `mapping.keys`, `mapping.bank_select`).
- Nicht Teil dieses Changes: Fader und Encoder als Auswahl, mehrere Modifier,
  Editor-Hilfe zum Erzeugen der Spaltenzeilen.
