# Design

## Context

Der Daemon empfängt OSC auf `osc.port` (Default 8000) und baut grandMA2-
Ethernet-MSC in `ma2pi/osc/msc.py` (`GMA\0MSC\0`, SysEx, Unicast). Broadcast
wird dort abgelehnt. Die Oberfläche hat einen Tab OSC mit Faltungen für MSC
und Befehlszeile. Siehe proposal.md für den Anlass.

## Goals / Non-Goals

**Goals:**

- Eingang und Ausgang getrennt schalten, ohne Neustart.
- Dieselben MSC-Pakete lesen, die der Pi schon schreibt, und daraus OSC 1.0
  an eine Zielliste senden. Broadcast ist dort erlaubt.
- Freie OSC-Adressen über eine Executor-Seite, die ein Makro mit Goto trifft.

**Non-Goals:**

- MSC zur Konsole als Broadcast. Web-Remote-Playback als OSC-Quelle.
  Set, Timed-Go-Zeiten, Fire, MidiNote. Neue Dialekte. MCP für den Ausgang.

## Decisions

### 1. Eigener UDP-Empfänger

Gewählt: ein zweiter Socket nur für den Ausgang, Default-Port 6005, Bereich
6000–6100, weil die Konsole MSC-Out nur dort hin schicken kann. Der
OSC-Empfänger bleibt auf 8000. Der MSC-Versand zur Konsole bleibt auf dem
Zielport von `osc.msc` (Default 6004).

Alternative: derselbe Socket wie der OSC-Empfänger. Verworfen, weil MSC und
OSC verschiedene Pakete sind und die Konsole den MSC-Port nicht frei wählen
kann.

### 2. Paket lesen, wo es gebaut wird

Gewählt: `ma2pi/osc/msc.py` bekommt die Umkehrung von `packet_for`. Header,
Länge und SysEx werden geprüft. Go, Stop, Resume und Off liefern Cue und,
wenn vorhanden, Executor und Seite. Set, Timed Go und Fire liefern nichts
nach außen.

Alternative: die Web-Remote-Sitzung beobachten. Verworfen, weil der Operator
MSC Out schon einschalten kann und Cue plus Executor dort vollständig stehen.

### 3. Dieselben Adressen, rückwärts

Gewählt: QLab `start`, `stop`, `resume` und Cue-Nummer `go`, `stop`, `off`,
mit oder ohne `/exec/<executor>.<seite>`. Die kurze Form ohne
`/workspace/…`, weil der Pi die Workspace-Kennung nicht kennt. Resume nur
für QLab. Off nur für Cue-Nummer. Stehen beide Dialekte an, gehen beide
Nachrichten raus.

Alternative: QLab-`/pause` für MSC Stop. Verworfen, weil der Eingang Pause
und Stop schon beide auf MSC Stop legt und Stop die eindeutigere Rückübersetzung
ist.

### 4. Ziele und Broadcast

Gewählt: `[[osc.out.targets]]` mit Host und Port (1–65535). Jede übersetzte
Nachricht geht an jedes Ziel. Für eine Broadcast-Adresse setzt nur dieser
Versand `SO_BROADCAST`. Ein Fehler an einem Ziel bricht die anderen nicht ab.
Leere Liste ist gültig und sendet nicht.

Alternative: ein einzelner Host wie `osc.msc.host`. Verworfen, weil der
Ausgang mehrere Zuspieler und ein Netz-Ziel gleichzeitig treffen können soll.

### 5. Sonderzeile pro Executor

Gewählt: `[[osc.out.messages]]` mit `executor` in Konsolennotation
`Seite.Executor` (`11.2` ist Seite 11, Executor 2) und einer OSC-Adresse.
Jedes Go, Stop und Off geht in den Dialekt. Nur Go auf genau diesem
Executor schickt stattdessen die gespeicherte Adresse, ohne Argumente.
Stop und Off bleiben beim Dialekt. Ohne Executor im Paket bleibt die Liste
ungenutzt, MSC Out der Konsole steht dafür auf Exec.Page.

Alternative: eine reservierte Seite, deren Cue-Nummer die Adresse wählt.
Verworfen, weil die Konsole Go auf den Executor schon selbst schickt und
die Zeile nur der Sonderfall sein soll.

### 6. Oberfläche

Gewählt: im bestehenden Tab zwei Bereiche, Eingang und Ausgang, jeder mit
eigenem An-Schalter. Der Eingang behält die jetzigen Faltungen. Der Ausgang
zeigt Lauschport, Dialekt, Art, Zielliste und Sonderzeilen. Ein Hinweis
nennt die Dialekt-Übersetzung und Exec.Page. Gleicher Lauschport und
MSC-Zielport warnen, bleiben aber speicherbar.

### 7. Laufzeit

Gewählt: Apply öffnet, schließt oder stellt den Socket um, wie der Empfänger.
Dry-Run protokolliert und sendet kein OSC-UDP. Das Aktivitätslog nutzt die
Quelle `osc` und nennt Adresse und Ziel. Keine neue Abhängigkeit.

## Risks / Trade-offs

- [Konsole sendet auf demselben Port, auf dem der Pi MSC hinschickt] → Default
  6005 gegen 6004, Hinweis in der Oberfläche, kein Rücksenden von MSC.
- [Ein Executor ist schon im Stück belegt] → die Zeile gilt nur für Go.
  Stop und Off auf demselben Executor bleiben die Cue.
- [QLab unterscheidet Pause und Stop, MSC nicht] → Rückweg ist `/stop`.
- [Broadcast trifft jede Station im Netz] → nur wenn der Operator die Adresse
  einträgt. Der MSC-Weg zur Konsole bleibt Unicast.

## Migration Plan

Fehlendes `[osc.out]` ist aus. Bestehende `[osc]`-Dateien bleiben gültig.
Rollback ist der vorherige Commit. Die Konsole stellt MSC Out selbst ein.
Der Pi schreibt dort nichts.

## Open Questions

Keine. Port, Dialekte, freie Seite und Broadcast sind in den Specs festgelegt.
