# Spec Delta

## Purpose

Beschreibt Verdrahtungsgraphen, mit denen Eingaben, Zustände, Logik und
Ausgänge (MA-Tasten, Encoder-Ziele, LEDs) frei verbunden werden, einschließlich
Rückkopplung. Die bisher fest codierten Szenarien Screen-Modus, Auflösung sowie
Fine-, Nipple- und Modus-LED sind Anwendungen dieses Modells.

## ADDED Requirements

### Requirement: Graph als Konfiguration

Ein Graph SHALL unter `[graphs.<id>]` in der Konfiguration stehen und aus
Knoten (`nodes.<knoten-id>` mit Typ, Parametern und optionaler Position) und
Leitungen bestehen. Eine Leitung MUST einen Ausgang eines Knotens mit einem
Eingang eines anderen verbinden; ein Eingang MUST höchstens eine Leitung haben,
ein Ausgang darf mehrere speisen. Ein Graph MAY mit `enabled = false`
abgeschaltet sein.

#### Scenario: Graph laden

- **WHEN** die Konfiguration einen gültigen Graphen mit drei Knoten und zwei Leitungen enthält
- **THEN** ist er nach dem Laden aktiv und Konfigurations-API und Oberfläche zeigen Knoten, Leitungen und Positionen

#### Scenario: Zwei Leitungen an einem Eingang

- **WHEN** eine Konfiguration zwei Leitungen auf denselben Eingang führt
- **THEN** lehnt die Validierung sie mit Pfad des Eingangs ab

#### Scenario: Ein Ausgang speist mehrere Eingänge

- **WHEN** ein Ausgang mit drei Eingängen verbunden ist
- **THEN** erhalten alle drei denselben Wert

#### Scenario: Abgeschalteter Graph

- **WHEN** `enabled = false` gilt
- **THEN** erzeugt der Graph keine Wirkung, übernimmt keine Controls und bleibt bearbeitbar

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

Jedes Eingangsereignis (Taste, Encoder-Schritt, Timer) MUST genau eine
Auswertung auslösen. Dabei wird jeder betroffene Knoten genau einmal in
Abhängigkeitsreihenfolge berechnet; Ausgänge sehen nur den Endzustand der
Auswertung, keine Zwischenwerte. Gleiche Eingangsfolgen MUST gleiche
Ausgangsfolgen ergeben.

#### Scenario: Keine Zwischenzustände

- **WHEN** ein Umschalter und eine Weiche vom selben Tastendruck abhängen
- **THEN** sehen die Ausgänge den neuen Zustand beider gemeinsam und nie einen Mischzustand

#### Scenario: Wiederholbarkeit

- **WHEN** dieselbe Folge von Eingangsereignissen zweimal in einen frisch geladenen Graphen gegeben wird
- **THEN** entstehen zweimal dieselben Ausgangsereignisse in derselben Reihenfolge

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

### Requirement: Zustand, Initialwerte und Rücksetzen

Jeder Zustandsknoten SHALL einen Initialwert haben und beim Start sowie nach
Verbindungsverlust des zugehörigen Geräts oder der onPC-Session auf ihn
zurückfallen. Zustände MUST NOT über einen Neustart hinaus gespeichert werden.
Beim Tausch eines Graphen MUST der Zustand eines Knotens erhalten bleiben,
wenn Knoten-ID, Typ und Parameter unverändert sind.

#### Scenario: Neustart

- **WHEN** der Daemon neu startet, nachdem ein Umschalter eingeschaltet war
- **THEN** beginnt der Umschalter mit seinem Initialwert

#### Scenario: Zustand bleibt beim Speichern

- **WHEN** ein Graph gespeichert wird, ohne einen Zustandsknoten zu ändern
- **THEN** behält dieser Knoten seinen aktuellen Zustand

#### Scenario: Geänderter Zustandsknoten

- **WHEN** der Initialwert eines Umschalters geändert und gespeichert wird
- **THEN** beginnt der Knoten mit dem neuen Initialwert

### Requirement: Eingänge überlagern das Mapping

Ein Eingangsknoten SHALL Eingaben mitlesen, ohne die Standard-Belegung des
Mappings zu verändern. Mit dem Parameter `consume` MUST der Graph das Control
übernehmen: Das Mapping verarbeitet es dann nicht mehr selbst, und nur der
Knoten „Standard-Belegung“ führt es wie vorher aus. Ein Control gilt als
übernommen, sobald ein aktiver Eingangsknoten `consume` setzt.

#### Scenario: Nur mitlesen

- **WHEN** ein Eingangsknoten ohne `consume` auf MA zeigt und MA gedrückt wird
- **THEN** führt das Mapping die MA-Taste unverändert aus und der Graph sieht den Druck

#### Scenario: Übernommenes Control

- **WHEN** ein Eingangsknoten mit `consume` auf Taste X zeigt und nichts verdrahtet ist
- **THEN** löst Taste X keine Aktion aus

#### Scenario: Zurück zur Standard-Belegung

- **WHEN** die übernommene Taste X über „Standard-Belegung“ geführt wird
- **THEN** verhält sie sich wie ohne Graph, einschließlich Press, Hold und Release

### Requirement: Ausgänge nutzen die gesicherten Pfade

Ausgangsknoten MUST ihre Wirkung über die bestehenden gesicherten Pfade
erzeugen: Hardkeys mit Press-/Release-Zählung und Hold-Upgrade,
Encoder-Deltas über Akkumulation, Beschleunigung und Rate-Limit, LEDs nur bei
Änderung. Ein Graph MUST NOT Frames unter Umgehung dieser Pfade senden.

#### Scenario: Gemeinsame Taste

- **WHEN** ein Graphausgang und das Mapping dieselbe Konsolen-Taste gleichzeitig halten
- **THEN** sendet die Konsole ein Press und erst nach dem letzten Loslassen ein Release

#### Scenario: Encoder-Rate

- **WHEN** ein Graph Encoder-Schritte schneller liefert, als der Rate-Limiter zulässt
- **THEN** werden sie wie Mapping-Encoder gebündelt und begrenzt

#### Scenario: LED unverändert

- **WHEN** ein LED-Knoten denselben Wert erneut erhält
- **THEN** wird kein LED-Frame gesendet

### Requirement: Keine hängenden Ausgänge

Gehaltene Ausgänge eines Graphen MUST freigegeben werden, wenn der Graph
getauscht oder abgeschaltet wird, das speisende Gerät verloren geht, die
onPC-Verbindung abbricht, ein Learn-Lauf übernimmt oder der Daemon endet. Ein
Ausgang MUST nach dem Loslassen der speisenden Taste freigegeben sein, auch
wenn Weichen oder Zustände sich inzwischen geändert haben.

#### Scenario: Graph wird gespeichert, während eine Taste gehalten wird

- **WHEN** ein Hardkey-Ausgang gehalten wird und die Konfiguration getauscht wird
- **THEN** wird er freigegeben und ein späteres Loslassen erzeugt kein zweites Release

#### Scenario: Gerät verloren

- **WHEN** das Gerät während gehaltener Eingabe verschwindet
- **THEN** werden alle davon abhängigen Ausgänge freigegeben und Zustände auf ihre Initialwerte gesetzt

### Requirement: Validierung mit Feldbezug

Ein Graph MUST vor dem Anwenden vollständig validiert werden: Knotentyp,
Parameter, Wertebereiche, Portnamen, Porttypen, Pflichteingänge,
Schleifenregel, Control- und Hardkey-Referenzen sowie LED-Besitz. Jeder Fehler
MUST Graph, Knoten und Feld nennen. Bei einem Fehler bleibt die bisherige
Konfiguration vollständig aktiv.

#### Scenario: Unbekannter Control

- **WHEN** ein Eingangsknoten auf ein Control verweist, das kein Profil kennt
- **THEN** meldet die Validierung `graphs.<id>.nodes.<knoten>.params.control` und die alte Konfiguration bleibt aktiv

#### Scenario: Pflichteingang fehlt

- **WHEN** ein Hardkey-Ausgang keine Leitung am Pflichteingang hat
- **THEN** meldet die Validierung den Knoten und den Port

#### Scenario: LED-Note doppelt

- **WHEN** zwei LED-Knoten oder ein LED-Knoten und das Executor-Feedback dieselbe LED-Note belegen
- **THEN** lehnt die Validierung ab und nennt beide Verwender

### Requirement: Tausch im Betrieb

Ein gespeicherter Graph SHALL ohne Dienstneustart über denselben atomaren
Pfad wie die übrige Konfiguration wirksam werden. Während des Tauschs MUST
Eingabe verworfen werden und gehaltene Ausgänge MUST freigegeben sein. Danach
wertet der Graph mit dem aktuellen Zustand der gehaltenen Eingänge aus, ohne
nachträglich Presses auszulösen.

#### Scenario: Speichern ohne Neustart

- **WHEN** ein Graph über die Oberfläche gespeichert wird
- **THEN** wirkt er ohne Dienstneustart und die Generation erhöht sich

#### Scenario: Taste beim Tausch gehalten

- **WHEN** eine Taste beim Tausch weiter gehalten wird
- **THEN** zeigt `held` des Eingangsknotens nach dem Tausch den gehaltenen Zustand, aber kein `pressed` wird nachgereicht

### Requirement: Fehlerisolierung

Ein Laufzeitfehler in einem Knoten SHALL den betroffenen Graphen stilllegen,
seine Ausgänge freigeben und den Fehler mit Graph, Knoten und Ursache im Status
und im Log melden. Mapping, andere Graphen und die Eingabeverarbeitung MUST
weiterlaufen.

#### Scenario: Knoten wirft einen Fehler

- **WHEN** die Auswertung eines Knotens eine Ausnahme auslöst
- **THEN** meldet der Status den Graphen als gestört, seine Ausgänge sind freigegeben und die MA-Tasten des Mappings funktionieren weiter

### Requirement: Standard-Szenarien als impliziter Graph

Die bisherigen Felder für Screen-Modus (`mapping.keys.*.screen_mode`,
`mapping.screen_encoders`, `mapping.screen_mode.momentary`), Auflösung
(`mapping.resolution`) sowie Modus-, Fine- und Nipple-LED (`[led]`) MUST in
einen impliziten, schreibgeschützten Graphen kompiliert werden und das
bisherige Verhalten exakt erhalten. Mit `[graph] standard_scenarios = "off"`
entfällt der implizite Graph.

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

### Requirement: Übernehmen der Standard-Szenarien

Der implizite Graph SHALL sich als normaler Graph in die Konfiguration
übernehmen lassen. Die Übernahme MUST den Graphen schreiben, die Standard-
Szenarien abschalten und das Verhalten nicht verändern. Die Werte der
bisherigen Felder (Farben, Helligkeiten, Noten) werden in die Knotenparameter
kopiert.

#### Scenario: Übernahme ohne Verhaltensänderung

- **WHEN** der Benutzer den impliziten Graphen übernimmt
- **THEN** zeigt `GET /api/config` einen neuen Graphen mit Knoten und Leitungen, `standard_scenarios = "off"` und das Verhalten am Gerät bleibt unverändert

#### Scenario: Doppelte Wirkung ausgeschlossen

- **WHEN** ein übernommener Graph und der implizite Graph gleichzeitig aktiv wären
- **THEN** lehnt die Validierung die Konfiguration ab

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

Der Daemon SHALL Signalwerte und Knotenzustände eines Graphen an die
Oberfläche melden, solange mindestens ein Beobachter angemeldet ist. Die
Meldung MUST nur Änderungen enthalten, auf höchstens zehn Meldungen pro
Sekunde begrenzt sein und keine Zugangsdaten enthalten. Ohne Beobachter MUST
keine Meldung entstehen.

#### Scenario: Wert ändert sich

- **WHEN** ein Beobachter angemeldet ist und eine Taste gedrückt wird
- **THEN** erhält er innerhalb einer Sekunde die neuen Werte der betroffenen Leitungen und Zustände

#### Scenario: Kein Beobachter

- **WHEN** keine Oberfläche einen Graphen beobachtet
- **THEN** werden keine Signalmeldungen erzeugt

#### Scenario: Schneller Encoder

- **WHEN** ein Encoder hundert Schritte pro Sekunde liefert
- **THEN** überschreitet die Meldefrequenz zehn pro Sekunde nicht und der letzte Wert ist enthalten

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
