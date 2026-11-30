# Design

## Context

Ist-Stand (Change `software-device-banks`, gemergt, Live-Test teilweise
bestätigt):

- `[mapping.bank_select]` hat einen `modifier` (Control aus
  `[mapping.modifiers]`) und `assign`-Zeilen `control → device, bank`. Die
  Prüfung (`config/mapping/bank_select.py`) verlangt nur, dass das Control in
  einem Profil vorkommt; es darf auch ein Control des Zielgeräts selbst sein.
- `compile_bank_select` (`graph/standard.py`) macht je assigniertem Control
  einen `input.control` (`consume`), eine `route.switch` auf `bank_modifier.held`
  und `bank.select`. Ohne gehaltenen Modifier läuft die Taste über
  `mapping.default` in Playback-Router und Mapping.
- Das Feedback blinkt die Spalte der aktiven Bank nach einem Wechsel für
  `bank_indicator_ms` (`feedback/indicator.py`, `_start_overlay`, Ablauf in
  `_expire_overlays`).
- Live läuft MA + U1–U4; der Bediener findet das Aufleuchten für 800 ms gut,
  wünscht sich aber die Umschaltung am ENC selbst.
- `asl_button_3` ist heute eine Taste mit `hardkey = "NIPPLE"` (Tipp = Klick,
  nach `hardkey_hold_threshold` wird es ein Halten). Als Eintrag in
  `[mapping.modifiers]` wird der Hardkey sofort gehalten, wie bei MA. Die
  Automatik der Nipple-LED (`nipple_control = auto`) findet Modifier und Tasten.

## Goals / Non-Goals

**Goals:**

- Nipple halten, aktive Bank an der Spalte sehen, mit einer Taste der Spalte
  wechseln.
- Die Anzeige bleibt, solange der Modifier gehalten wird, und folgt dem Wechsel.
- Wechsel ohne Modifier (Web-UI, Hardware-Wechsel) zeigen weiter `bank_indicator_ms`.

**Non-Goals:**

- Fader und Encoder als Auswahl; mehrere Modifier gleichzeitig.
- Neue Config-Schlüssel für Spaltenmuster (`{n}`); die 15 Zeilen stehen
  ausgeschrieben in der Config.
- Editor-Hilfe, die die Zeilen erzeugt.

## Decisions

### D1: Spaltentasten sind gewöhnliche `assign`-Zeilen

`mc_row1_n`, `mc_row2_n`, `mc_row3_n` (n = 1–5) jeweils → `midicraft-enc`, Bank n,
zusätzlich U1–U4 → Bank 1–4. Kein neuer Parser, keine neue Semantik. Wirkung: Die
15 Executor-Tasten gehen künftig durch `input.control` → `route.switch` →
`mapping.default`. Ohne Modifier verhalten sie sich wie bisher.

*Alternative:* Spaltenmuster `mc_row{r}_{n}` in der Config. Mehr Parser, mehr
Katalog und UI; bringt gegenüber 15 Zeilen wenig. Verworfen.

### D2: Nipple wird Modifier statt Taste

`asl_button_3 = { hardkey = "NIPPLE" }` unter `[mapping.modifiers]`, der
Eintrag unter `[mapping.keys]` entfällt. `[mapping.bank_select] modifier =
"asl_button_3"`. Einzelner Modifier bleibt (`BankSelectSettings.modifier` ist ein
String). MA schaltet keine Bänke mehr.

Hat der Modifier einen Hardkey, übersetzt der Standard-Graph ihn als
`input.hardkey` statt `input.control`. Damit gilt **jedes** Control, das diesen
Hardkey sendet, als Modifier: die rechte ASL-Taste und die Cherry-Taste `target`
(◎, `[mapping.keys] target = { hardkey = "NIPPLE" }`) halten die Bank-Anzeige
und schalten gleich, ohne dass `modifier` mehrere Werte kennen muss.

### D3: Neuer Knoten `bank.indicator`, Halten statt Ablauf

Ausgangsknoten „Bank-Anzeige halten“ mit Parameter `device` und Eingang `in`
(bool). Wahr: `emit(Effect("bank_indicator", (owner, device, True)))`; falsch
oder Graph-Tausch/-Stopp: `held = False`. Die Senke `bank_indicator(owner,
device, held)` ruft `ExecutorFeedback.hold_bank_indicator(owner, device, held)`.
Der Knoten ist pegelgesteuert, nicht flankengesteuert, und nicht von der
Wirkungsbremse abhängig (er löst nichts aus, was nach einem Tausch fehlen
dürfte); beim Tausch beendet `release_owners` die Anzeige.

*Alternative:* `control_hook` des Mapping. Der Hook hat genau einen Abnehmer (LED-
Bindungen) und umgeht den Graphen, den der Bediener bewusst als Architektur
gewählt hat. Verworfen.

### D4: Feedback — gehaltene Anzeige

`Overlay.until` bekommt `None` für „gehalten“. `bank_changed` startet bei
gehaltener Anzeige keinen zeitlich begrenzten Ablauf, sondern zeichnet die Spalte
der neuen aktiven Bank neu (gleicher Weg wie `_start_overlay`, ohne Ablauf).
`hold_bank_indicator(.., False)` beendet das Overlay wie ein Ablauf: jede LED
kehrt zu `_desired` zurück. Mehrere Halter desselben Geräts (zwei Graphen)
zählen mit; die Anzeige endet, wenn der letzte loslässt. `bank_indicator_ms = 0`
schaltet auch die gehaltene Anzeige ab. Ein Neuladen der Konfiguration beendet
Halter (`set_config` leert Overlays heute schon).

### D5: Standard-Graph

`add_bank_select` hängt mit Modifier je **Gerät** (nicht je Zeile) einen Knoten
`bank_indicator<k>` (`bank.indicator`, `device=<dev>`) an `bank_modifier.held`.
Ohne Modifier gibt es keine gehaltene Anzeige. Die Wiring-Vorlage „Bank per
Modifier + Taste“ bekommt denselben Knoten.

## Risks / Trade-offs

- [Risiko] Die 15 Executor-Tasten laufen über die Weiche im Graph. Der Pfad ist
  für U1–U4 erprobt, aber nicht für schnelles Tippen auf Exec 101/102.
  *Mitigation:* Live-Test mit schnellen Tipps vor und nach der Umstellung; bei
  Verzug nur Reihe 3 oder Rollback der Zeilen.
- [Risiko] Nipple als Modifier hält den Hardkey sofort statt erst nach
  `hardkey_hold_threshold`; ein kurzer Tipp verhält sich evtl. anders an der onPC.
  *Mitigation:* Live prüfen (Nipple allein, Nipple + Encoder); Rückbau über
  `mapping.keys`.
- [Trade-off] Nipple wird bei jeder Umschaltung an die onPC gesendet (wie MA bisher).
- [Trade-off] Losgelassene Nipple vor der Spaltentaste lässt deren Release an
  die MA laufen (kein Press davor); harmlos, gilt heute auch für U1–U4.
- [Trade-off] Banken 6–16 sind nur über U1–U4 (1–4) oder den Graphen/Web-UI
  erreichbar, nicht über Spaltentasten (fünf Spalten).
- [Risiko] Reihenfolge: dieser Change nutzt Requirements des noch nicht
  archivierten `software-device-banks`. *Mitigation:* zuerst archivieren.

## Migration Plan

1. Umsetzen in der Reihenfolge der Tasks.
2. Deploy auf den Pi; Live-Config per Patch umstellen: `mapping.modifiers`
   um `asl_button_3` ergänzen, `mapping.keys.asl_button_3` entfernen,
   `mapping.bank_select` neu setzen (Arrays werden ersetzt).
3. Live-Test: Nipple halten → Spalte leuchtet; Spaltentaste → Bank wechselt und
   Spalte wandert; Nipple los → Executor-LEDs; schnelle Tipps auf 101/102; Nipple
   allein und mit Encoder wie bisher.
4. Rollback: `mapping.bank_select` auf MA + U1–U4 zurücksetzen,
   `asl_button_3` wieder unter `mapping.keys`.

## Live-Test

Am 30.11.2026 am ENC bestätigt (Betreiber): Nipple halten lässt die Spalte der
aktiven Bank dauerhaft leuchten; eine Spaltentaste wechselt die Bank und die
Spalte wandert mit; nach dem Loslassen zeigen wieder die Executor-LEDs. Nipple
+ U1–U4 schaltet Bank 1–4. Schnelle Tipps auf Exec 101/102 kommen an. Nipple
allein und Nipple + Encoder verhalten sich wie vorher.
