## MODIFIED Requirements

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
- **THEN** erzeugt er keine Wirkung, übernimmt keine Controls und bleibt in der Konfiguration erhalten

### Requirement: Standard-Szenarien als impliziter Graph

Die Felder der Standard-Funktionen (Screen-Modus, Auflösung, Modus-, Fine- und
Nipple-LED, Bank-Umschaltung) MUST in einen impliziten Graphen `standard`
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

## ADDED Requirements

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
