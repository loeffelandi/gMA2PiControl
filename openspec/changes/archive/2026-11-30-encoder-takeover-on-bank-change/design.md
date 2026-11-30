# Design

## Context

Siehe `proposal.md`. Heute setzt `ValueAccelerator.apply` den virtuellen Wert
beim ersten Ereignis eines Tripels `(Gerät, Bank, Control)` auf den Rohwert.
`PlaybackRouter.handle` schickt diesen Wert als `faderValue`. Ein absoluter
Encoder ohne `accelerated` umgeht den Accelerator und schickt jeden Rohwert.
`bank_changed` sendet nur die MA-Page. `Banks.retag` ruft die Listener
synchron auf, bevor `handle` das auslösende Ereignis sieht. Ein Software-Wechsel
über `Banks.set` läuft ohne Wertereignis.

Die Playbacks-Antwort der Web-Remote trägt den Faderstand bereits:
`executorBlocks[].fader.v` ist 0..1 (gemessen in `tests/fixtures/playbacks`).
Der Parser wirft das Feld weg und meldet dem Graphen `fader=0.0`.

## Goals / Non-Goals

**Goals:**

- Absoluter Encoder, Fader-Ziel: Bankwechsel setzt den Wert auf `fader.v` des
  Executor-Ziels und verankert den Rohwert. Die nächste Drehung nutzt die
  bestehende Beschleunigung.
- Beschleunigung und 1:1 in derselben Bank bleiben, einschließlich der
  bestehenden Tests zum ersten Besuch einer Bank.

**Non-Goals:**

- Relativmodus am Gerät, `relative-encoder`, Tasten.
- Fader (`kind = "fader"`) und Potentiometer (`kind = "poti"`). Sie haben
  Anschläge, die Rohposition bleibt der Wert.
- Die Beschleunigungskurve ändern.
- Controls, die der Graph verbraucht, bevor sie den Router erreichen.

## Decisions

### Faderstand aus der Playbacks-Antwort

`parse_playbacks` liest `fader.v` des Executor-Blocks, der zum Ziel-Executor
gehört, und behält den letzten Wert je `(page, executor)`. Beim Bankwechsel
setzt der Router den Wert jedes absoluten Encoder-Ziels der neuen Bank darauf
und verankert die letzte Rohposition. Es wird kein Frame gesendet. Fehlt der
Wert, wird der Fader-Block dieser Executoren angefragt. Bis die Antwort da
ist, geht keine Knopfposition hinaus. Drehungen dazwischen zählen ab dem
Nullpunkt des Wechsels und werden auf den gemeldeten Wert addiert, sobald er
da ist. Kurve, Fenster und Multiplikator bleiben unangetastet.

Alternative: den zuletzt selbst gesendeten Wert nehmen. Der kennt Cues und
Bewegungen an der onPC nicht. Der Nutzer will den Stand der Web-Remote.

### Dieselbe Wertstrecke für jeden absoluten Encoder

Jeder Fader-Wert eines Controls mit `kind = "encoder"` läuft durch den
Accelerator. Ohne `accelerated` ist der Multiplikator 1 und die
Einhol-Rechnung zur Knopfposition bleibt aus. Der gesendete Wert bleibt in
0..1, ein MIDI-Ende bei 0 oder 127 gilt dabei nicht als mechanischer Anschlag:
Encoder drehen endlos. Die bestehende Einhol-Rechnung beschleunigter Encoder
bleibt, solange `accelerated = true` ist. Fader und Potis betreten diese
Strecke nicht und senden den Rohwert, auch nach einem Bankwechsel.

Alternativen: nur beschleunigte Encoder umstellen. Encoder 2–5 sind nicht
beschleunigt und würden bei jedem Wechsel weiter auf die Position springen.
Eigene Zustandsstruktur neben dem Accelerator. Dann gäbe es zwei Stellen für
Nullpunkt und Klemmung.

### Nullpunkt und Schlucken getrennt nach der Art des Wechsels

Der Router merkt sich je `(Gerät, Control)` die letzte Rohposition und die
Bank des letzten Wertereignisses.

`bank_changed` bei geändertem `active` verankert vorhandene Zustände der neuen
Bank auf diese Rohposition und sendet nichts. Liegt der Aufruf in einem
markierten Eingabedurchlauf (`retag` vor `handle`), schluckt `handle` das
auslösende Wertereignis: dessen Rohwert wird der Nullpunkt, es entsteht kein
Frame. Ein Software-Wechsel liegt außerhalb dieses Durchlaufs. Die nächste
Drehung ist eine normale Differenz zum schon gesetzten Nullpunkt.

`reanchor` ändert nur `last_raw` und nur, wenn für das Tripel schon ein Wert
existiert. Fehlt er, bleibt das erste Wertereignis bei „Wert = Rohwert“.

Alternativen: jedes erste Ereignis nach einem Wechsel schlucken. Dann ginge
beim Software-Wechsel die erste Raste verloren. Den Rohsprung als Differenz
anwenden. Dann setzt die auslösende Nachricht mit Rohwert 0.9 den Fader doch
in die Nähe von 0.9.

### Pipeline markiert den Durchlauf

`process_input` markiert den Router für die Spanne von `retag` bis `handle`.
Nur ein `bank_changed` in dieser Spanne macht das folgende Wertereignis zum
Anker. Tests, die `handle` direkt mit einer neuen Bank aufrufen, behandeln
diesen Aufruf wie die auslösende Nachricht: vorhandener Wert bleibt, der
Rohwert wird verankert, nichts wird gesendet. Der bestehende Test „Bank 2
zum ersten Mal, Rohwert 0.2“ bleibt, weil Bank 2 noch keinen Wert hat.

## Risks / Trade-offs

- [Playbacks-Antwort fehlt beim Wechsel] → keine Knopfposition senden, den
  Block anfragen, die Drehung nachreichen.
- [Virtueller Wert und Knopf laufen auseinander] → dasselbe wie heute bei
  Beschleunigung. Der Fader bleibt in 0..1.
- [Graph verbraucht das Encoder-Ereignis] → der Router sieht es nicht. Die
  ENC-Encoder sind Fader-Ziele und werden vom Standard-Graphen nicht
  verbraucht.
- [Verbindungsverlust leert nur den Deduplizier-Cache] → der gespeicherte
  Wert bleibt. Die nächste Drehung sendet ihn wieder, weil der Cache leer ist.
  Kein neues Verhalten.

## Migration Plan

Kein Konfigurationsschritt. Nach dem Ausrollen bleiben die Encoder am Gerät
auf absolut. Ein Rollback ist das vorherige Programm: der erste Wert einer
Bank ist wieder die Rohposition.

## Open Questions

_Keine._
