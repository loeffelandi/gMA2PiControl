# graph-nodes Specification

## Purpose

Beschreibt den Knotentyp-Katalog der Verdrahtungsgraphen und das Verhalten der
Standardknoten: Eingänge, Zustand und Logik, Weichen, Encoder-Verarbeitung und
Ausgänge. Der Katalog ist die einzige Quelle, aus der die Oberfläche Knoten,
Ports und Parameter darstellt.

## Requirements

### Requirement: Veröffentlichter Knotentyp-Katalog

Der Daemon SHALL unter `GET /api/graph/nodes` alle Knotentypen ausliefern. Je
Typ MUST der Katalog Kennung, Kategorie, Label, Hilfe, Ports (Name, Richtung,
Signaltyp, Pflicht oder optional) und Parameter in der Feldbeschreibung des
Konfigurationskatalogs enthalten. Typen mit veränderlicher Portzahl MUST die
Regel dafür angeben. Geheimnisse MUST NOT enthalten sein.

#### Scenario: Katalog abrufen

- **WHEN** die Oberfläche `GET /api/graph/nodes` aufruft
- **THEN** erhält sie jeden Typ mit Kategorie, Ports samt Signaltyp und Parametern samt Wertebereich

#### Scenario: Neuer Knotentyp

- **WHEN** der Daemon um einen Knotentyp erweitert wird
- **THEN** erscheint er im Katalog mit Ports und Parametern, ohne dass ein Oberflächen- oder Katalogtext von Hand ergänzt wurde

#### Scenario: Katalog und Laufzeit stimmen überein

- **WHEN** die Tests jeden Katalogeintrag mit der Laufzeit abgleichen
- **THEN** besitzt jeder katalogisierte Typ eine Implementierung und jede Implementierung einen Eintrag

### Requirement: Control-Eingang

Der Knoten „Control“ SHALL die Ereignisse eines Controls bereitstellen: für
Tasten `held` (bool), `pressed` und `released` (pulse), für relative Encoder
`delta`, für absolute Controls `value` (number, 0–1). Parameter sind Control,
optional Gerät und Bank sowie `consume`. `held` MUST wahr sein, solange
irgendein passendes Gerät das Control hält.

#### Scenario: Taste gedrückt und losgelassen

- **WHEN** die Taste gedrückt und später losgelassen wird
- **THEN** liefert `pressed` einen Impuls, `held` wird wahr und beim Loslassen liefert `released` einen Impuls und `held` wird falsch

#### Scenario: Encoder gedreht

- **WHEN** ein Encoder um drei Schritte nach rechts gedreht wird
- **THEN** liefert `delta` die Schritte mit positivem Vorzeichen

#### Scenario: Absoluter Fader

- **WHEN** ein absoluter Fader auf die Hälfte geschoben wird
- **THEN** liefert `value` 0,5

#### Scenario: Gerätefilter

- **WHEN** ein Gerät im Knoten eingestellt ist und dasselbe Control an einem anderen Gerät gedrückt wird
- **THEN** reagiert der Knoten nicht

#### Scenario: Port passt nicht zur Art

- **WHEN** der `delta`-Ausgang eines Tasten-Controls verdrahtet wird
- **THEN** lehnt die Validierung die Leitung ab

### Requirement: Hardkey-Auslöser

Der Knoten „Hardkey-Auslöser“ SHALL `held`, `pressed` und `released` jedes
Controls liefern, dessen Mapping den gewählten Hardkey sendet. Er MUST
dieselbe Auflösung verwenden wie die bisherige Automatik für MA und NIPPLE und
sich nach einer Mapping-Änderung ohne Anpassung neu auflösen.

#### Scenario: MA auf einer anderen Taste

- **WHEN** der Hardkey `MA` im Mapping einer anderen Taste zugewiesen wird
- **THEN** folgt der Knoten dieser Taste ohne Änderung am Graphen

#### Scenario: Kein Control sendet den Hardkey

- **WHEN** keine Taste den Hardkey sendet
- **THEN** bleibt `held` falsch und die Konfiguration ist gültig

### Requirement: Executor-Zustand

Der Knoten „Executor-Zustand“ SHALL den Zustand eines Executors der onPC
liefern: `running` (bool), `fader` (number, 0–1), `color` (number,
Palettenindex) und `valid` (bool). Parameter sind Page (fest oder aktuelle
Master-Page) und Executor. Der Daemon MUST den Executor abfragen, solange ein
aktiver Knoten ihn nennt, auch ohne LED-Feedback.

#### Scenario: Executor startet

- **WHEN** der genannte Executor in der onPC gestartet wird
- **THEN** wird `running` innerhalb von zwei Abfrageintervallen wahr

#### Scenario: Rückmeldung auf die eigene Taste

- **WHEN** `running` eine LED speist und eine Taste über „Playback-Taste“ denselben Executor startet
- **THEN** zeigt die LED den Laufzustand, den die onPC zurückmeldet, nicht den Tastendruck

#### Scenario: Keine Verbindung

- **WHEN** die onPC-Verbindung fehlt oder der Executor unbelegt ist
- **THEN** ist `valid` falsch, `running` falsch und `fader` 0

#### Scenario: Abfrage ohne LED-Feedback

- **WHEN** `feedback.enabled = false` gilt und ein aktiver Graph einen Executor-Zustand nutzt
- **THEN** fragt der Daemon diesen Executor trotzdem ab und keine LED des Executor-Feedbacks wird gesetzt

### Requirement: Konstante und Takt

Der Knoten „Konstante“ SHALL einen festen `bool`- oder `number`-Wert liefern.
Der Knoten „Takt“ SHALL im eingestellten Intervall einen `tick` (pulse) und
einen wechselnden `phase`-Pegel (bool) liefern; mit angeschlossenem Eingang
`enable` MUST er nur laufen, solange dieser wahr ist. Das Intervall MUST nach
unten begrenzt sein.

#### Scenario: Blinken

- **WHEN** `enable` wahr ist und das Intervall 500 ms beträgt
- **THEN** wechselt `phase` alle 500 ms

#### Scenario: Takt gestoppt

- **WHEN** `enable` falsch wird
- **THEN** endet der Takt und `phase` ist falsch

#### Scenario: Zu kleines Intervall

- **WHEN** ein Intervall unter dem Minimum gespeichert werden soll
- **THEN** lehnt die Validierung es mit dem gültigen Bereich ab

### Requirement: Logik-Knoten

Die Knoten „Nicht“, „Und“ und „Oder“ SHALL bool-Pegel verknüpfen; „Und“ und
„Oder“ MUST zwei bis acht Eingänge haben. Der Knoten „Vergleich“ SHALL einen
`number`-Eingang gegen einen Schwellwert (gleich, ungleich, kleiner, größer)
in einen bool wandeln. Der Knoten „Flanke“ SHALL aus einem bool die Impulse
`rising` und `falling` bilden.

#### Scenario: Oder zweier Tasten

- **WHEN** eine von zwei verbundenen Tasten gehalten wird
- **THEN** ist der Ausgang wahr und wird erst falsch, wenn beide losgelassen sind

#### Scenario: Flanke

- **WHEN** ein bool von falsch auf wahr wechselt
- **THEN** liefert `rising` genau einen Impuls und `falling` keinen

#### Scenario: Vergleich

- **WHEN** ein Zähler den Wert 2 liefert und der Vergleich auf „gleich 2“ steht
- **THEN** ist der Ausgang wahr

### Requirement: Umschalter

Der Knoten „Umschalter“ SHALL einen bool-Zustand halten, der bei jedem Impuls
am Eingang `toggle` wechselt, durch `set` wahr und durch `reset` falsch wird.
Der Initialwert MUST einstellbar sein. Bei gleichzeitigem `set` und `reset`
in einer Auswertung MUST `reset` Vorrang haben.

#### Scenario: Wechsel

- **WHEN** der Eingang `toggle` zweimal einen Impuls erhält
- **THEN** ist der Ausgang nach dem ersten wahr und nach dem zweiten falsch

#### Scenario: Reset hat Vorrang

- **WHEN** `set` und `reset` in derselben Auswertung ankommen
- **THEN** ist der Ausgang falsch

### Requirement: Zähler und Zyklus

Der Knoten „Zyklus“ SHALL einen ganzzahligen Index zwischen null und der
Anzahl minus eins halten. `next` und `prev` MUST ihn verändern, `reset` auf
den Startwert setzen. Mit `wrap` läuft er am Ende zum anderen Ende über,
ohne `wrap` bleibt er am Rand stehen.

#### Scenario: Auflösung durchschalten

- **WHEN** ein Zyklus mit Anzahl 3 dreimal `next` erhält
- **THEN** liefert er nacheinander 1, 2 und wieder 0

#### Scenario: Ohne Überlauf

- **WHEN** `wrap` aus ist und der Zyklus am Ende ein weiteres `next` erhält
- **THEN** bleibt der Index am Ende

### Requirement: Verzögerung

Der Knoten „Verzögerung“ SHALL einen bool-Pegel um eine einstellbare
Einschalt- und Ausschaltzeit verzögern. Wechselt der Eingang vor Ablauf der
Zeit zurück, MUST der Ausgang unverändert bleiben. Mit nur einer
Einschaltverzögerung entsteht ein Langdruck-Erkenner.

#### Scenario: Langdruck

- **WHEN** eine Taste länger als die Einschaltzeit gehalten wird
- **THEN** wird der Ausgang nach Ablauf der Zeit wahr und beim Loslassen falsch

#### Scenario: Kurzer Druck

- **WHEN** die Taste vor Ablauf der Einschaltzeit losgelassen wird
- **THEN** bleibt der Ausgang falsch

### Requirement: Auswahl und Wertetabelle

Der Knoten „Auswahl“ SHALL aus mehreren Eingängen gleichen Typs anhand eines
Selektors (bool bei zwei, number bei mehr Eingängen) einen als Ausgang
durchreichen. Der Knoten „Wertetabelle“ SHALL einen Index in einen
eingestellten Zahlenwert übersetzen. Ein Index außerhalb der Tabelle MUST den
letzten gültigen Wert behalten.

#### Scenario: Farbe nach Modus

- **WHEN** eine Wertetabelle `[48, 8]` einen Index 1 erhält
- **THEN** liefert sie 8

#### Scenario: Wenn-dann-sonst

- **WHEN** eine Auswahl mit bool-Selektor wahr ist
- **THEN** reicht sie den zweiten Eingang durch, sonst den ersten

### Requirement: Weiche für Zweitbelegung

Der Knoten „Weiche“ SHALL ein Signal anhand eines Selektors an genau einen
von mehreren Ausgängen leiten; die übrigen sind inaktiv. Bei `bool`-Signalen
MUST der gewählte Ausgang beim Drücken bis zum Loslassen gebunden bleiben; bei
`pulse`, `delta` und `number` entscheidet der Selektor im Moment des Werts.
Inaktive bool-Ausgänge sind falsch, inaktive number-Ausgänge behalten ihren
letzten Wert.

#### Scenario: Zweitbelegung durch Ebenen-Taste

- **WHEN** eine Taste X auf eine Weiche geführt wird, deren Selektor die gehaltene Ebenen-Taste ist, mit Ausgang 0 auf Hardkey A und Ausgang 1 auf Hardkey B
- **THEN** sendet X ohne Ebenen-Taste A und bei gehaltener Ebenen-Taste B

#### Scenario: Ebene wechselt bei gehaltener Taste

- **WHEN** X gehalten wird und die Ebenen-Taste währenddessen losgelassen wird
- **THEN** bleibt X an den beim Drücken gewählten Ausgang gebunden und gibt ihn beim Loslassen frei

#### Scenario: Encoder auf zwei Ziele

- **WHEN** ein `delta`-Signal über eine Weiche auf zwei Encoder-Ziele geführt wird
- **THEN** erhält pro Schritt nur das Ziel des aktuellen Selektors den Wert

### Requirement: Skalieren von Encoder-Schritten

Der Knoten „Skalieren“ SHALL ein `delta`-Signal mit einem Faktor
multiplizieren, der als Parameter oder über einen `number`-Eingang kommt. Der
Faktor MUST endlich und ungleich null sein.

#### Scenario: Feine Auflösung

- **WHEN** der Faktor-Eingang 0,25 liefert und der Encoder einen Schritt meldet
- **THEN** erhält der Ausgang 0,25

#### Scenario: Ungültiger Faktor

- **WHEN** der Faktor-Parameter 0 ist
- **THEN** lehnt die Validierung die Konfiguration ab

### Requirement: Encoder-Ziel

Der Knoten „Encoder-Ziel“ SHALL ein `delta`-Signal an einen Attribut-Slot oder
ein festes Attribut leiten. Ein optionaler bool-Eingang `screen` MUST bei
wahr das konfigurierte Screen-Encoder-Ziel des Slots adressieren; ein
optionaler number-Eingang `resolution` MUST die Schritte vor der Beschleunigung
skalieren. Ein Wechsel von `screen` MUST aufgelaufene Schritte vorher als eigenen
Frame senden.

#### Scenario: Screen-Ziel

- **WHEN** `screen` wahr ist und Slot 1 einen Schritt erhält
- **THEN** adressiert der Frame die dem Slot 1 zugeordnete Screen-Encoder-Nummer

#### Scenario: Wechsel zwischen Schritten

- **WHEN** ein Attribut-Schritt aussteht und `screen` vor dem nächsten Schritt wahr wird
- **THEN** werden Attribut- und Screen-Schritt als getrennte Frames gesendet

#### Scenario: Slot ohne Screen-Ziel

- **WHEN** `screen` wahr ist und für den Slot kein Screen-Encoder konfiguriert ist
- **THEN** wird kein Frame gesendet und der Knoten meldet „ohne Ziel“

### Requirement: Encoder-Klick und Auflösung

Der Knoten „Encoder-Klick“ SHALL einen bool-Pegel als Klick des Slot-Encoders
senden und MUST das Ziel (Attribut oder Screen) beim Drücken festhalten. Der
Knoten „Auflösung weiterschalten“ SHALL bei einem Impuls die onPC-Auflösung
des Attributs hinter dem Slot weiterschalten; für Screen-Ziele ist er
wirkungslos.

#### Scenario: Klick bleibt am Ziel

- **WHEN** der Klick mit `screen` wahr gedrückt und `screen` danach falsch wird
- **THEN** wird das Loslassen am Screen-Encoder gesendet

#### Scenario: Auflösung weiterschalten

- **WHEN** der Knoten einen Impuls für Slot 2 erhält
- **THEN** schaltet die onPC die Auflösung des Attributs von Slot 2 weiter

### Requirement: MA-Ausgänge

Der Knoten „MA-Taste“ SHALL einen bool-Pegel als Press und Release des
gewählten Hardkeys senden. Der Knoten „MA-Befehl“ SHALL bei einem Impuls eine
Befehlszeile senden, „Screen-Taste“ den Screen-Shortcut 1–6 auslösen.
Ein unbekannter Hardkey MUST die Validierung ablehnen.

#### Scenario: Taste halten

- **WHEN** der Eingang wahr wird und später falsch
- **THEN** sendet die Konsole Press und Release des Hardkeys

#### Scenario: Befehl

- **WHEN** der Knoten „MA-Befehl“ einen Impuls erhält
- **THEN** wird die konfigurierte Befehlszeile genau einmal gesendet

#### Scenario: Unbekannter Hardkey

- **WHEN** ein Knoten einen nicht existierenden Hardkey nennt
- **THEN** lehnt die Validierung ihn mit Pfad des Parameters ab

### Requirement: Playback-Ausgänge

Der Knoten „Playback-Taste“ SHALL einen bool-Pegel als Press und Release einer
Executor-Taste (Page, Executor, Taste) senden, „Playback-Fader“ einen
number-Wert (0–1) als Faderstellung. Beide MUST denselben Transport wählen wie
ein gleichwertiges Playback-Ziel im Mapping (MIDI-Remote oder Web Remote).

#### Scenario: Executor-Taste

- **WHEN** der Eingang der Playback-Taste wahr und wieder falsch wird
- **THEN** wird die Executor-Taste gedrückt und losgelassen wie bei einem Mapping-Ziel derselben Adresse

#### Scenario: Fader

- **WHEN** der Fader-Eingang 0,75 liefert
- **THEN** steht der Executor-Fader auf 75 %

### Requirement: Standard-Belegung

Der Knoten „Standard-Belegung“ SHALL die Eingabe eines übernommenen Controls
so ausführen, als hätte der Graph sie nicht übernommen: über Playback-Router
und Mapping, Tasten mit Press, Hold und Release, Encoder mit Zuordnung und
Beschleunigung, absolute Werte als Wert. Er MUST Gerät und Bank des
auslösenden Ereignisses verwenden.

#### Scenario: Taste durchreichen

- **WHEN** eine übernommene Taste über „Standard-Belegung“ geführt wird
- **THEN** sendet sie die im Mapping dieser Bank belegte Aktion

#### Scenario: Executor-Taste durchreichen

- **WHEN** eine übernommene Taste mit Playback-Ziel über „Standard-Belegung“ geführt wird
- **THEN** wird die Executor-Taste wie ohne Graph ausgelöst

#### Scenario: Weiche zwischen Standard und Sonderbelegung

- **WHEN** eine Weiche Ausgang 0 an „Standard-Belegung“ und Ausgang 1 an eine MA-Taste legt
- **THEN** gilt je nach Selektor die Mapping-Belegung oder die MA-Taste

### Requirement: LED-Ausgang

Der Knoten „LED“ SHALL eine LED über das LED-Protokoll des Geräts steuern.
Parameter sind Gerät, Note sowie Farbe und Helligkeit für „an“ und „aus“; der
bool-Eingang `on` wählt den Zustand, optionale number-Eingänge `color` und
`brightness` ersetzen die Werte von „an“. Ein Gerät ohne LED-Protokoll MUST
die Validierung ablehnen. Fehlt das Gerät, MUST der Daemon weiterlaufen.

#### Scenario: Protokoll des Geräts

- **WHEN** ein LED-Knoten eine Note eines Geräts mit Protokoll `midicraft-v2` steuert
- **THEN** wird die LED in dessen Kodierung gesendet und die Helligkeit als Stufe aus, dunkel oder hell abgebildet

#### Scenario: Gerät ohne LED-Protokoll

- **WHEN** ein LED-Knoten ein Gerät ohne LED-Protokoll nennt
- **THEN** lehnt die Validierung den Parameter `device` ab

#### Scenario: Modus-LED

- **WHEN** `on` den effektiven Screen-Modus trägt, „an“ Grün und „aus“ Rot ist
- **THEN** zeigt die LED Grün im Screen-Modus und Rot im Attribut-Modus

#### Scenario: Gedimmte Ruhestufe

- **WHEN** „aus“ Helligkeit 25 und „an“ Helligkeit 127 hat und `on` wahr wird
- **THEN** wechselt die LED auf Helligkeit 127

#### Scenario: Farbe aus Wertetabelle

- **WHEN** der Eingang `color` eine Wertetabelle mit Farbindizes speist
- **THEN** zeigt die LED im Zustand „an“ die aktuell gelieferte Farbe

#### Scenario: Gerät fehlt

- **WHEN** das LED-Gerät nicht angeschlossen ist
- **THEN** läuft der Graph weiter und die LED wird beim nächsten Erscheinen des Geräts neu gesetzt

### Requirement: Status-Signal, Log und Notiz

Der Knoten „Status-Signal“ SHALL einen benannten Wert im Status
veröffentlichen, „Log“ jede Wertänderung seines Eingangs mit Namen in das
Terminal-Log schreiben und „Notiz“ ausschließlich Text für Leser
tragen, ohne Ports und ohne Wirkung. Namen von Status-Signalen MUST je
aktiver Konfiguration eindeutig sein.

#### Scenario: Doppelter Name

- **WHEN** zwei Status-Signale denselben Namen tragen
- **THEN** lehnt die Validierung die Konfiguration mit beiden Knoten ab

#### Scenario: Log

- **WHEN** der Eingang des Log-Knotens seinen Wert ändert
- **THEN** erscheint ein Eintrag mit Graph, Knoten und neuem Wert im Terminal-Log

#### Scenario: Notiz

- **WHEN** ein Graph Notizknoten enthält
- **THEN** verändern sie weder Auswertung noch Validierung

### Requirement: Bank-Eingang

Der Knoten „Bank“ (`input.bank`) SHALL die aktive Bank eines Geräts liefern:
`bank` (number) und `changed` (pulse bei jedem Wechsel). Parameter ist das
Gerät. Nutzt das Gerät keine Software-Bänke oder ist es unbekannt, MUST `bank`
0 sein und die Konfiguration gültig bleiben. Nach Start und Tausch MUST `bank`
sofort den aktuellen Wert tragen, ohne `changed`-Impuls.

#### Scenario: Aktive Bank lesen

- **WHEN** `midicraft-enc` Software-Bänke nutzt und die aktive Bank 2 ist
- **THEN** liefert `bank` den Wert 2

#### Scenario: Wechsel erzeugt Impuls

- **WHEN** die aktive Bank von 2 auf 3 wechselt
- **THEN** liefert `changed` einen Impuls und `bank` wird 3

#### Scenario: Kein Impuls beim Start

- **WHEN** der Daemon startet oder die Konfiguration getauscht wird, während die aktive Bank 2 ist
- **THEN** ist `bank` 2 und `changed` liefert keinen Impuls

#### Scenario: Gerät ohne Software-Bänke

- **WHEN** das genannte Gerät `software_banks` nicht nutzt
- **THEN** bleibt `bank` 0 und die Validierung schlägt nicht fehl

### Requirement: Bank wählen

Der Knoten „Bank wählen“ (`bank.select`) SHALL bei einem Impuls am Eingang `in`
die aktive Bank des eingestellten Geräts auf die eingestellte Bank setzen.
Parameter sind Gerät und Bank; ungültige Werte MUST die Validierung mit Pfad
ablehnen. Der Knoten MUST der Wirkungsbremse unterliegen und nach Start und
Tausch nicht auslösen. Ein Impuls auf die bereits aktive Bank MUST wirkungslos
bleiben.

#### Scenario: Bank per Impuls setzen

- **WHEN** ein Knoten mit Gerät `midicraft-enc` und Bank 2 einen Impuls erhält
- **THEN** ist die aktive Bank von `midicraft-enc` 2

#### Scenario: Gleiche Bank

- **WHEN** die aktive Bank bereits 2 ist und der Knoten mit Bank 2 einen Impuls erhält
- **THEN** ändert sich nichts und es erscheint keine Bank-Anzeige

#### Scenario: Gerät ohne Software-Bänke

- **WHEN** der Knoten ein Gerät ohne `software_banks = true` nennt
- **THEN** lehnt die Validierung den Parameter `device` ab

#### Scenario: Bank außerhalb des Profils

- **WHEN** der Knoten Bank 17 oder eine im Profil nicht definierte Bank nennt
- **THEN** lehnt die Validierung den Parameter `bank` ab

### Requirement: Bank-Anzeige halten

Der Knoten „Bank-Anzeige halten“ (`bank.indicator`) SHALL, solange sein bool-Eingang
`in` wahr ist, die Bank-Anzeige des eingestellten Geräts dauerhaft zeigen und
mit dem Wechsel zu falsch beenden. Parameter ist das Gerät; ein unbekanntes Gerät
oder eines ohne `software_banks = true` MUST die Validierung mit dem Pfad
`device` ablehnen. Beim Tausch oder Stoppen des Graphen MUST die Anzeige enden.

#### Scenario: Halten und Loslassen

- **WHEN** ein Knoten mit Gerät `midicraft-enc` an einem Eingang liegt, der wahr und danach falsch wird
- **THEN** zeigt `midicraft-enc` die Bank-Anzeige, solange der Eingang wahr ist, und nach dem Wechsel zu falsch wieder den Executor-Zustand

#### Scenario: Gerät ohne Software-Bänke

- **WHEN** der Knoten ein Gerät ohne `software_banks = true` nennt
- **THEN** lehnt die Validierung den Parameter `device` ab

#### Scenario: Graph-Tausch

- **WHEN** die Anzeige gehalten wird und der Graph getauscht oder gestoppt wird
- **THEN** endet die Anzeige und die Executor-LEDs erscheinen wieder

### Requirement: Begrenzte Port-Expansion

Die Port-Expansion MUST die Anzahl auf das Maximum des jeweiligen Parameters
begrenzen. Ein Entwurf mit einer Portzahl über dem Maximum MUST von der
Validierung mit Feldbezug abgelehnt werden, bevor der Anordnen-Pfad Ports
expandiert; er MUST NOT den Daemon blockieren oder den Speicher erschöpfen.

#### Scenario: Übergroße Portzahl wird abgelehnt

- **WHEN** ein Graph-Entwurf z. B. `outputs = 1000000000` setzt und geprüft oder
  gespeichert wird
- **THEN** lehnt die Validierung das Feld mit Bezug ab, es werden keine
  übergroßen Port-Mengen gebaut, und der Daemon bleibt bedienbar

#### Scenario: Anordnen expandiert nicht ungeklemmt

- **WHEN** der Anordnen-Pfad die Höhe eines Knotens mit unvalidiertem
  Riesen-`count` berechnet
- **THEN** bleibt die Portzahl auf das Feld-Maximum begrenzt (kein `range` über
  das Maximum)

#### Scenario: Gültige Portzahl bleibt unverändert

- **WHEN** ein Knoten eine Portzahl innerhalb des Maximums nutzt (z. B. „Und"
  mit 8 Eingängen)
- **THEN** expandiert er genau diese Ports wie bisher
