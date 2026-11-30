# executor-playback Specification

## Purpose

Bildet Tasten- und Wertereignisse aus `ma2pi` auf Executor-Buttons und -Fader
der grandMA2 ab und sendet dafür `playbacks_userInput`-Frames über den Web
Remote.

## Requirements

### Requirement: Playback-Ziele in der Konfiguration

Die Konfiguration SHALL je logischem Control ein optionales Playback-Ziel mit
`page`, `executor`, `kind = "button"|"fader"` und bei Buttons `button = 1..3`
erlauben. `page` MUST eine Ganzzahl ab 1 oder der Wert `"current"` sein;
`executor` MUST ganzzahlig und mindestens 1 sein; `button` MUST nur bei
`kind = "button"` angegeben werden.

#### Scenario: Gültiges Button-Ziel

- **WHEN** ein Control auf `page = 2`, `executor = 7`, `kind = "button"` und
  `button = 1` abgebildet ist
- **THEN** wird die Konfiguration akzeptiert und das Ziel bleibt bis zum
  nächsten Konfigurationstausch aktiv

#### Scenario: Gültiges Fader-Ziel

- **WHEN** ein Control auf `page = 1`, `executor = 3` und `kind = "fader"`
  abgebildet ist
- **THEN** wird die Konfiguration akzeptiert, ohne dass ein Button angegeben
  werden muss

#### Scenario: Aktuelle Master-Page als Ziel

- **WHEN** ein Control auf `page = "current"`, `executor = 3` und
  `kind = "fader"` abgebildet ist
- **THEN** wird die Konfiguration akzeptiert und das Ziel folgt der jeweils
  aktiven Master-Page

#### Scenario: Ungültiges Playback-Ziel

- **WHEN** `page` weder `"current"` noch eine Ganzzahl ab 1 ist, `executor`
  kleiner als 1 ist, `kind` unbekannt ist oder ein Fader-Ziel einen `button`
  angibt
- **THEN** lehnt `ma2pi` die Konfiguration mit einer Meldung ab, die Control
  und fehlerhaftes Feld nennt, und behält die aktive Konfiguration bei

### Requirement: Playback auf der aktuellen Master-Page

Ein Playback-Ziel mit `page = "current"` SHALL `pageIndex = -1` senden. Damit
adressiert die MA den Executor auf der aktuell aktiven Master-Page, ohne dass
`ma2pi` für die Eingabe die Page kennen muss. Ein Seitenwechsel auf der MA MUST
ohne Konfigurationsänderung wirksam werden. Das optionale Executor-Feedback MUST
Antworten auf `pageIndex = -1` dem Ziel `"current"` zuordnen und dem
Seitenwechsel folgen; die tatsächliche Master-Page muss dafür nicht bekannt
sein, denn die MA liefert sie in der Antwort nicht mit.

#### Scenario: Button auf der aktuellen Page

- **WHEN** ein Button-Ziel `page = "current"` und `executor = 3` hat und
  gedrückt wird
- **THEN** enthält der Frame `pageIndex = -1` und `execIndex = 2`

#### Scenario: Fader auf der aktuellen Page

- **WHEN** ein Fader-Ziel `page = "current"` und `executor = 5` hat und bewegt
  wird
- **THEN** enthält der Frame `pageIndex = -1` und `execIndex = 4`

#### Scenario: Seitenwechsel auf der MA

- **WHEN** die MA zwischen zwei Eingaben auf eine andere Master-Page wechselt
- **THEN** adressiert die nächste Eingabe weiterhin `pageIndex = -1` und wirkt
  auf den Executor der dann aktiven Page

### Requirement: Tastenereignisse auf Executor-Buttons

Ein Tastenereignis auf ein Ziel mit Transport `web` SHALL bei gedrückter Taste
einen `playbacks_userInput`-Frame mit `pressed = true` und `released = false`
senden und beim Loslassen einen Frame mit `pressed = false` und
`released = true`. Page, Executor und Button MUST von 1-basiert auf 0-basiert
umgerechnet werden; die Reihenfolge von Press und Release MUST erhalten bleiben.
Ziele mit Transport `midi` MUST stattdessen über den MIDI-Remote-Ausgang gehen.

#### Scenario: Executor-Button drücken

- **WHEN** ein Control mit Button-Ziel und Transport `web` den Wert 1 liefert
- **THEN** sendet `ma2pi` genau einen Frame mit `execIndex = executor - 1`,
  `pageIndex = page - 1`, `buttonId = button - 1`, `pressed = true` und
  `released = false`

#### Scenario: Executor-Button loslassen

- **WHEN** dasselbe Control den Wert 0 liefert
- **THEN** sendet `ma2pi` genau einen Frame mit `pressed = false` und
  `released = true`

#### Scenario: Zweiter oder dritter Executor-Button

- **WHEN** das Ziel `button = 2` oder `button = 3` angibt
- **THEN** enthält der Frame `buttonId = 1` beziehungsweise `buttonId = 2`

#### Scenario: Button-Ziel mit Transport midi

- **WHEN** ein Control mit Button-Ziel und Transport `midi` den Wert 1 liefert
- **THEN** sendet `ma2pi` keinen `playbacks_userInput`-Frame, sondern ein
  Note-On auf der Adresse des Ziels

### Requirement: Wertereignisse auf Executor-Fader

Ein Wertereignis SHALL als `playbacks_userInput`-Frame mit `faderValue`
zwischen 0.0 und 1.0 und `type = 1` gesendet werden. Mehrere Werte für dasselbe
Ziel MUST zu einem einzigen, noch nicht gesendeten Frame zusammengefasst
werden, bei dem der zuletzt empfangene Wert gewinnt.

#### Scenario: Fader bewegen

- **WHEN** ein Control mit Fader-Ziel den normalisierten Wert 0.5 liefert
- **THEN** sendet `ma2pi` einen Frame mit `faderValue = 0.5`, `type = 1`,
  `execIndex = executor - 1` und `pageIndex = page - 1`

#### Scenario: Schnelle Faderbewegung

- **WHEN** dasselbe Fader-Ziel innerhalb eines Sendezyklus mehrere Werte
  empfängt
- **THEN** wird höchstens ein Frame mit dem zuletzt empfangenen Wert gesendet
  und kein Zwischenwert nachgereicht

#### Scenario: Unveränderter Wert

- **WHEN** ein Fader-Ziel denselben Wert erneut empfängt, der zuletzt gesendet
  wurde
- **THEN** sendet `ma2pi` keinen weiteren Frame

### Requirement: Vorrang der Playback-Ziele

Ein Control mit Playback-Ziel SHALL dieses Ziel adressieren und nicht zusätzlich
über die bestehende Tasten- oder Encoder-Zuordnung verarbeitet werden. Controls
ohne Playback-Ziel MUST unverändert an die bestehende Zuordnung gehen.

#### Scenario: Control mit Playback-Ziel

- **WHEN** ein Control sowohl ein Playback-Ziel als auch eine Tasten-Zuordnung
  besitzt
- **THEN** sendet `ma2pi` ausschließlich Executor-Eingaben (Executor-Frames oder
  MIDI-Nachrichten je nach Transport) und keine Hardkey- oder Command-Frames

#### Scenario: Control ohne Playback-Ziel

- **WHEN** ein Control keine Playback-Zuordnung besitzt
- **THEN** verhält es sich wie bisher und wird über Hardkey, Command oder
  Encoder verarbeitet

### Requirement: Beschleunigte Werte auf Executor-Fadern

Der Playback-Router SHALL bei einem Fader-Ziel mit `accelerated = true` den
virtuellen Wert nach der Wert-Beschleunigung vor Klemmung und Deduplizierung
senden. Ein Control mit `kind = "fader"` oder `kind = "poti"` MUST den
Rohwert senden, auch beim Bankwechsel. Ein absoluter Encoder ohne
`accelerated` MUST den Rohwert senden, solange diese Bank keinen
übernommenen Wert hat. Button-Ziele MUST unberührt bleiben. Der
Zustand MUST je Gerät, Bank und Control getrennt geführt werden.

#### Scenario: Zwei Encoder mit unterschiedlicher Geschwindigkeit

- **WHEN** zwei beschleunigte Encoder gleichzeitig bewegt werden, einer langsam
  und einer schnell
- **THEN** wird nur der schnell bewegte Encoder verstärkt und beide behalten
  ihren eigenen virtuellen Wert

#### Scenario: Beschleunigter Wert wird geklemmt

- **WHEN** die verstärkte Änderung den Wert 1.0 überschreitet
- **THEN** enthält der gesendete Frame `faderValue = 1.0`

#### Scenario: Kein doppelter Frame

- **WHEN** die Beschleunigung denselben Wert ergibt, der zuletzt für dieses Ziel
  gesendet wurde
- **THEN** sendet `ma2pi` keinen weiteren Frame

#### Scenario: Fader ohne Opt-in

- **WHEN** ein Fader oder ein Potentiometer auf einer anderen Bank einen
  Rohwert sendet, oder ein absoluter Encoder ohne `accelerated` in derselben
  Bank von 0 auf 2/127 gedreht wird
- **THEN** entspricht der gesendete Wert dem normalisierten Rohwert

#### Scenario: Button-Ziel

- **WHEN** ein Control ein Button-Ziel hat
- **THEN** wird die Wert-Beschleunigung nicht angewendet und die bestehende
  Press-/Release-Logik bleibt unverändert

#### Scenario: Bankwechsel verursacht keinen Fader-Sprung

- **WHEN** `mc_encoder_1` auf Bank 1 bei Rohwert `1.0` steht, die Bank auf 2
  wechselt, die Web-Remote für das Ziel der Bank 2 `0.35` meldet und der
  Encoder mit Rohwert `0.2` ankommt
- **THEN** wird `0.2` nicht gesendet und der Wert der Bank 2 ist `0.35`

### Requirement: Zielbindung gehaltener Playback-Buttons

Der Playback-Router SHALL je gedrücktem Button das Ziel `(page, executor, button)`
unter `(device, control)` speichern und beim Loslassen, `DeviceLost` oder
Cleanup genau dieses Ziel freigeben — auch nach einem Bankwechsel. Gehört das
gehaltene Control stattdessen der `MappingEngine`, MUST das Release an diese
weitergereicht werden.

#### Scenario: Release nach Bankwechsel trifft den ursprünglichen Executor

- **WHEN** ein Button auf Bank 1 (`Executor 1`) gedrückt und erst auf Bank 2
  losgelassen wird
- **THEN** sendet `ma2pi` das Release an `Executor 1`

#### Scenario: Bank-Hardkey-Release wird nicht geschluckt

- **WHEN** ein Control auf Bank 2 als Hardkey gedrückt und nach Wechsel auf
  Bank 1 losgelassen wird
- **THEN** erreicht das Release die `MappingEngine` und gibt den Hardkey frei

#### Scenario: Geräteverlust bei gehaltenem Playback-Button

- **WHEN** ein Controller abgezogen wird, während ein Playback-Button gehalten ist
- **THEN** sendet der Daemon das Release für diesen Executor-Button

### Requirement: Re-Synchronisation von Page und Fadern nach Verbindungsverlust

Bricht die MA2-Session ab, SHALL der Playback-Router gemerkte Bank-Seiten und
Fader-Werte verwerfen, damit nach dem Reconnect `Page <ma_page>` und unveränderte
Fader-Endwerte erneut gesendet werden.

#### Scenario: Erneutes Senden nach Reconnect

- **WHEN** während getrennter Verbindung die Bank gewechselt wurde und die
  Session danach wieder steht
- **THEN** wird bei der nächsten Eingabe die MA-Page erneut gesendet

### Requirement: Ungepaartes Loslassen erzeugt keinen Executor-Frame

Trifft für ein Playback-Button-Control ein Loslassen (`value < 0.5`) ein, ohne
dass dafür im `PlaybackRouter` ein aktiver Tastendruck vermerkt ist (etwa nach
Verbindungsverlust, Konfigurations-Cleanup oder Ende eines Lernmodus), MUST der
Router das Ereignis verwerfen, ohne einen `playbackButton`-Release-Frame oder
einen `Page`-Befehl zu senden.

#### Scenario: Physisches Loslassen nach Session-Reset

- **WHEN** eine gehaltene Playback-Taste durch Verbindungsverlust zurückgesetzt
  wurde und der Bediener sie nach dem Reconnect loslässt
- **THEN** sendet `ma2pi` keinen verwaisten Release-Frame an die neue Session

### Requirement: Transport je Playback-Ziel

Ein Playback-Ziel SHALL optional `transport = "midi"|"web"` angeben. Ohne
Angabe MUST ein Button-Ziel `midi` verwenden, wenn `[midi_remote] enabled = true`
gilt, sonst `web`; ein Fader-Ziel MUST ohne Angabe `web` verwenden.
`transport = "midi"` bei `enabled = false` oder bei einem Fader-Ziel MUST die
Konfigurationsprüfung mit Nennung von Control und Feld ablehnen.

#### Scenario: Button-Ziel ohne Angabe

- **WHEN** `[midi_remote] enabled = true` gilt und ein Button-Ziel keinen
  `transport` angibt
- **THEN** gehen seine Tastenereignisse als MIDI-Nachrichten an die MA

#### Scenario: Fader-Ziel ohne Angabe

- **WHEN** `[midi_remote] enabled = true` gilt und ein Fader-Ziel keinen
  `transport` angibt
- **THEN** gehen seine Werte weiter als `playbacks_userInput` mit `faderValue`

#### Scenario: MIDI ohne Ausgang

- **WHEN** ein Ziel `transport = "midi"` angibt und `[midi_remote]
  enabled = false` gilt
- **THEN** lehnt die Konfigurationsprüfung die Konfiguration ab und nennt das
  Control und `transport`

#### Scenario: Fader über MIDI

- **WHEN** ein Fader-Ziel `transport = "midi"` angibt
- **THEN** lehnt die Konfigurationsprüfung die Konfiguration ab und nennt das
  Control und `transport`

### Requirement: Keine Umleitung breiter Executoren bei MIDI

Ein Button-Ziel mit Transport `midi` SHALL unverändert an seinen konfigurierten
Executor gehen, auch wenn dieser Slot von einem breiten Executor verdeckt ist.
Die MA MUST die Umleitung dann selbst vornehmen, mit der Tastenfunktion der
verdeckten Spalte wie bei einer Konsolentaste. Ziele mit Transport `web` MUST
weiter wie bisher auf den führenden Executor umgeleitet werden.

#### Scenario: Verdeckter Slot über MIDI

- **WHEN** Exec 115 auf Page 2 von dem breiten Exec 114 verdeckt ist und ein
  Button-Ziel `page = 2`, `executor = 115`, Transport `midi` gedrückt wird
- **THEN** sendet `ma2pi` die Note der Adresse von 2.115, und die MIDI-Remote
  zeigt auf Executor 115

### Requirement: Button-Ziele auf überdeckten Floating-Slots

Ein Button-Ziel mit Transport `web` auf einem Executor ab 101, der laut
Topologie von einem führenden Executor überdeckt wird, SHALL an den führenden
Executor gesendet werden: `execIndex` ist der führende Executor minus eins, `buttonId` ist 0, weil
die Floating-Kachel nur eine Taste besitzt. Ein Release MUST an dasselbe
aufgelöste Ziel gehen wie der zugehörige Press.

#### Scenario: Knopf auf überdecktem Slot

- **WHEN** Exec 114 auf Page 2 zwei breit ist und ein Button-Ziel mit Transport
  `web` auf Exec 115, `button = 1` gedrückt wird
- **THEN** enthält der Frame `execIndex = 113` und `buttonId = 0`

#### Scenario: Ziel mit Transport midi

- **WHEN** dasselbe Ziel `transport = "midi"` hat
- **THEN** wird es nicht umgeleitet (Requirement „Keine Umleitung breiter
  Executoren bei MIDI“), und die MA behandelt den Slot wie eine Konsolentaste

#### Scenario: Ziel mit höherer Button-Nummer

- **WHEN** ein Button-Ziel auf dem überdeckten Slot `button = 2` angibt
- **THEN** enthält der Frame `buttonId = 0` des führenden Executors

#### Scenario: Release folgt dem Press

- **WHEN** zwischen Press und Release die Topologie wechselt
- **THEN** geht der Release an den Executor, der beim Press gesendet wurde

#### Scenario: Führender Executor selbst

- **WHEN** ein Button-Ziel auf Exec 114 zeigt
- **THEN** enthält der Frame `execIndex = 113`, unverändert

### Requirement: Überdeckte Slots der Fader-Ansicht bleiben adressierbar

Ein Playback-Ziel auf einem Executor bis 100, der von einem führenden Executor
überdeckt wird, MUST unverändert gesendet werden (eigener `execIndex`, eigene
`buttonId`, eigener Fader), weil die MA den überdeckten Slot dort mit eigenen
Buttons und eigenem Fader bereitstellt.

#### Scenario: Button auf überdecktem Fader-Slot

- **WHEN** Exec 3 auf Page 3 zwei breit ist und ein Button-Ziel auf Exec 4,
  `button = 3` gedrückt wird
- **THEN** enthält der Frame `execIndex = 3` und `buttonId = 2`

#### Scenario: Fader auf überdecktem Slot

- **WHEN** ein Fader-Ziel auf den überdeckten Slot Exec 4 zeigt und bewegt wird
- **THEN** enthält der Frame `execIndex = 3` und den Wert des Ziels

### Requirement: Übernahme absoluter Encoder beim Bankwechsel

Ein absoluter Encoder (`kind = "encoder"`) mit Fader-Ziel SHALL beim Wechsel
der aktiven Bank den Faderwert der Web-Remote für dieses Executor-Ziel
übernehmen und keinen Frame senden. Die Rohposition MUST der Nullpunkt werden.
Die nächste Änderung MUST nur die Differenz seit dem Nullpunkt auf diesen Wert
addieren, mit dem bestehenden Multiplikator oder 1:1.

#### Scenario: Bankwechsel sendet nichts

- **WHEN** die aktive Bank wechselt und kein neuer Rohwert eintrifft
- **THEN** sendet `ma2pi` keinen Fader-Frame für den Encoder

#### Scenario: Rückkehr läuft vom übernommenen Wert weiter

- **WHEN** die Web-Remote für Bank 1 den Wert 0.4 meldet, der Encoder auf
  Bank 2 bis Rohwert 0.9 gedreht wurde und auf Bank 1 der Rohwert um 1/127 steigt
- **THEN** liegt der gesendete Wert bei 0.4 plus dieser einen Schritt und nicht
  bei 0.9

#### Scenario: Encoder ohne Beschleunigung übernimmt ebenfalls

- **WHEN** ein absoluter Encoder ohne `accelerated` auf Bank 1 den Wert 0.4
  gespeichert hat und nach einem Bankwechsel der Rohwert um 1/127 steigt
- **THEN** ist der gesendete Wert 0.4 plus 1/127

#### Scenario: Nachricht des Bankwechsels setzt den Fader nicht

- **WHEN** die Nachricht, die den Wechsel auf eine Bank mit gespeichertem Wert
  0.4 auslöst, selbst den Rohwert 0.9 trägt
- **THEN** wird 0.9 nicht gesendet und 0.9 ist der neue Nullpunkt

#### Scenario: Wert noch nicht gemeldet

- **WHEN** die Bank wechselt und die Web-Remote für das Executor-Ziel noch
  keinen Faderwert geliefert hat
- **THEN** sendet der Encoder keine Knopfposition

#### Scenario: Fader und Poti behalten die Position

- **WHEN** ein Fader oder ein Potentiometer nach einem Bankwechsel den Rohwert
  0.8 sendet und die vorige Bank einen anderen Wert hatte
- **THEN** ist der gesendete Wert 0.8

### Requirement: Begrenzter Fader-Warte-Puffer

Der Playback-Router MUST wartende Encoder-Bewegungen je Ziel begrenzen (Deckel
oder Timeout) und bei Verbindungsverlust verwerfen. Meldet die Konsole einen
Executor nie, MUST NOT eine unbegrenzte Warteliste wachsen oder eine
Endlosschleife aus Anfragen entstehen.

#### Scenario: Verbindungsverlust leert Wartende

- **WHEN** die MA2-Session abbricht, während Encoder-Bewegungen auf einen
  unbekannten Fader warten
- **THEN** verwirft der Router die wartenden Bewegungen und fordert nach dem
  Reconnect frisch an

#### Scenario: Nie gemeldeter Executor

- **WHEN** die Konsole einen Executor dauerhaft nicht meldet und der Bediener
  weiter dreht
- **THEN** bleibt die Warteliste begrenzt (älteste Bewegungen fallen heraus oder
  veralten), und es entsteht keine unbegrenzte Anfrage-Schleife

#### Scenario: Begrenztes Replay

- **WHEN** der Fader-Wert nach begrenztem Warten eintrifft
- **THEN** replayt der Router höchstens die behaltenen Bewegungen und emittiert
  den Endwert

### Requirement: Abgelaufener Fader-Wait sendet nichts

Läuft die Warte auf einen noch nicht gemeldeten Executor-Fader ab, MUST der
Router diese Bewegung verwerfen. Weitere Bewegungen desselben Ziels MUST NOT
einen Fader-Frame aus der Knopfposition senden und MUST NOT eine neue
Anfrage-Schleife starten, bis ein Faderwert eintrifft oder das Ziel neu
übernommen wird.

#### Scenario: Weiterdrehen nach Ablauf

- **WHEN** ein absoluter Encoder auf einen Executor wartet, die Konsole keinen
  Faderwert liefert, die Warte abläuft und der Encoder auf derselben Bank
  weiterbewegt wird
- **THEN** sendet `ma2pi` keinen Fader-Frame und startet keine neue Folge von
  Fader-Anfragen

#### Scenario: Später Wert wird zur Basis

- **WHEN** der Faderwert erst nach Ablauf der Warte eintrifft und der Encoder
  danach um einen Schritt steigt
- **THEN** geht der gesendete Wert vom gemeldeten Konsolenwert aus und nicht
  von der Knopfposition der abgelaufenen Warte

#### Scenario: Wert kommt vor Ablauf

- **WHEN** die Konsole den Faderwert liefert, bevor die Warte abläuft
- **THEN** übernimmt der Router den gemeldeten Wert und die noch behaltenen
  Bewegungen, und die abgelaufene Warte wird nicht nachträglich gesendet
