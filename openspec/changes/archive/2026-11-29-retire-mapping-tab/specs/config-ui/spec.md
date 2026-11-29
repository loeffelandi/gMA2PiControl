# Spec Delta

## RENAMED Requirements

- FROM: `### Requirement: Geräte- und Mapping-Editor`
- TO: `### Requirement: Geräte-Editor`

- FROM: `### Requirement: Playback-Ziele im Mapping-Editor`
- TO: `### Requirement: Playback-Ziele im Zuweisungsdialog`

- FROM: `### Requirement: Dedupliziertes Lernen und vollständige Validierung im Mapping-Tab`
- TO: `### Requirement: Dedupliziertes Lernen und vollständige Validierung im Geräte-Tab`

- FROM: `### Requirement: Einheitliche Geräteauswahl`
- TO: `### Requirement: Geräteauswahl im Geräte-Tab`

## MODIFIED Requirements

### Requirement: Geräte-Editor

Die Oberfläche SHALL erkannte Geräte und deren logische Controls im Geräte-Tab
anzeigen und das Bearbeiten von Tasten-, Modifier- und Encoder-Belegungen
ermöglichen. Pro physischem Encoder MUST im Zuweisungsdialog zusätzlich das
Attribut-Ziel und der Screen-Encoder als Nummer (5–10 oder „keiner“) wählbar
sein. Vor dem Speichern MUST die Konfiguration mit denselben Regeln wie der
Daemon validiert werden; ungültige Ziele werden mit Feldbezug abgelehnt.

#### Scenario: Erkannte Geräte werden angezeigt

- **WHEN** der Geräte-Tab geöffnet wird
- **THEN** erscheinen die erkannten Geräte mit Name, Vendor-/Product-ID und ihren verfügbaren Controls

#### Scenario: Taste einer Aktion zuweisen

- **WHEN** eine Taste im Learn-Modus erfasst und einer Hardkey- oder CMD-Aktion zugewiesen wird
- **THEN** erscheint die Zuordnung auf der Fläche und in der Listenansicht, und die Validierung meldet keinen Fehler

#### Scenario: Ungültiges Encoder-Ziel

- **WHEN** ein Encoder auf Wheel 11 oder auf ein unbekanntes Attribut gesetzt wird
- **THEN** lehnt die API das Speichern mit einer Feldmeldung ab und die aktive Konfiguration bleibt unverändert

#### Scenario: Screen-Encoder-Namen bearbeiten

- **WHEN** im Zuweisungsdialog eines Encoders ein Screen-Encoder (Nummer 5–10) ausgewählt und gespeichert wird
- **THEN** enthält `mapping.screen_encoders` für den zugeordneten Slot genau diese Nummer und der Screen-Modus adressiert den entsprechenden Hardware-Encoder

#### Scenario: Screen-Encoder-Slot leeren

- **WHEN** für einen Encoder `— keiner —` als Screen-Encoder gewählt und gespeichert wird
- **THEN** fehlt der zugeordnete Slot in `mapping.screen_encoders` und im Screen-Modus sendet dieser Slot keine Frames

### Requirement: Playback-Ziele im Zuweisungsdialog

Der Geräte-Tab SHALL logische Controls, die als absoluter Wert konfiguriert
sind, gemeinsam mit Tasten und Encodern anzeigen und im Zuweisungsdialog je
Control ein Playback-Ziel mit Page, Executor, Art (`button` oder `fader`) und
optionaler Button-Nummer (`1..3`) bearbeiten lassen. Als Page MUST eine Zahl ab
1 oder `current` akzeptiert werden. Vor dem Speichern MUST die Oberfläche die
Wertebereichsprüfung durchführen und Fehler am betroffenen Feld anzeigen.

#### Scenario: Control einem Executor zuweisen

- **WHEN** der Benutzer für einen Fader das Ziel `page = 1`, `executor = 5`,
  `kind = "fader"` einträgt und speichert
- **THEN** wird die Konfiguration über den bestehenden Schreibendpunkt
  übernommen und das Ziel erscheint anschließend auf der Fläche und in der
  Listenansicht

#### Scenario: Aktuelle Master-Page wählen

- **WHEN** der Benutzer als Page `current` einträgt
- **THEN** speichert die Oberfläche `page = "current"` und das Ziel folgt der
  aktiven Master-Page

#### Scenario: Ungültiger Executor

- **WHEN** der Benutzer `executor = 0` oder eine Page eingibt, die weder eine
  Zahl ab 1 noch `current` ist
- **THEN** zeigt die Oberfläche den Fehler am Feld an und sendet keine
  Konfigurationsänderung

#### Scenario: Button-Nummer bei Fader-Ziel

- **WHEN** der Benutzer für `kind = "fader"` eine Button-Nummer einträgt
- **THEN** weist die Oberfläche auf den ungültigen Wert hin und verhindert das
  Speichern

### Requirement: Speichern der Checkbox

Beim Speichern des Schalters „Beschleunigt“ im Zuweisungsdialog MUST ein
eingeschalteter Wert als `accelerated = true` und ein ausgeschalteter Wert als
`accelerated = false` oder ohne Feld geschrieben werden. Lehnt das Backend die
Kombination ab, MUST der Dialog die Fehlermeldung am betroffenen Control
anzeigen und die bisherige Konfiguration behalten.

#### Scenario: Beschleunigung einschalten

- **WHEN** der Benutzer den Schalter für einen Encoder aktiviert und speichert
- **THEN** enthält das gespeicherte Playback-Ziel `accelerated = true`

#### Scenario: Beschleunigung ausschalten

- **WHEN** der Benutzer den Schalter für einen Encoder deaktiviert und speichert
- **THEN** enthält das gespeicherte Playback-Ziel kein aktives `accelerated`
  mehr und das Control wird wieder 1:1 übertragen

#### Scenario: Ungültige Kombination

- **WHEN** die Konfiguration den Schalter für ein Control speichert, das nicht
  als absoluter Encoder geführt wird
- **THEN** zeigt der Dialog die Fehlermeldung des Backends am Control an und
  behält die bisherige Konfiguration bei

### Requirement: Geräteflächen-Ansicht

Die Geräte-Seite SHALL je aktuell erkanntem Gerät dessen Layout als
schematische Fläche darstellen. Jede Zelle mit Control MUST ihre aktuelle
Belegung auf der gewählten Bank anzeigen. Geräte ohne Layout MUST als Liste
erscheinen; Geräte mit Layout MUST zwischen Fläche und Liste umschaltbar sein.
Konfigurierte, aber nicht angeschlossene Geräte MUST ausgeblendet werden.

#### Scenario: Cherry wird als Fläche dargestellt

- **WHEN** die Geräte-Seite geöffnet wird und für die Cherry ein Layout konfiguriert ist
- **THEN** erscheint die Tastatur als Raster mit den bedruckten Labels und ihren aktuellen Belegungen

#### Scenario: Gerät ohne Layout

- **WHEN** ein Gerät ohne Layout konfiguriert ist
- **THEN** zeigt die Seite für dieses Gerät die Listenansicht ohne Umschalter

#### Scenario: Gerät ist nicht angeschlossen

- **WHEN** ein konfiguriertes Gerät nicht erkannt wird
- **THEN** erscheint es nicht in der Geräte-Seite und seine Fläche wird nicht angeboten

### Requirement: Direktzuweisung über die Fläche

Ein Klick auf eine Zelle mit Control SHALL das Control auf der gewählten Bank
auswählen und seine Belegung im Panel unter der Fläche öffnen. Das Speichern
MUST über den bestehenden Konfigurations-Endpunkt erfolgen und die gesamte
Konfiguration serverseitig validieren. Bei einem Fehler MUST keine
Teiländerung gespeichert werden und die Meldung MUST Gerät, Bank und Control
nennen.

#### Scenario: Taste über die Fläche belegen

- **WHEN** eine Zelle angeklickt, im Panel ein Hardkey gewählt und gespeichert wird
- **THEN** erscheint die Belegung in der Zelle und in der Listenansicht desselben Geräts

#### Scenario: Ungültige Zuweisung

- **WHEN** das Panel ein unbekanntes Ziel speichern soll
- **THEN** bleibt die Konfiguration unverändert und die Fehlermeldung nennt Gerät, Bank und Control

### Requirement: Mehrfachauswahl auf einer Fläche

Die Fläche SHALL mehrere Controls desselben Geräts zur Mehrfachzuweisung
auswählen können: Ein Klick wählt ein Control, eine Checkbox am Control
(auch ohne Tastatur bedienbar, etwa auf dem Tablet) oder Shift- oder Strg-Klick
nimmt weitere hinzu oder heraus. Die Auswahlreihenfolge MUST der Klick-Reihenfolge
entsprechen und sichtbar sein. Ein Wechsel von Gerät oder Bank MUST die
Auswahl leeren. Controls verschiedener Geräte MUST NOT gemeinsam ausgewählt
werden können.

#### Scenario: Fünf Tasten auswählen

- **WHEN** eine Taste angeklickt und vier weitere mit Shift-Klick nacheinander hinzugenommen werden
- **THEN** sind sie in genau dieser Reihenfolge markiert und das Panel zeigt die Anzahl und die verteilte Zuweisung

#### Scenario: Auswahl per Checkbox auf dem Tablet

- **WHEN** ohne Tastatur bei drei Controls die Checkbox angetippt wird
- **THEN** sind sie in Tipp-Reihenfolge ausgewählt und eine Auswahlleiste zeigt die Anzahl, die Reihenfolge und „Auswahl leeren“

#### Scenario: Gerätewechsel leert die Auswahl

- **WHEN** bei bestehender Auswahl ein anderes Gerät geöffnet wird
- **THEN** ist die Auswahl leer

### Requirement: Verteilte Zuweisung

Das Panel SHALL für eine Mehrfachauswahl eine Aktion sowie einen Startwert und
eine Schrittweite annehmen. Bei Executor-Zielen MUST die Executor-Nummer je
ausgewähltem Control in Klick-Reihenfolge um die Schrittweite erhöht werden;
alle übrigen Felder MUST für alle Controls gleich bleiben. Vor dem Speichern
MUST eine Vorschau die resultierenden Ziele zeigen. Die Zuweisung MUST atomar
gespeichert werden.

#### Scenario: Executor 1 bis 5 verteilen

- **WHEN** fünf Tasten ausgewählt sind, Aktion Executor-Button, Startwert 1 und Schrittweite 1 gewählt werden
- **THEN** erhalten die Tasten in Klick-Reihenfolge die Executor-Nummern 1, 2, 3, 4 und 5

#### Scenario: Andere Schrittweite

- **WHEN** drei Tasten mit Startwert 10 und Schrittweite 5 zugewiesen werden
- **THEN** erhalten sie die Executor-Nummern 10, 15 und 20

#### Scenario: Aktion ohne Nummer

- **WHEN** mehrere Tasten dieselbe Command-Aktion erhalten
- **THEN** wird der unveränderte Befehl für alle ausgewählten Tasten gespeichert

#### Scenario: Fehler verhindert Teilzuweisung

- **WHEN** eine der verteilten Zuweisungen ungültig ist
- **THEN** wird keine der Zuweisungen gespeichert

### Requirement: Learn-Modus für die Control-Belegung

Der Lernmodus SHALL zusätzlich einen Durchlauf „Alle ungebundenen der Reihe
nach“ für die gewählte Bank anbieten, der die ungebundenen Controls in
Layout-Reihenfolge durchläuft. Das aktive Control MUST hervorgehoben, der
Fortschritt angezeigt und Überspringen, Abbrechen und Fertig angeboten werden.
Die gewählte Bank und ihr erwarteter MIDI-Kanal MUST während der Sitzung
sichtbar sein; die Bank darf nicht automatisch wechseln.

#### Scenario: Geführtes Anlernen

- **WHEN** der Durchlauf für Bank 2 gestartet und die erste physische Taste gedrückt wird
- **THEN** wird die Taste in Bank 2 gebunden, das nächste Control hervorgehoben und der Fortschritt aktualisiert

#### Scenario: Abbrechen ohne Speichern

- **WHEN** der Benutzer den Durchlauf abbricht
- **THEN** bleiben die gespeicherten Belegungen unverändert

### Requirement: Learn-Modus

Der Learn-Modus SHALL das nächste passende Ereignis samt Rohcode oder Bank-Note
erfassen, beim Encoder-Lernen das erste Control fixieren und ein ausbleibendes
Key-Up nach höchstens zwei Sekunden freigeben. Neben Tasten und Encodern MUST
eine Lernart „beliebig“ bestehen, bei der das erste Ereignis die Art bestimmt.
Die Oberfläche MUST einen Abbrechen-Knopf bieten, bei Timeout oder Abbruch alle
Schaltflächen freigeben und beim Verlassen des Tabs laufende Sitzungen
abbrechen.

#### Scenario: Taste lernen

- **WHEN** der Learn-Modus für Tasten aktiv ist und eine Taste (auch auf einem
  gebankten MIDI-Gerät) gedrückt wird
- **THEN** zeigt das UI den logischen Control-Namen und den Rohcode oder die
  Note an und sendet keinen MA2-Frame

#### Scenario: Encoder lernen

- **WHEN** der Learn-Modus für einen Encoder aktiv ist und der Encoder gedreht wird
- **THEN** bleibt das zuerst bewegte Control fixiert und das UI zeigt Achse,
  Richtung und Detents an

#### Scenario: Timeout ohne Eingabe

- **WHEN** im Learn-Modus innerhalb der Frist keine passende Eingabe erfolgt
- **THEN** endet der Modus, alle „Lernen“-Schaltflächen sind wieder aktiv und
  der normale Betrieb läuft weiter

#### Scenario: Abbruch durch den Benutzer

- **WHEN** der Benutzer abbricht oder den Tab verlässt
- **THEN** wird die Sitzung abgebrochen und die bisherige Konfiguration bleibt
  aktiv

#### Scenario: Fehlendes Key-Up blockiert den Betrieb nicht

- **WHEN** eine gelernte Taste kein Key-Up liefert
- **THEN** endet die Nachlaufsperre spätestens nach zwei Sekunden

#### Scenario: Beliebige Lernart

- **WHEN** der Learn-Modus mit der Lernart „beliebig“ läuft und zuerst ein Encoder gedreht wird
- **THEN** erfasst er den Encoder wie beim Encoder-Lernen; wird zuerst eine Taste gedrückt, erfasst er die Taste

### Requirement: Beschleunigung in der Geräteansicht

Die Gerätefläche SHALL für ein Control, das im Profil `kind = "encoder"` hat und
ein Fader-Ziel erhält, im Zuweisungsdialog einen Schalter „Beschleunigt“
anbieten. Der Schalter MUST den Wert `accelerated` des effektiven
Playback-Ziels lesen und schreiben; eine eigene Geräte- oder Bank-Einstellung
MUST NOT entstehen. Ohne gespeicherten Wert MUST der Schalter ausgeschaltet
sein.

#### Scenario: Absoluter Encoder mit Fader-Ziel

- **WHEN** ein Control im Profil als Encoder geführt wird und ein Fader-Ziel hat
- **THEN** zeigt der Zuweisungsdialog den Schalter „Beschleunigt“ und spiegelt den gespeicherten Wert wider

#### Scenario: Physischer Fader oder Button-Ziel

- **WHEN** das Control als Fader geführt wird oder das Ziel ein Button ist
- **THEN** wird kein Beschleunigungs-Schalter angeboten

#### Scenario: Schalter in einer Bank

- **WHEN** bei gewählter Bank 2 der Schalter gesetzt wird und dort noch kein Eintrag existiert
- **THEN** legt der Editor einen Eintrag der Bank-Ebene mit dem effektiven Ziel und `accelerated = true` an, ohne den globalen Eintrag zu verändern

#### Scenario: Schalter bei Mehrfachzuweisung

- **WHEN** mehrere absolute Encoder gleichzeitig ein Fader-Ziel mit aktivem Schalter erhalten
- **THEN** tragen alle erzeugten Ziele `accelerated = true`

#### Scenario: Abgelehnte Kombination

- **WHEN** das Backend den Schalter für ein Control ablehnt, das nicht als absoluter Encoder geführt wird
- **THEN** zeigt der Editor die Fehlermeldung am Control und behält die bisherige Konfiguration

### Requirement: Sustain-Palette als UI-Akzent

Die Basisfarben MUST `#0A0A0A` (Hintergrund), `#F5F5F0` (Text) sowie
`#1A1A1A`/`#2A2A2A` (Flächen) entsprechen. Als Akzent-, Aktions- und
Aktivfarbe MUST Grün (`#6CBB89`, `#4A9A6A`, `#7DD49B`) verwendet werden. Blau
MUST NOT in diesen Rollen erscheinen.

#### Scenario: Kein Blau mehr in der Oberfläche

- **WHEN** die Seiten Status, Geräte, Verdrahtung, Netzwerk und Konfiguration durchgesehen werden
- **THEN** erscheint keine der bisherigen Blautöne als Akzent, Button- oder Aktivfarbe

#### Scenario: Aufkleberfarben bleiben unterscheidbar

- **WHEN** eine Gerätefläche mit Aufkleberfarben aus `config.toml` dargestellt wird
- **THEN** bleiben `green`, `blue`, `red`, `yellow`, `grey`, `black` und `white` als eigenständige, unterscheidbare Farben erhalten

### Requirement: Dedupliziertes Lernen und vollständige Validierung im Geräte-Tab

Der Geräte-Tab SHALL `learnStore`-Zustände deduplizieren, damit ein früheres
Lernergebnis keine neu gestartete Sitzung beendet, leere `hardkey`-Modifier vor
dem Speichern mit Fehlermeldung abweisen, frei benannte `relative-encoder` über
`encoder_id` auflösen und unbelegte Bank-Controls nicht als Note `0` anzeigen.

#### Scenario: Zweites Lernen wird nicht durch alten Status beendet

- **WHEN** nach einer beendeten Learn-Sitzung eine zweite Learn-Sitzung im
  Geräte-Tab gestartet wird und reguläre Status-Events eintreffen
- **THEN** bleibt die neue Learn-Sitzung aktiv, bis eine neue Eingabe, ein
  Timeout oder ein Abbruch eintrifft

### Requirement: Scope und effektive Belegung

Jede Zuweisung SHALL einen expliziten Scope besitzen: `global` oder
`Gerät + Bank`. Die Oberfläche MUST die effektive Belegung eines Controls auf
der gewählten Bank anzeigen und ihre Herkunft kennzeichnen: expliziter
Bank-Eintrag, expliziter globaler Eintrag, geerbter globaler Eintrag, geerbt
mit Bank-Offset oder Default. Ein Scope-Wechsel MUST als eigene Entscheidung
erfolgen und darf eine geerbte Belegung nicht stillschweigend in einen
expliziten Eintrag umwandeln.

#### Scenario: Geerbter Executor mit Bank-Offset

- **WHEN** global Executor 1 auf Page 1 gemappt ist und im Geräte-Tab Bank 2 mit Bankgröße 5 gewählt wird
- **THEN** zeigt die Oberfläche Executor 6 als geerbtes Ziel mit Bank-Offset und nicht als expliziten Bank-Eintrag

#### Scenario: Expliziter Bank-Eintrag

- **WHEN** für Bank 2 ein eigener Executor gespeichert ist
- **THEN** wird dieser Eintrag als explizit für Bank 2 angezeigt und der globale Eintrag bleibt unverändert

#### Scenario: Global ändern

- **WHEN** im Geräte-Tab ein Playback-Ziel im globalen Scope geändert wird
- **THEN** wirkt die Änderung auf alle Bänke ohne expliziten Override und wird dort als geerbt angezeigt

#### Scenario: Scope-Wechsel

- **WHEN** der Benutzer eine geerbte Belegung bearbeitet und „nur diese Bank“ wählt
- **THEN** entsteht ein expliziter Bank-Eintrag; bei „global“ wird der globale Eintrag geändert

#### Scenario: Bank 1 mit vorhandenem Layer

- **WHEN** für Bank 1 ein Layer-Eintrag des Controls existiert und die Belegung im Bank-Scope geändert wird
- **THEN** wird dieser Layer-Eintrag geändert und die Änderung nicht stattdessen global daneben gespeichert

#### Scenario: Bank 1 ohne Layer

- **WHEN** für Bank 1 kein Layer-Eintrag existiert und die Belegung geändert wird
- **THEN** zeigt die Oberfläche die globale Ebene als Ziel und bietet „nur diese Bank“ als bewusste Alternative an

### Requirement: Belegung bearbeiten, überschreiben und entfernen

Der gemeinsame Zuweisungsdialog SHALL alle Aktionen anbieten und eine Belegung
ausdrücklich entfernen können. Beim Entfernen eines Bank-Eintrags MUST die
geerbte globale Belegung wieder sichtbar werden; beim Entfernen eines globalen
Eintrags MUST die Belegung in allen Bänken ohne Override verschwinden. Ungenutzte
Felder einer Aktion MUST beim Speichern auf `null` gesetzt werden, damit ein
Aktionswechsel keine widersprüchlichen Felder hinterlässt.

#### Scenario: Bank-Override entfernen

- **WHEN** ein expliziter Bank-Eintrag entfernt wird und ein globales Ziel existiert
- **THEN** zeigt die Bank anschließend wieder das geerbte globale Ziel

#### Scenario: Globalen Eintrag entfernen

- **WHEN** ein globaler Eintrag entfernt wird und einzelne Bänke Overrides besitzen
- **THEN** verschwindet die Belegung nur in den Bänken ohne Override; die Overrides bleiben erhalten

#### Scenario: Hardkey zu Command wechseln

- **WHEN** eine Taste von Hardkey auf Command umgestellt wird
- **THEN** enthält die gespeicherte Belegung nur noch das Command und kein Hardkey-Feld

#### Scenario: Button zu Fader wechseln

- **WHEN** ein Playback-Ziel von Button auf Fader umgestellt wird
- **THEN** wird die Button-Nummer nicht mitgespeichert und das Backend akzeptiert die Belegung

#### Scenario: Screen-Encoder leeren

- **WHEN** ein Encoder von Screen-Encoder auf Attribut umgestellt oder der Screen-Encoder entfernt wird
- **THEN** ist der zugehörige Screen-Encoder-Eintrag nicht mehr vorhanden und der Screen-Modus adressiert diesen Slot nicht mehr

#### Scenario: Modifier bearbeiten

- **WHEN** ein Modifier im Zuweisungsdialog auf Hardkey oder lokal umgestellt wird
- **THEN** enthält die Belegung genau eine der beiden Varianten und der Modifier ist auf Fläche und Liste sichtbar

### Requirement: Gemeinsamer Zustand und Validierung

Geräte-Tab und Verdrahtung SHALL denselben Konfigurationszustand verwenden.
Eine in einem Tab gespeicherte Änderung MUST im anderen Tab ohne vollständiges
Neuladen sichtbar sein. Validierungsfehler MUST am betroffenen Feld angezeigt
werden. Ein veralteter Entwurf MUST erkannt werden, bevor er eine neuere
Konfiguration überschreibt.

#### Scenario: Änderung im anderen Tab sichtbar

- **WHEN** im Geräte-Tab eine Taste als Screen-Modus-Taste belegt und anschließend zur Verdrahtung gewechselt wird
- **THEN** zeigen die Standard-Szenarien die Taste als Toggle-Eingang ohne Seitenneuladen

#### Scenario: Feldfehler

- **WHEN** das Backend eine ungültige Page, einen ungültigen Executor oder einen unzulässigen Transport ablehnt
- **THEN** liefert `PUT /api/config` den Feldbezug (`field`), die Meldung erscheint am betroffenen Feld und die bisherige Konfiguration bleibt aktiv

#### Scenario: Veralteter Entwurf

- **WHEN** ein Tab einen Entwurf hält, während die Konfiguration an anderer Stelle weitergeschrieben wurde
- **THEN** meldet das Speichern den Konflikt und überschreibt die neuere Konfiguration nicht

### Requirement: Sichtbarer Vorrang der Belegungen

Der Geräte-Tab SHALL Vorrangkonflikte zwischen Layer-Key, Playback-Ziel und
Modifier oder globalem Key gemäß der Laufzeitauflösung kennzeichnen: Layer-Key
vor Playback-Ziel vor globalem Key und Modifier, nur bei Tastenereignissen.

#### Scenario: Vorrangkonflikt

- **WHEN** dasselbe Control in der gewählten Bank gleichzeitig einen Layer-Key und ein Playback-Ziel besitzt
- **THEN** kennzeichnen Fläche und Liste den Vorrang des Layer-Keys gegenüber dem Playback-Ziel

#### Scenario: Playback gegen globalen Key

- **WHEN** ein Control ein Playback-Ziel und nur einen globalen Key besitzt
- **THEN** kennzeichnet die Oberfläche das Playback-Ziel als wirksam und den globalen Key als überdeckt

#### Scenario: Kein Konflikt bei Wertecontrols

- **WHEN** ein Encoder oder Fader ein Playback-Ziel besitzt
- **THEN** zeigt die Oberfläche keinen Layer-Key-Konflikt an, weil Layer-Keys nur Tastenereignisse betreffen

### Requirement: Geräteauswahl im Geräte-Tab

Der Geräte-Tab SHALL nur erkannte Geräte zur Bearbeitung anbieten. Die Auswahl
eines Geräts und einer Bank MUST beim Wechsel in einen anderen Tab und zurück
erhalten bleiben, sofern das Gerät weiterhin erkannt wird.

#### Scenario: Nicht erkanntes Gerät

- **WHEN** ein konfiguriertes Gerät nicht angeschlossen ist
- **THEN** erscheint es im Geräte-Tab nicht als bearbeitbarer Eintrag

#### Scenario: Erkanntes Gerät

- **WHEN** ein Gerät erkannt wird
- **THEN** ist es im Geräte-Tab mit seinen Controls und Bankdaten verfügbar

#### Scenario: Gerät verschwindet beim Tab-Wechsel

- **WHEN** das gewählte Gerät zwischen zwei Tab-Wechseln nicht mehr erkannt wird
- **THEN** wird die Auswahl verworfen und ein anderes erkanntes Gerät oder der Leerzustand angezeigt

#### Scenario: Tab-Wechsel

- **WHEN** im Geräte-Tab ein Gerät und eine Bank gewählt sind, zur Verdrahtung und zurück gewechselt wird
- **THEN** ist dieselbe Auswahl vorbelegt, sofern das Gerät weiterhin erkannt wird

### Requirement: Einfache Ansicht der Standard-Szenarien

Die Verdrahtung SHALL in der Ansicht „Standard-Szenarien“ die Parameter der
Szenarien bearbeiten lassen: Wählt der Benutzer einen Knoten, zeigt der
Inspektor die Konfigurationsfelder, aus denen der Knoten entsteht (Note,
Farben, Helligkeit der Modus-, Fine- und Nipple-LED). Der Geräte-Tab MUST
diese Felder nicht mehr anbieten. Sind die Standard-Szenarien abgeschaltet,
MUST der Inspektor das anzeigen und die wirkungslosen Felder nicht editierbar
anbieten.

#### Scenario: Einfache Bearbeitung

- **WHEN** der Benutzer in den Standard-Szenarien den Knoten der Modus-LED wählt, die Farbe im Screen-Modus ändert und speichert
- **THEN** wirkt die Änderung ohne Dienstneustart auf die Modus-LED und der angezeigte Graph trägt den neuen Wert

#### Scenario: Standard-Szenarien abgeschaltet

- **WHEN** die Standard-Szenarien abgeschaltet sind
- **THEN** zeigt der Inspektor den Hinweis, dass ein eigener Graph die Szenarien ersetzt hat, und keine editierbaren, wirkungslosen LED-Felder

#### Scenario: Knoten ohne eigenes Feld

- **WHEN** der Benutzer eine Toggle-Taste oder den Modifier der Standard-Szenarien wählt
- **THEN** nennt der Inspektor, aus welcher Belegung der Knoten stammt, und verweist für das Ändern in den Geräte-Tab

#### Scenario: Keine Szenario-Felder im Geräte-Tab

- **WHEN** der Geräte-Tab geöffnet wird
- **THEN** bietet er keine Felder für Modus-, Fine- und Nipple-LED, Modifier oder Screen-Encoder-Slots an; die LED-Ausgabe liegt in den Geräteeinstellungen, die Executor-Rückmeldung im Reiter „Feedback“

#### Scenario: Gemeinsame Zuweisungen bleiben gemeinsam

- **WHEN** eine Taste im Geräte-Tab als Screen-Modus-Taste belegt wird
- **THEN** zeigen die Standard-Szenarien sie als Toggle-Eingang, und der Inspektor dieses Knotens verweist auf dieselbe Belegung im Geräte-Tab

## ADDED Requirements

### Requirement: Vollständige Merge-Patches und Inventar im Geräte-Tab

Die Oberfläche SHALL beim Ändern einer Zuweisung abgelöste Variantenfelder mit
`null` löschen, nach erfolgreichem Speichern ihre Ausgangsmengen aktualisieren
und im Geräte-Tab auch Controls aus `controls.inventory` und `controls.banks`
einschließlich der `accelerated`-Option anbieten.

#### Scenario: Aktionsart im Geräte-Tab wechseln

- **WHEN** eine bestehende Taste von `hardkey` auf `command` oder ein Playback
  von `button` auf `fader` umgestellt wird
- **THEN** setzt der Patch abgelöste Felder auf `null` und speichert ohne `422`

#### Scenario: MIDICRAFT-Encoder im Geräte-Tab beschleunigen

- **WHEN** ein gebanktes Gerät wie `midicraft-enc` angeschlossen ist
- **THEN** bietet der Zuweisungsdialog den Schalter „Beschleunigt“ für dessen
  Inventar-Encoder an und speichert Änderungen korrekt


### Requirement: Ein Zuweisungsmodell im Geräte-Tab

Fläche, Listenansicht und Zuweisungsdialog des Geräte-Tabs SHALL dieselben
Zuweisungsobjekte bearbeiten und dieselben Aktionen anbieten: Hardkey, Command,
Screen-Modus, Screen-Auswahl, Encoder-Klick, Playback-Ziel, Encoder-Ziel,
Screen-Encoder und Modifier. Eine Aktion mit demselben Control und demselben
Scope MUST unabhängig von der Ansicht exakt dieselbe Konfiguration erzeugen.

#### Scenario: Hardkey aus Fläche und Liste

- **WHEN** derselbe Hardkey einmal über die Fläche und einmal über die Listenansicht demselben Control im globalen Scope zugewiesen wird
- **THEN** enthält die gespeicherte Konfiguration in beiden Fällen denselben Hardkey und keine zusätzlichen Felder

#### Scenario: Playback mit Beschleunigung

- **WHEN** ein absoluter Encoder ein Fader-Ziel mit aktiver Beschleunigung erhält
- **THEN** zeigen Fläche, Liste und Dialog dasselbe Ziel mit derselben Art und `accelerated`

#### Scenario: Playback-Transport

- **WHEN** ein Button-Ziel mit `transport = "midi"` gespeichert wird
- **THEN** zeigt der Dialog beim erneuten Öffnen denselben Transport und erzeugt für dasselbe Ziel denselben Patch

#### Scenario: Transport bei Fader-Ziel

- **WHEN** ein Playback-Ziel von Button mit `transport = "midi"` auf Fader umgestellt wird
- **THEN** enthält die gespeicherte Belegung keinen `transport` und das Backend akzeptiert sie

#### Scenario: Entfernen

- **WHEN** eine bestehende Belegung entfernt wird
- **THEN** ist sie anschließend weder auf der Fläche noch in der Liste vorhanden


### Requirement: Vollständiges Control-Inventar im Geräte-Tab

Der Geräte-Tab SHALL seine Control-Auswahl aus dem vollständigen
Control-Inventar eines Profils bilden, einschließlich Inventar, Noten,
absoluten Werten, Encodern und Bänken. Ein Control, das nur im Inventar oder
nur in einer Bank geführt wird, MUST auswählbar sein. Der Zuweisungsdialog MUST
den globalen und den Bank-Scope anbieten.

#### Scenario: MIDICRAFT-Control im Geräte-Tab

- **WHEN** ein MIDICRAFT-Profil seine Fader nur über Inventar und Banknoten führt
- **THEN** erscheinen diese Fader in Fläche und Liste als auswählbare Controls

#### Scenario: Nur in einer Bank gebundenes Control

- **WHEN** ein Control ausschließlich in Bank 2 eine Note besitzt
- **THEN** ist es für Bank 2 auswählbar und zeigt dort seine Belegung; in anderen Bänken weist die Liste es als nicht gebunden aus

#### Scenario: Beide Scopes

- **WHEN** der Zuweisungsdialog für ein Control einer gewählten Bank geöffnet wird
- **THEN** kann der Benutzer zwischen „global“ und „nur diese Bank“ wählen


### Requirement: Kein Mapping-Tab

Die Oberfläche SHALL keinen Tab „Mapping“ mehr anbieten. Eine gespeicherte
oder verlinkte Auswahl dieses Tabs MUST auf den Geräte-Tab führen.

#### Scenario: Navigation

- **WHEN** die Oberfläche geladen wird
- **THEN** enthält die Navigation keinen Eintrag „Mapping“

#### Scenario: Alte Auswahl

- **WHEN** der Browser zuletzt den Tab „Mapping“ gespeichert hatte
- **THEN** öffnet die Oberfläche den Geräte-Tab

### Requirement: Belegung unter der Fläche

Ein Klick, Rechtsklick oder langes Drücken auf ein Control SHALL es auswählen
und unter der Fläche ein Panel öffnen, das in einem Satz sagt, was das Control
tut, und es bearbeiten lässt. Das Panel MUST die Reiter „Control“ und
„Feedback“ haben und ersetzt den bisherigen Zuweisungsdialog; alle Regeln für
den Zuweisungsdialog gelten für dieses Panel. Ohne Auswahl MUST die Fläche
erklären, dass ein Klick auf ein Control dessen Belegung zeigt.

#### Scenario: Taste anklicken

- **WHEN** der Benutzer auf der Cherry eine Taste mit Executor-Ziel anklickt
- **THEN** zeigt das Panel unter der Fläche „Drücken: Executor 5, Taste 1, Page 1“ mit Herkunft und den Feldern zum Ändern

#### Scenario: Rechtsklick

- **WHEN** der Benutzer mit der rechten Maustaste auf eine Taste klickt
- **THEN** öffnet sich dasselbe Panel und kein Kontextmenü des Browsers

#### Scenario: Freies Control

- **WHEN** der Benutzer ein unbelegtes Control anklickt
- **THEN** sagt das Panel „Nicht belegt“ und bietet die Aktionen zum Belegen an

### Requirement: Reiter Control

Der Reiter „Control“ SHALL zeigen und bearbeiten, was das Bedienen des
Controls auslöst, einschließlich Scope und Herkunft. Einstellungen, die für
eine ganze Gruppe von Controls gelten (Auflösung und Beschleunigung der
Encoder, Beschleunigung der Wertencoder), MUST bei jedem betroffenen Control
erscheinen und als „gilt für alle …“ gekennzeichnet sein.

#### Scenario: Encoder-Beschleunigung

- **WHEN** der Benutzer einen Attribut-Encoder auswählt, im Reiter „Control“ die Beschleunigungskurve ändert und speichert
- **THEN** enthält `mapping.encoder_acceleration.curve` den neuen Wert, der Hinweis nennt, dass er für alle Attribut-Encoder gilt, und er wirkt ohne Dienstneustart

#### Scenario: Taste ohne Gruppeneinstellung

- **WHEN** der Benutzer eine Taste mit Hardkey-Belegung auswählt
- **THEN** zeigt der Reiter nur die Belegung und keine Encoder-Einstellungen

### Requirement: Reiter Feedback

Der Reiter „Feedback“ SHALL in einem Satz sagen, was die LED des Controls
anzeigt und woher das kommt: Executor-Rückmeldung des Ziels, ein LED-Knoten
eines Graphen oder der Standard-Szenarien, oder nichts. Einstellungen der
Executor-Rückmeldung MUST dort bearbeitbar und als für das Gerät oder alle
Geräte geltend gekennzeichnet sein. Kommt die LED aus einem Graphen, MUST ein
Verweis zum Knoten in der Verdrahtung führen.

#### Scenario: Executor-Rückmeldung

- **WHEN** eine Midicraft-Taste mit Executor-Ziel ausgewählt und der Reiter „Feedback“ geöffnet wird
- **THEN** sagt der Reiter, dass die LED den Zustand dieses Executors zeigt, und bietet Aus-Zustand und Ersatzfarbe mit dem Hinweis „gilt für alle Tasten von midicraft-enc“ an

#### Scenario: LED aus den Standard-Szenarien

- **WHEN** die Nipple-Taste des ASL ausgewählt und der Reiter „Feedback“ geöffnet wird
- **THEN** sagt der Reiter, dass die Nipple-LED der Standard-Szenarien leuchtet, solange die Taste gedrückt ist, und verweist auf diesen Knoten in der Verdrahtung

#### Scenario: Keine LED

- **WHEN** ein Control ohne LED ausgewählt wird
- **THEN** sagt der Reiter, dass dieses Control keine Rückmeldung hat

### Requirement: Geräteeinstellungen

Einstellungen, die ein ganzes Gerät betreffen (Bankgröße, Bänke, LED-Ausgabe
mit Gerät und MIDI-Kanälen), SHALL hinter einem Knopf „Einstellungen“ am Gerät
liegen. Unterhalb der Fläche MUST der Geräte-Tab keine Einstellungsabschnitte
zeigen, nur das Panel der Auswahl.

#### Scenario: Bänke einstellen

- **WHEN** der Benutzer am Gerät „Einstellungen“ öffnet und die Bankgröße auf 10 setzt und speichert
- **THEN** ist die Bankgröße gespeichert und der Geräte-Tab zeigt darunter weiterhin keine Einstellungsabschnitte

#### Scenario: LED-Ausgabe

- **WHEN** der Benutzer in den Einstellungen des ASL „LEDs am ASL schalten“ ausschaltet
- **THEN** ist `led.enabled = false` gespeichert und die Einstellungen nennen, dass Modus-, Fine- und Nipple-LED dann dunkel bleiben

### Requirement: Einträge ohne verbundenes Gerät

Belegungen für Controls, die kein erkanntes Gerät führt, SHALL als eigener
Eintrag „Ohne Gerät“ in der Geräteliste erscheinen, mit Anzahl, und sich dort
einzeln entfernen lassen. Ist kein solcher Eintrag vorhanden, MUST der Eintrag
fehlen.

#### Scenario: Verwaisten Eintrag entfernen

- **WHEN** eine Belegung für ein Control existiert, das kein angeschlossenes Gerät führt, und der Benutzer sie unter „Ohne Gerät“ entfernt
- **THEN** ist der Eintrag aus der Konfiguration gelöscht und verschwindet aus der Liste

#### Scenario: Keine verwaisten Einträge

- **WHEN** alle Belegungen zu erkannten Geräten gehören
- **THEN** zeigt die Geräteliste keinen Eintrag „Ohne Gerät“

### Requirement: Lernmodus im Geräte-Tab

Der Geräte-Tab SHALL einen Schalter „Lernen“ anbieten. Solange er an ist, MUST
ein bedientes bekanntes Control auf der Fläche markiert und im Panel geöffnet
werden; eine unbekannte Note MUST angezeigt und durch Klick auf ein Feld in der
gewählten Bank gebunden werden. Ob Taste oder Encoder, MUST sich aus dem
Ereignis ergeben. Es geht dabei kein Frame an die MA.

#### Scenario: Bekannte Taste

- **WHEN** „Lernen“ an ist und eine belegte Taste gedrückt wird
- **THEN** leuchtet sie auf der Fläche auf und das Panel zeigt ihre Belegung, ohne weiteren Klick

#### Scenario: Encoder ohne Vorauswahl

- **WHEN** „Lernen“ an ist und ein Encoder gedreht wird
- **THEN** wird der Encoder erkannt, obwohl vorher keine Lernart gewählt wurde

#### Scenario: Unbekannte Note binden

- **WHEN** „Lernen“ an ist, eine Midicraft-Taste mit noch ungebundener Note gedrückt und danach ein freies Feld angeklickt wird
- **THEN** ist die Note in der gewählten Bank diesem Control zugeordnet und gespeichert

#### Scenario: Note auf falschem Kanal

- **WHEN** die unbekannte Note nicht auf dem MIDI-Kanal der gewählten Bank kam
- **THEN** bindet ein Klick nichts und der Hinweis nennt den erwarteten Kanal

#### Scenario: Nur eine Sitzung

- **WHEN** im Inspektor der Verdrahtung bereits eine Lern-Sitzung läuft
- **THEN** ist der Schalter „Lernen“ gesperrt und nennt die laufende Sitzung

#### Scenario: Beenden

- **WHEN** der Benutzer „Lernen“ ausschaltet, den Tab wechselt oder 15 Sekunden nichts passiert
- **THEN** endet der Lernmodus und alle Bedienelemente sind wieder frei

## REMOVED Requirements

### Requirement: Checkbox je absolutem Encoder

**Reason**: Die Zeilen des Mapping-Tabs mit eigener Checkbox entfallen.
**Migration**: Der Schalter „Beschleunigt“ im Zuweisungsdialog des Geräte-Tabs
(Requirement „Beschleunigung in der Geräteansicht“) liest und schreibt denselben
Wert `accelerated`.

### Requirement: Parität der Lernwege

**Reason**: Es gibt nur noch einen Tab für Belegungen; eine Paritätsregel
zwischen zwei Tabs ist gegenstandslos.
**Migration**: Requirement „Lernmodus im Geräte-Tab“.

### Requirement: Vollständige Merge-Patches und Inventar im Mapping-Editor

**Reason**: Der Mapping-Editor entfällt.
**Migration**: Requirement „Vollständige Merge-Patches und Inventar im
Geräte-Tab“ mit denselben Regeln für den Zuweisungsdialog des Geräte-Tabs.

### Requirement: Gemeinsames Zuweisungsmodell

**Reason**: Die Gleichheit zweier Tabs ist mit nur einem Zuweisungsort
gegenstandslos.
**Migration**: Requirement „Ein Zuweisungsmodell im Geräte-Tab“; das
Zuweisungsmodell selbst bleibt unverändert.

### Requirement: Vollständiges Control-Inventar und Bankdaten

**Reason**: Die Regel verglich Mapping- und Geräte-Tab.
**Migration**: Requirement „Vollständiges Control-Inventar im Geräte-Tab“; der
Zuweisungsdialog bietet beide Scopes.
