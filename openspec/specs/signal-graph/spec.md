# signal-graph Specification

## Purpose

Beschreibt Verdrahtungsgraphen, mit denen Eingaben, Konsolenzustände, Zustände,
Logik und Ausgänge (MA-Tasten, Encoder-Ziele, Playbacks, LEDs) frei verbunden
werden, einschließlich Rückkopplung. Die bisher fest codierten Szenarien
Screen-Modus, Auflösung sowie Fine-, Nipple- und Modus-LED sind Anwendungen
dieses Modells.

## Requirements

### Requirement: Graph als Konfiguration

Ein Graph SHALL unter `[graphs.<id>]` in der Konfiguration stehen und aus
Knoten (`nodes.<knoten-id>` mit Typ, Parametern und optionaler Position) und
Leitungen bestehen. Eine Leitung MUST einen Ausgang eines Knotens mit einem
Eingang eines anderen verbinden; ein Eingang MUST höchstens eine Leitung haben,
ein Ausgang darf mehrere speisen. Welcher Graph wirkt, bestimmt allein
`[graph] active`; ein Graph hat keinen eigenen Schalter.

#### Scenario: Graph laden

- **WHEN** die Konfiguration einen gültigen Graphen mit drei Knoten und zwei Leitungen enthält
- **THEN** ist er gespeichert und `GET /api/config` liefert Knoten, Leitungen und Positionen; er wirkt, sobald er der aktive Graph ist

#### Scenario: Zwei Leitungen an einem Eingang

- **WHEN** eine Konfiguration zwei Leitungen auf denselben Eingang führt
- **THEN** lehnt die Validierung sie mit Pfad des Eingangs ab

#### Scenario: Ein Ausgang speist mehrere Eingänge

- **WHEN** ein Ausgang mit drei Eingängen verbunden ist
- **THEN** erhalten alle drei denselben Wert

#### Scenario: Abgeschalteter Graph

- **WHEN** ein Graph nicht der aktive ist
- **THEN** erzeugt der Graph keine Wirkung, übernimmt keine Controls und bleibt in der Konfiguration erhalten

### Requirement: Typisierte Signale

Jeder Port SHALL genau einen Signaltyp haben: `bool` (Pegel), `pulse`
(Einzelereignis), `delta` (relative Encoder-Schritte) oder `number`
(Zahlenwert). Eine Leitung MUST Ports gleichen Typs verbinden; es gibt keine
stille Umwandlung. Typwechsel erfolgen ausschließlich über eigene Knoten.

#### Scenario: Typfremde Verbindung

- **WHEN** ein `pulse`-Ausgang mit einem `bool`-Eingang verbunden werden soll
- **THEN** lehnt die Validierung die Leitung mit beiden Porttypen ab

#### Scenario: Typwechsel über Knoten

- **WHEN** ein `bool`-Pegel über den Flankenknoten geführt wird
- **THEN** liefert dieser `pulse`-Ausgänge, die an `pulse`-Eingänge passen

### Requirement: Ereignisgetriebene, deterministische Auswertung

Jedes Ereignis (Eingabe, Konsolenzustand, Timer) MUST genau eine Auswertung
auslösen. Dabei wird jeder betroffene Knoten genau einmal in
Abhängigkeitsreihenfolge berechnet; Ausgänge sehen nur den Endzustand der
Auswertung, keine Zwischenwerte. Gleiche Ereignisfolgen MUST gleiche
Wirkungsfolgen ergeben.

#### Scenario: Keine Zwischenzustände

- **WHEN** ein Umschalter und eine Weiche vom selben Tastendruck abhängen
- **THEN** sehen die Ausgänge den neuen Zustand beider gemeinsam und nie einen Mischzustand

#### Scenario: Wiederholbarkeit

- **WHEN** dieselbe Ereignisfolge zweimal in einen frisch geladenen Graphen gegeben wird
- **THEN** entstehen zweimal dieselben Wirkungen in derselben Reihenfolge

### Requirement: Rückkopplung nur über Zustandsknoten

Ein Graph MAY Schleifen enthalten, sofern jede Schleife mindestens einen
Zustandsknoten durchläuft. Die rückgeführte Leitung MUST den Wert der
vorherigen Auswertung liefern. Eine Schleife ohne Zustandsknoten MUST die
Validierung mit Nennung der beteiligten Knoten ablehnen. Zusätzlich MUST die
Auswertung auf eine begrenzte Zahl von Schritten beschränkt sein.

#### Scenario: Schleife über Umschalter

- **WHEN** der Zustand eines Umschalters über Nicht und Und wieder auf dessen Eingang zurückgeführt wird
- **THEN** ist der Graph gültig und jeder Tastendruck erzeugt genau eine Zustandsänderung

#### Scenario: Schleife ohne Zustand

- **WHEN** zwei Logikknoten sich gegenseitig speisen
- **THEN** lehnt die Validierung die Konfiguration mit Nennung beider Knoten ab

### Requirement: Zustand und Initialwerte

Jeder Zustandsknoten SHALL einen Initialwert haben und beim Start mit ihm
beginnen. Zustände MUST NOT über einen Neustart hinaus gespeichert werden und
MUST Geräte- und Verbindungsverlust unverändert überstehen. Beim Tausch eines
Graphen MUST der Zustand eines Knotens erhalten bleiben, wenn Knoten-ID, Typ
und Parameter unverändert sind; sonst beginnt er mit dem Initialwert.

#### Scenario: Neustart

- **WHEN** der Daemon neu startet, nachdem ein Umschalter eingeschaltet war
- **THEN** beginnt der Umschalter mit seinem Initialwert

#### Scenario: Verbindungsverlust

- **WHEN** der Screen-Modus-Umschalter eingeschaltet ist und die onPC-Verbindung abbricht und wiederkommt
- **THEN** ist der Umschalter weiterhin eingeschaltet

#### Scenario: Zustand bleibt beim Speichern

- **WHEN** ein Graph gespeichert wird, ohne einen Zustandsknoten zu ändern
- **THEN** behält dieser Knoten seinen aktuellen Zustand

#### Scenario: Geänderter Zustandsknoten

- **WHEN** der Initialwert eines Umschalters geändert und gespeichert wird
- **THEN** beginnt der Knoten mit dem neuen Initialwert

### Requirement: Gehaltene Eingänge bei Verlust

Bei Geräteverlust MUST `held` aller Eingänge dieses Geräts falsch werden, bei
onPC-Verbindungsverlust und Learn-Start `held` aller Eingänge, jeweils ohne
`released`-Impuls. Davon abhängige Wirkungsausgänge MUST freigegeben werden; bei
Verbindungsverlust lokal, ohne Frames in die neue Session zu senden.

#### Scenario: Gerät verloren

- **WHEN** das Gerät während einer gehaltenen Taste verschwindet
- **THEN** wird `held` falsch, der daran hängende Hardkey-Ausgang wird freigegeben und kein `released`-Impuls schaltet einen Umschalter

#### Scenario: Momentaner Modus bei Verbindungsverlust

- **WHEN** die onPC-Verbindung abbricht, während der momentane Screen-Modifier gehalten wird
- **THEN** gilt der Modifier als losgelassen und die Modus-LED zeigt die Farbe des festen Modus

### Requirement: Position im Eingabepfad

Der Graph SHALL nur Eingaben sehen, die Learn, Geräte-Learn und der Filter der
Shutdown-Kombination durchgelassen haben, und MUST vor Playback-Router und
Mapping ausgewertet werden. Ein Eingangsknoten liest mit, ohne die
Standard-Belegung zu verändern; mit `consume` übernimmt der Graph das Control,
sodass Playback-Router und Mapping es nicht mehr selbst verarbeiten.

#### Scenario: Nur mitlesen

- **WHEN** ein Eingangsknoten ohne `consume` auf MA zeigt und MA gedrückt wird
- **THEN** führt das Mapping die MA-Taste unverändert aus und der Graph sieht den Druck

#### Scenario: Übernommenes Control

- **WHEN** ein Eingangsknoten mit `consume` auf Taste X zeigt und nichts verdrahtet ist
- **THEN** löst Taste X keine Aktion aus

#### Scenario: Shutdown-Kombination bleibt intakt

- **WHEN** ein Graph MA mit `consume` übernimmt und MA + Off gehalten und zweimal Please gedrückt wird
- **THEN** verhält sich die Shutdown-Kombination wie ohne Graph

#### Scenario: Learn hat Vorrang

- **WHEN** ein Learn-Lauf aktiv ist
- **THEN** erhält kein Graph Eingaben und es entsteht keine Graph-Wirkung

### Requirement: Ausgänge nutzen die gesicherten Pfade

Ausgangsknoten MUST ihre Wirkung über die bestehenden gesicherten Pfade
erzeugen: Hardkeys mit Press-/Release-Zählung je Konsolen-Taste und
Hold-Upgrade, Encoder-Deltas über Akkumulation, Beschleunigung und Rate-Limit,
Playback-Ziele über den Playback-Router, LEDs nur bei Änderung. Ein Graph MUST
NOT Frames unter Umgehung dieser Pfade senden.

#### Scenario: Gemeinsame Taste

- **WHEN** ein Graphausgang und das Mapping dieselbe Konsolen-Taste gleichzeitig halten
- **THEN** sendet die Konsole ein Press und erst nach dem letzten Loslassen ein Release

#### Scenario: Encoder-Rate

- **WHEN** ein Graph Encoder-Schritte schneller liefert, als der Rate-Limiter zulässt
- **THEN** werden sie wie Mapping-Encoder gebündelt und begrenzt

#### Scenario: LED unverändert

- **WHEN** ein LED-Knoten denselben Wert erneut erhält
- **THEN** wird kein LED-Frame gesendet

### Requirement: Wirkungsbremse je Ausgang

Jeder Wirkungsausgang (MA-Taste, MA-Befehl, Screen-Taste, Encoder-Klick,
Auflösung, Playback) MUST auf höchstens zehn Wirkungen pro Sekunde begrenzt
sein. Darüber hinaus MUST er Wirkungen verwerfen, sie zählen und höchstens
einmal pro Sekunde eine Warnung mit Graph und Knoten protokollieren. Ein
gehaltener Ausgang MUST trotz Bremse immer freigegeben werden.

#### Scenario: Takt treibt einen Befehl

- **WHEN** ein Takt mit 20 ms Intervall einen MA-Befehl auslöst
- **THEN** werden höchstens zehn Befehle pro Sekunde gesendet und das Log nennt die verworfenen

#### Scenario: Freigabe trotz Bremse

- **WHEN** ein Hardkey-Ausgang an der Grenze gedrückt wurde und sein Eingang falsch wird
- **THEN** wird das Release gesendet

### Requirement: Kein Replay nach Start und Tausch

Nach dem Start und nach jedem Tausch MUST ein Wirkungsausgang erst auf einen
Wechsel reagieren, der nach diesem Zeitpunkt entsteht; ein bereits wahrer Pegel
MUST NOT eine Wirkung auslösen. Anzeigeausgänge (LED, Status-Signal) MUST den
aktuellen Wert sofort darstellen.

#### Scenario: Taste beim Tausch gehalten

- **WHEN** eine Taste über einen Hardkey-Ausgang gehalten wird und die Konfiguration getauscht wird
- **THEN** wird der Hardkey einmal freigegeben, nach dem Tausch nicht erneut gedrückt und `held` des Eingangsknotens bleibt wahr

#### Scenario: Konstante beim Start

- **WHEN** eine Konstante `true` direkt einen Hardkey-Ausgang speist
- **THEN** wird beim Start kein Press gesendet

#### Scenario: LED nach dem Tausch

- **WHEN** ein Umschalter eingeschaltet ist und die Konfiguration getauscht wird
- **THEN** zeigt die daran hängende LED sofort den Zustand „an“

### Requirement: Keine hängenden Ausgänge

Gehaltene Ausgänge eines Graphen MUST freigegeben werden, wenn der Graph
getauscht oder abgeschaltet wird, die speisende Eingabe verloren geht, die
onPC-Verbindung abbricht, ein Learn-Lauf übernimmt oder der Daemon endet. Ein
Ausgang MUST nach dem Loslassen der speisenden Taste freigegeben sein, auch
wenn Weichen oder Zustände sich inzwischen geändert haben.

#### Scenario: Weiche wechselt während des Haltens

- **WHEN** eine Taste über eine Weiche einen Hardkey hält und der Selektor währenddessen wechselt
- **THEN** wird beim Loslassen genau dieser Hardkey freigegeben

#### Scenario: Shutdown

- **WHEN** der Daemon beendet wird, während ein Graph-Ausgang gehalten ist
- **THEN** wird der Ausgang vor dem Schließen der Verbindung freigegeben

### Requirement: Validierung mit Feldbezug

Ein Graph MUST vor dem Anwenden vollständig validiert werden: Knotentyp,
Parameter, Wertebereiche, Portnamen, Porttypen, Pflichteingänge,
Schleifenregel, Control-, Hardkey- und Executor-Referenzen sowie LED-Besitz.
Jeder Fehler MUST Graph, Knoten und Feld nennen. Bei einem Fehler bleibt die
bisherige Konfiguration vollständig aktiv.

#### Scenario: Unbekannter Control

- **WHEN** ein Eingangsknoten auf ein Control verweist, das kein Profil kennt
- **THEN** meldet die Validierung `graphs.<id>.nodes.<knoten>.control` und die alte Konfiguration bleibt aktiv

#### Scenario: Pflichteingang fehlt

- **WHEN** ein Hardkey-Ausgang keine Leitung am Pflichteingang hat
- **THEN** meldet die Validierung den Knoten und den Port

#### Scenario: LED-Note doppelt

- **WHEN** ein `led.set`-Knoten dieselbe Note am selben Gerät belegt wie ein Ziel des Executor-Feedbacks und der Graph die LED mit einem Pegel über 0 zeigt
- **THEN** ist die Konfiguration gültig; die Farbe des Graphen erscheint und das Executor-Feedback überschreibt sie nicht, der Wunsch des Executors bleibt gespeichert; setzt der Graph den Pegel auf 0, wird die Note freigegeben und die gespeicherte Farbe des Executors (oder aus, wenn keine gespeichert ist) sofort wieder gesendet

#### Scenario: LED-Note von zwei Verwendern

- **WHEN** zwei `led.set`-Knoten dieselbe Note am selben Gerät belegen, oder ein `led.set`-Knoten eine Note belegt, die der eingebaute Standard als feste `[led]`-Funktion (Modus, Fine oder Nipple) hält
- **THEN** lehnt die Validierung ab und nennt beide Verwender; die eigenen LED-Knoten des eingebauten Standard-Graphen bleiben ausgenommen

### Requirement: Tausch im Betrieb

Ein gespeicherter Graph SHALL ohne Dienstneustart über denselben atomaren
Pfad wie die übrige Konfiguration wirksam werden. Während des Tauschs MUST
Eingabe verworfen werden und gehaltene Wirkungsausgänge MUST freigegeben sein.
Danach kennt der Graph den Haltezustand aller noch gehaltenen Eingänge.

#### Scenario: Speichern ohne Neustart

- **WHEN** ein Graph über `PUT /api/config` gespeichert wird
- **THEN** wirkt er ohne Dienstneustart und die Generation erhöht sich

#### Scenario: Ungültiger Graph

- **WHEN** ein Graph mit einer typfremden Leitung gespeichert werden soll
- **THEN** antwortet die API mit Feldfehler und die bisherige Konfiguration bleibt aktiv

### Requirement: Fehlerisolierung

Ein Laufzeitfehler in einem Knoten SHALL den betroffenen Graphen stilllegen,
seine Ausgänge freigeben und den Fehler mit Graph, Knoten und Ursache im Status
und im Log melden. Mapping, andere Graphen und die Eingabeverarbeitung MUST
weiterlaufen. Ein stillgelegter Graph wird erst mit der nächsten angewendeten
Konfiguration wieder aktiv.

#### Scenario: Knoten wirft einen Fehler

- **WHEN** die Auswertung eines Knotens eine Ausnahme auslöst
- **THEN** meldet der Status den Graphen als gestört, seine Ausgänge sind freigegeben und die MA-Tasten des Mappings funktionieren weiter

### Requirement: Standard-Szenarien als impliziter Graph

Die Felder für Screen-Modus (`mapping.keys.*.screen_mode`,
`mapping.screen_encoders`, `mapping.screen_mode.momentary`), Auflösung
(`mapping.encoder_resolution`, `mapping.keys.*.encoder_press`), Modus-,
Fine- und Nipple-LED (`[led]`) sowie die Bank-Umschaltung
(`mapping.bank_select`) MUST in einen impliziten Graphen `standard`
kompiliert werden, der das bisherige bzw. beschriebene Verhalten exakt erhält.
Er wirkt, solange `standard` der aktive Graph ist und kein gespeicherter Graph
`standard` ihn ersetzt.

#### Scenario: Konfiguration ohne Graphen

- **WHEN** eine Konfiguration ohne `[graphs]` geladen wird
- **THEN** verhalten sich Screen-Modus, momentaner MA-Modus, Auflösung und alle drei LEDs wie vor dieser Änderung

#### Scenario: Momentaner Modifier

- **WHEN** der momentane Modifier gehalten und ein Slot-Encoder gedreht wird
- **THEN** adressiert der Frame den zugeordneten Screen-Encoder und beim Loslassen wieder den Attribut-Encoder

#### Scenario: Modus-LED

- **WHEN** der effektive Screen-Modus wechselt
- **THEN** wechselt die Modus-LED innerhalb einer Sekunde auf Grün oder Rot

#### Scenario: Fine- und Nipple-LED

- **WHEN** die Fine- oder die Nipple-Taste gehalten und losgelassen wird
- **THEN** wechselt die jeweilige LED zwischen heller und gedimmter Stufe

#### Scenario: Modus-Toggle bei gehaltener Fine-Taste

- **WHEN** die Fine-Taste gehalten wird und der Screen-Modus umgeschaltet wird
- **THEN** ändert nur die Modus-LED ihre Farbe und die Fine-LED bleibt hell

#### Scenario: Screen-Modus überdauert Reconnect

- **WHEN** der feste Screen-Modus eingeschaltet ist und die onPC-Verbindung neu aufgebaut wird
- **THEN** bleibt der Screen-Modus eingeschaltet wie vor dieser Änderung

#### Scenario: Bank-Umschaltung mit Modifier

- **WHEN** `mapping.bank_select` den Modifier `ma` und die Zeile `u1` → `midicraft-enc` Bank 1 enthält und MA gehalten U1 gedrückt wird
- **THEN** wird die aktive Bank von `midicraft-enc` 1, U1 erreicht weder Playback-Router noch Mapping, und MA wird unverändert an die onPC gesendet

#### Scenario: Taste ohne Modifier

- **WHEN** dieselbe Belegung gilt und U1 ohne gehaltenes MA gedrückt und losgelassen wird
- **THEN** führt das Mapping U1 mit Press und Release aus wie ohne Bank-Umschaltung, und die Bank bleibt unverändert

#### Scenario: Modifier losgelassen während U1 gehalten

- **WHEN** MA gehalten U1 gedrückt, dann MA und danach U1 losgelassen wird
- **THEN** erreicht auch das Release von U1 das Mapping nicht

#### Scenario: Leerer Modifier

- **WHEN** `mapping.bank_select` keinen Modifier nennt
- **THEN** schaltet jeder Druck einer belegten Taste die Bank, und die Taste erreicht das Mapping nie

#### Scenario: Eine Taste, zwei Geräte

- **WHEN** zwei Zeilen `u2` auf ENC und PUSH mit Bank 2 legen und der Modifier gehalten wird
- **THEN** setzen beide Geräte ihre aktive Bank auf 2

### Requirement: Übernehmen der Standard-Szenarien

Der Daemon SHALL den impliziten Graphen unter `GET /api/graph/standard` in
Konfigurationsform liefern, mit den Werten der bisherigen Felder als
Knotenparameter. Ein Patch, der diesen Graphen unter der ID `standard`
schreibt, MUST das Verhalten unverändert lassen und die eingebaute
Implementierung ersetzen, ohne dass etwas abgeschaltet werden muss.

#### Scenario: Übernahme ohne Verhaltensänderung

- **WHEN** der gelieferte Graph als `graphs.standard` gespeichert wird
- **THEN** erzeugt dieselbe Eingabefolge vor und nach dem Speichern dieselben Wirkungen

#### Scenario: Übernahme ohne Abschalten

- **WHEN** `graphs.standard` existiert und `standard` aktiv ist
- **THEN** wirkt nur der gespeicherte Graph, LED-Noten und Status-Signale sind nicht doppelt belegt und die Validierung meldet keinen Konflikt

### Requirement: Genau ein aktiver Graph

Der Daemon SHALL zu jedem Zeitpunkt genau einen Graphen ausführen. `[graph] active`
nennt seine ID und MUST `standard` oder einen gespeicherten Graphen bezeichnen;
ohne Angabe gilt `standard`. Kein anderer Graph wirkt oder übernimmt Controls.
Geprüft werden Namen und LED-Noten nur für den aktiven Graphen.

#### Scenario: Nur der aktive Graph wirkt

- **WHEN** zwei Graphen gespeichert sind und einer aktiv ist
- **THEN** erzeugt nur dieser Wirkungen, und die Taste, die der andere belegen würde, folgt dem Mapping

#### Scenario: Unbekannte Kennung

- **WHEN** `graph.active` eine ID nennt, die weder `standard` noch ein gespeicherter Graph ist
- **THEN** lehnt die Validierung ab und nennt `graph.active`

#### Scenario: Dieselbe LED-Note in zwei Graphen

- **WHEN** zwei gespeicherte Graphen dieselbe LED-Note verwenden und nur einer aktiv ist
- **THEN** meldet die Validierung keinen Konflikt

#### Scenario: Aktiven Graphen löschen

- **WHEN** ein Patch den aktiven Graphen entfernt, ohne `graph.active` zu ändern
- **THEN** lehnt die Validierung ab und nennt, dass zuerst ein anderer Graph aktiviert werden muss

### Requirement: Aktivieren eines Graphen

Das Aktivieren SHALL durch Setzen von `graph.active` über `PUT /api/config`
geschehen und wie jeder Tausch im Betrieb atomar und ohne Dienstneustart wirken.
Gehaltene Eingänge und Ausgänge des bisherigen Graphen MUST freigegeben werden,
der neue Graph beginnt mit frischem Zustand. Schlägt die Prüfung des neuen
Graphen fehl, MUST der bisherige aktiv bleiben.

#### Scenario: Wechsel gibt Ausgänge frei

- **WHEN** eine Taste gehalten wird, die im aktiven Graphen einen Executor-Taster drückt, und ein anderer Graph aktiviert wird
- **THEN** wird der Taster freigegeben und die Taste wirkt danach gemäß dem neuen Graphen

#### Scenario: Zustand beginnt neu

- **WHEN** ein Graph mit Zustandsknoten deaktiviert und später wieder aktiviert wird
- **THEN** beginnen seine Zustandsknoten mit den Initialwerten

#### Scenario: Ungültiger Zielgraph

- **WHEN** der Zielgraph beim Aktivieren die Validierung nicht besteht
- **THEN** antwortet die API mit Feldfehler und der bisherige Graph bleibt aktiv

### Requirement: Standard-Graph zurücksetzen

Der Daemon SHALL den gespeicherten Graphen `standard` auf Anforderung
(`POST /api/graph/standard/reset`) entfernen, sodass wieder der implizite
Standard-Graph aus den Konfigurationsfeldern gilt. Andere Graphen und
`graph.active` bleiben unberührt. Vor dem Entfernen MUST ein Backup entstehen.

#### Scenario: Zurücksetzen

- **WHEN** `graphs.standard` existiert und zurückgesetzt wird
- **THEN** ist er entfernt, ein Backup liegt vor, und ist `standard` aktiv, wirkt sofort wieder die Vorgabe

#### Scenario: Schon die Vorgabe

- **WHEN** kein gespeicherter Graph `standard` existiert
- **THEN** antwortet die API, dass bereits die Vorgabe gilt, und ändert nichts

#### Scenario: Anderer Graph aktiv

- **WHEN** ein anderer Graph aktiv ist und der Standard-Graph zurückgesetzt wird
- **THEN** bleibt der andere Graph aktiv

### Requirement: Übergang bestehender Konfigurationen

Beim Laden einer Konfiguration der alten Form (`graphs.<id>.enabled`,
`graph.standard_scenarios`) SHALL der Daemon sie nach einem Backup in die neue
Form umschreiben, ohne das Verhalten zu ändern. Gilt `standard_scenarios = "on"`,
wird `standard` aktiv. Sonst wird der einzige eingeschaltete Graph aktiv; sind
mehrere eingeschaltet, wird der erste aktiv, die übrigen bleiben gespeichert, und
der Daemon meldet das im Protokoll.

#### Scenario: Standard-Logik an, keine eigenen Graphen

- **WHEN** eine alte Konfiguration `standard_scenarios = "on"` und keine Graphen enthält
- **THEN** gilt danach `graph.active = "standard"` und dieselbe Eingabefolge erzeugt dieselben Wirkungen

#### Scenario: Ein eigener Graph ersetzt die Standard-Logik

- **WHEN** eine alte Konfiguration `standard_scenarios = "off"` und genau einen eingeschalteten Graphen enthält
- **THEN** wird dieser Graph aktiv und verhält sich unverändert

#### Scenario: Mehrere eingeschaltete Graphen

- **WHEN** eine alte Konfiguration zwei eingeschaltete Graphen enthält
- **THEN** wird der erste aktiv, der zweite bleibt gespeichert, und das Protokoll nennt beide

#### Scenario: Neue Form unverändert

- **WHEN** eine Konfiguration `graph.active` enthält
- **THEN** schreibt der Daemon sie nicht um

### Requirement: Veraltete Bindungsfelder

Die Felder `mapping.screen_mode.momentary`, `led.fine_control` und
`led.nipple_control` MUST weiter gelesen und validiert werden und dienen als
Eingabe der Kompilierung der Standard-Szenarien. Sie MUST NOT in der
Oberfläche angeboten werden und MUST im Katalog als veraltet gekennzeichnet sein.

#### Scenario: Vorhandene Bindung

- **WHEN** eine Konfiguration `led.nipple_control = "asl_button_3"` setzt
- **THEN** folgt die Nipple-LED dieser Taste wie zuvor

#### Scenario: Nicht angeboten

- **WHEN** die Einstellungsoberfläche gerendert wird
- **THEN** erscheinen die drei Felder nicht als Eingabe

### Requirement: Beobachten der Laufzeitwerte

Der Daemon SHALL Signalwerte und Knotenzustände eines Graphen melden, solange
ein Beobachter per `POST /api/graph/watch` angemeldet ist; die Anmeldung gilt
zehn Sekunden und unterliegt PIN und Schreibregeln. Meldungen MUST nur
Änderungen enthalten und höchstens zehnmal pro Sekunde erscheinen.
`GET /api/graph/state` MUST den Gesamtstand liefern.

#### Scenario: Wert ändert sich

- **WHEN** ein Beobachter angemeldet ist und eine Taste gedrückt wird
- **THEN** erhält er innerhalb einer Sekunde die neuen Werte der betroffenen Leitungen und Zustände

#### Scenario: Impuls und Encoder-Schritt

- **WHEN** ein Beobachter angemeldet ist und ein Impuls oder ein `delta`-Schritt entsteht, den die Auswertung sofort wieder zurücknimmt
- **THEN** meldet die nächste Meldung ihn unter `events` (Impuls als wahr, Schritte summiert), obwohl `nodes` ihn nicht zeigt

#### Scenario: Kein Beobachter

- **WHEN** keine Anmeldung besteht oder die letzte abgelaufen ist
- **THEN** werden keine Signalmeldungen erzeugt

#### Scenario: Schneller Encoder

- **WHEN** ein Encoder hundert Schritte pro Sekunde liefert
- **THEN** überschreitet die Meldefrequenz zehn pro Sekunde nicht und der letzte Wert ist enthalten

#### Scenario: Anmeldung ohne PIN

- **WHEN** die PIN-Sperre aktiv ist und ein Client ohne Sitzung `POST /api/graph/watch` aufruft
- **THEN** wird die Anmeldung abgelehnt

### Requirement: Status-Signale

Ein Graph SHALL benannte Werte über den Knoten „Status-Signal“ im Status
veröffentlichen. Die Statusfelder `screen_mode`, `screen_modifier_held` und
`screen_encoder_active` MUST aus den Status-Signalen `screen_mode`,
`screen_modifier` und `screen_effective` stammen, sofern ein aktiver Graph sie
veröffentlicht; andernfalls sind sie falsch.

#### Scenario: Eigener Graph veröffentlicht den Modus

- **WHEN** ein Graph das Status-Signal `screen_effective` veröffentlicht
- **THEN** zeigt der Status diesen Wert als effektiven Modus

#### Scenario: Kein Graph veröffentlicht den Modus

- **WHEN** der implizite Graph abgeschaltet ist und kein Graph die Signale liefert
- **THEN** meldet der Status die drei Modusfelder als falsch

### Requirement: Anschlüsse mit Klartext

Der Knotenkatalog MUST jeden Anschluss mit Bezeichnung (`label`) und optionalem
Hilfesatz (`help`) in der per `Accept-Language` gewählten Sprache liefern, in
den Regeln wie in den aufgelösten Anschlüssen (`{n}` wird die Nummer). Ohne
unterstützte Sprache MUST der Text deutsch sein. Die Kennung (`name`) bleibt
die Grundlage von Leitungen und TOML. Die Oberfläche MUST Anschlüsse und
Signalarten in der aktiven Sprache in Klartext nennen und die Kennung nur dort
zeigen, wo eine Leitung benannt wird.

#### Scenario: Jeder Anschluss hat eine Bezeichnung

- **WHEN** der Knotenkatalog abgefragt wird
- **THEN** hat jeder Anschluss jedes Knotentyps eine Bezeichnung, die nicht seine Kennung ist, und keine enthält einen offenen Platzhalter

#### Scenario: Optionale Anschlüsse werden erklärt

- **WHEN** ein Anschluss optional ist und einen festen Parameter ersetzt, etwa Farbe oder Helligkeit am LED-Knoten
- **THEN** nennt der Katalog dazu einen Hilfesatz, und der Inspektor zeigt ihn mit dem Zusatz „optional“ an

#### Scenario: Leitungen bleiben unverändert

- **WHEN** ein Graph gespeichert wird, dessen Anschlüsse mit Klartext angezeigt wurden
- **THEN** enthält die Konfiguration weiter nur die Kennungen (`key.pressed`)

#### Scenario: Anschluss auf Deutsch

- **WHEN** `GET /api/graph/nodes` ohne `Accept-Language` abgerufen wird
- **THEN** heißt der Eingang `in` von `ma.command` „Bank wählen“, und die Signalarten heißen in der Oberfläche „Ein/Aus“, „Impuls“, „Drehschritte“ und „Zahl“

#### Scenario: Anschluss auf Englisch

- **WHEN** `GET /api/graph/nodes` mit `Accept-Language: en` abgerufen wird und die Oberfläche Englisch ist
- **THEN** heißt der Eingang `in` von `ma.command` „Select bank“, und die Signalarten heißen „On/Off“, „Pulse“, „Encoder steps“ und „Number“

#### Scenario: Pflichtmarkierung folgt der Sprache

- **WHEN** der Inspektor einen Pflicht-Anschluss vom Typ Ein/Aus zeigt
- **THEN** lautet die Beschriftung auf Deutsch „Ein/Aus · Pflicht“ und auf Englisch „On/Off · required“

### Requirement: Parameterherkunft der Standard-Szenarien

`GET /api/graph/standard` SHALL zu jedem Knoten, dessen Parameter aus
katalogisierten Konfigurationsfeldern stammen, die Pfade dieser Felder nennen.
Die Zuordnung MUST beim Kompilieren entstehen und nur Felder nennen, die im
Katalog stehen und nicht veraltet sind. Knoten ohne solche Felder MUST fehlen.

#### Scenario: Nipple-LED

- **WHEN** die Standard-Szenarien mit eingeschalteter LED-Ausgabe abgefragt werden
- **THEN** nennt die Antwort für den Knoten der Nipple-LED Note, Farben und Helligkeiten aus `[led]` und für den Knoten der Modus-LED Note, beide Farben und Helligkeit

#### Scenario: Knoten aus Belegungen

- **WHEN** eine Toggle-Taste oder der momentane Modifier im Standard-Graphen erscheint
- **THEN** nennt die Antwort für diesen Knoten keine Felder, weil er aus einer Belegung und nicht aus einem Einstellungsfeld entsteht

#### Scenario: Veraltete Bindung

- **WHEN** `led.nipple_control` gesetzt ist
- **THEN** erscheint das Feld nicht in der Zuordnung, obwohl es die Eingänge der Nipple-LED bestimmt

### Requirement: Bank-Anzeige im Standard-Graph

Enthält `mapping.bank_select` einen `modifier`, MUST der Standard-Graph je Gerät
aus den `assign`-Zeilen einen Knoten `bank.indicator` mit diesem Gerät
enthalten, dessen Eingang am gehaltenen Zustand des Modifiers liegt. Ohne
`modifier` MUST kein Anzeige-Knoten entstehen.

#### Scenario: Modifier und zwei Geräte

- **WHEN** `bank_select` den Modifier `asl_button_3` und Zeilen für `midicraft-enc` und `midicraft-push` enthält
- **THEN** enthält der Standard-Graph zwei Knoten `bank.indicator`, je einen pro Gerät

#### Scenario: Ohne Modifier

- **WHEN** `bank_select` keinen Modifier hat
- **THEN** enthält der Standard-Graph keinen Knoten `bank.indicator`

#### Scenario: Modifier mit Hardkey

- **WHEN** der Modifier in `mapping.modifiers` einen Hardkey sendet und ein zweites Control (zum Beispiel die Cherry-Taste `target`) denselben Hardkey sendet
- **THEN** folgt `bank_modifier` als `input.hardkey` beiden Controls und beide schalten die Bank und halten die Anzeige
