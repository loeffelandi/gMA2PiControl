# osc-output Specification

## Purpose

Nimmt grandMA2-Ethernet-MSC an und schickt daraus OSC an selbst gewählte
Ziele. Eingang und Ausgang haben getrennte Schalter. Go auf einem
eingetragenen Executor schickt nur die gespeicherte Adresse.

## Requirements

### Requirement: Ausgang aus und an

`osc.out.enabled` SHALL standardmäßig `false` sein. An MUST auf dem
konfigurierten Port lauschen und OSC senden. Aus MUST keinen Socket halten
und nichts senden. `osc.enabled` MUST davon unabhängig bleiben.

#### Scenario: Standard aus

- **WHEN** `[osc.out]` fehlt
- **THEN** lauscht der Ausgang nicht und sendet kein OSC

#### Scenario: Eingang bleibt aus

- **WHEN** nur `osc.out.enabled` an ist
- **THEN** geht kein MSC zur Konsole und der OSC-Empfänger lauscht nicht

#### Scenario: Ausschalten ohne Neustart

- **WHEN** `osc.out.enabled` von an auf aus angewendet wird
- **THEN** schließt der Ausgang den Socket und sendet keine weiteren Datagramme

### Requirement: MSC annehmen

Der Ausgang SHALL grandMA2-Ethernet-MSC als UDP lesen. Default-Port ist
`6005`, der erlaubte Bereich ist 6000 bis 6100. Kaputte Datagramme MUST
verworfen werden, ohne den Daemon zu stören.

#### Scenario: Go kommt an

- **WHEN** der Ausgang an ist und ein gültiges MSC-Go ankommt
- **THEN** wird das Go der Übersetzung zugeführt

#### Scenario: Fremdes UDP

- **WHEN** ein Datagramm kein grandMA2-Ethernet-MSC ist
- **THEN** wird es verworfen und der Ausgang läuft weiter

#### Scenario: Portwechsel

- **WHEN** `osc.out.port` geändert wird, während der Ausgang an ist
- **THEN** lauscht er danach nur noch auf dem neuen Port

### Requirement: Dialekt

`protocols` SHALL `qlab` und `cue` akzeptieren, `mode` SHALL `cue`,
`exec_page` oder `addresses` sein. In `cue` und `exec_page` MUST Go, Stop
und Off in diese Adressen. Resume MUST nur bei `qlab` gesendet werden.
In diesen beiden Modi MUST Set `/exec/{Executor}.{Page}/fader` mit einem
Float von 0 bis 1 senden. Timed-Go-Zeiten und Fire MUST NOT OSC werden.
Pixera, disguise und Resolume MUST NOT mitgeliefert werden.

#### Scenario: QLab Go nur Cue

- **WHEN** `mode` `cue` ist, `protocols` `qlab` enthält und MSC Go für Cue 12 ankommt
- **THEN** geht OSC `/cue/12/start` an jedes Ziel

#### Scenario: QLab Go mit Executor

- **WHEN** `mode` `exec_page` ist und MSC Go für Cue 12 an Executor 5, Seite 1 ankommt
- **THEN** geht OSC `/exec/5.1/cue/12/start` an jedes Ziel

#### Scenario: Cue-Nummer nur Cue

- **WHEN** `mode` `cue` ist, `protocols` `cue` enthält und MSC Go für Cue 12 ankommt
- **THEN** geht OSC `/cue/12/go` an jedes Ziel

#### Scenario: Cue-Nummer mit Executor

- **WHEN** `mode` `exec_page` ist, `protocols` `cue` enthält und MSC Go für Cue 12 an Executor 5, Seite 1 ankommt
- **THEN** geht OSC `/exec/5.1/cue/12/go` an jedes Ziel

#### Scenario: QLab Stop und Resume

- **WHEN** `protocols` `qlab` enthält und MSC Stop oder Resume für Cue 12 ankommt
- **THEN** geht `/cue/12/stop` oder `/cue/12/resume`, im Modus `exec_page` mit dem Präfix `/exec/5.1`

#### Scenario: Cue-Nummer Off

- **WHEN** `protocols` `cue` enthält und MSC Off für Cue 12 ankommt
- **THEN** geht `/cue/12/off`, im Modus `exec_page` mit dem Präfix `/exec/5.1`

#### Scenario: Cue-Nummer kennt kein Resume

- **WHEN** nur `protocols` `cue` gilt und MSC Resume ankommt
- **THEN** geht kein OSC raus

#### Scenario: Fader wird OSC

- **WHEN** `mode` `cue` oder `exec_page` ist und MSC Set für Fader 3 auf Seite 2 bei 45 % ankommt
- **THEN** geht `/exec/3.2/fader` mit dem Float 0.45 an jedes Ziel

### Requirement: Ziele

Jedes Ziel SHALL Host und Port tragen. Dieselbe OSC-Nachricht MUST an jedes
Ziel. Ein fehlgeschlagenes Ziel MUST die übrigen nicht abbrechen. Eine leere
Liste MUST gültig sein und nichts senden.

#### Scenario: Zwei Ziele

- **WHEN** zwei Ziele konfiguriert sind und ein Go übersetzt wird
- **THEN** erhält jedes Ziel dasselbe OSC-Datagramm

#### Scenario: Ein Ziel scheitert

- **WHEN** ein Ziel den Versand ablehnt und ein zweites erreichbar ist
- **THEN** geht das Datagramm an das erreichbare Ziel und der Ausgang läuft weiter

### Requirement: Broadcast

Ein Broadcast-Host SHALL erlaubt sein und MUST das OSC-Datagramm als Broadcast
senden. Der MSC-Versand zur Konsole MUST Unicast bleiben.

#### Scenario: Begrenzter Broadcast

- **WHEN** ein Ziel `255.255.255.255` ist und ein Go übersetzt wird
- **THEN** geht das OSC-Datagramm als Broadcast an den Port dieses Ziels

#### Scenario: MSC zur Konsole

- **WHEN** der Eingang MSC an die Konsole schickt
- **THEN** ist das Ziel kein Broadcast

### Requirement: Executor-Sonderfall

In `cue` und `exec_page` SHALL Go, Stop und Off in den Dialekt übersetzt
werden. Eine Zeile aus `executor` (`Seite.Executor`, Konsole `Executor 11.2`)
und `address` MUST bei Go auf genau diesem Executor nur diese Adresse ohne
Argumente senden. Stop und Off auf demselben Executor MUST beim Dialekt
bleiben. Ohne Executor im Paket MUST die Liste unbenutzt bleiben.

#### Scenario: Go auf einem gemappten Executor

- **WHEN** `executor` `11.2` auf `/panic` zeigt und MSC Go für Executor 2, Seite 11 ankommt
- **THEN** geht nur `/panic` an die Ziele

#### Scenario: Stop bleibt Dialekt

- **WHEN** für Executor 11.2 eine Adresse gespeichert ist und MSC Stop für diesen Executor ankommt
- **THEN** gilt die Dialekt-Übersetzung und nicht die gespeicherte Adresse

#### Scenario: Anderer Executor bleibt Dialekt

- **WHEN** MSC Go für einen Executor ohne Zeile ankommt
- **THEN** gilt die Dialekt-Übersetzung

#### Scenario: Paket ohne Executor

- **WHEN** MSC Go ohne Executor-Seite ankommt
- **THEN** bleibt die Liste unbenutzt und es gilt der Dialekt

### Requirement: Nur Adressen

`mode` `addresses` MUST nur Go auf einem Executor mit gespeicherter Adresse
senden, und zwar diese Adresse ohne Argumente. Jeder andere MSC-Befehl MUST
verworfen werden, einschließlich Fader, Stop, Off, Go ohne Zeile und Go ohne
Executor. Dialekt und Protokoll MUST in diesem Modus unbenutzt bleiben.

#### Scenario: Gemappter Go

- **WHEN** `mode` `addresses` ist, Executor 11.2 auf `/panic` zeigt und MSC Go für Executor 2, Seite 11 ankommt
- **THEN** geht nur `/panic` raus

#### Scenario: Alles andere bleibt liegen

- **WHEN** `mode` `addresses` ist und ein Fader, ein Stop oder ein Go ohne Zeile ankommt
- **THEN** geht kein OSC raus

### Requirement: Dry-Run

Im Dry-Run MUST der Ausgang weiter lesen und übersetzen, aber kein OSC-UDP
senden. Jede Übersetzung MUST protokolliert werden.

#### Scenario: Dry-Run ohne Senden

- **WHEN** der Daemon im Dry-Run läuft und ein MSC-Go übersetzt wird
- **THEN** steht die OSC-Adresse im Log und es geht kein UDP-Datagramm raus

### Requirement: Aktivitätslog

Jede gesendete OSC-Nachricht SHALL im Aktivitätslog mit Quelle `osc`
erscheinen, einschließlich Adresse und Ziel.

#### Scenario: Ausgang sichtbar

- **WHEN** ein Go als `/cue/12/start` an ein Ziel geht
- **THEN** enthält das Aktivitätslog einen Eintrag mit Quelle `osc`, der Adresse und dem Ziel
