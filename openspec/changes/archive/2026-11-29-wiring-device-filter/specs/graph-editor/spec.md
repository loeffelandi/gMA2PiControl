# Spec Delta

## ADDED Requirements

### Requirement: Gliederung in Funktionen

Die Verdrahtungsansicht SHALL jeden Graphen in Funktionen gliedern: Gruppen von
Knoten, die über Leitungen zusammenhängen. Ein Verteiler (Knoten mit mindestens
acht verbundenen Nachbarknoten) MUST Funktionen nicht miteinander verbinden und
MUST zu jeder Funktion gehören, an die er angeschlossen ist. Knoten ohne
Leitung MUST gemeinsam unter „Nicht verdrahtet“ stehen.

#### Scenario: Standard-Szenarien gegliedert

- **WHEN** der Standard-Graph 19 Bankwahl-Ketten am Bank-Modifier sowie Screen-Modus, Nipple-LED und Fine-LED enthält
- **THEN** bietet die Ansicht 19 Bankwahl-Funktionen sowie je eine Funktion für Screen-Modus, Nipple-LED und Fine-LED an

#### Scenario: Verteiler gehört zu mehreren Funktionen

- **WHEN** der Bank-Modifier mit allen 19 Bankwahl-Ketten verbunden ist
- **THEN** gehört er zu jeder dieser Funktionen, und die Ketten bilden keine gemeinsame Funktion

#### Scenario: Unverdrahtete Knoten

- **WHEN** ein Graph zwei Knoten ohne jede Leitung enthält
- **THEN** stehen beide unter „Nicht verdrahtet“

### Requirement: Namen und Gruppen von Funktionen

Jede Funktion MUST einen Namen tragen, der sich aus ihren Endknoten (Knoten ohne
ausgehende Leitung) ergibt: Typbezeichnung und Kennparameter wie Gerät, Bank
oder Taste. Gleich aufgebaute Funktionen MUST unter einer gemeinsamen
Überschrift mit Anzahl stehen und als Gruppe wählbar sein.

#### Scenario: Bankwahl zusammengefasst

- **WHEN** die Funktionsauswahl des Standard-Graphen geöffnet wird
- **THEN** stehen die 19 Bankwahl-Funktionen unter einer Überschrift mit der Anzahl 19, jede mit ihrer Bank im Namen

#### Scenario: Gruppe wählen

- **WHEN** der Bediener die Überschrift der Bankwahl-Gruppe wählt
- **THEN** sind alle 19 Bankwahl-Funktionen gewählt

### Requirement: Funktionsfilter

Die Ansicht SHALL eine Mehrfachauswahl der Funktionen anbieten. Sind Funktionen
gewählt, MUST sie genau deren Knoten zeigen, jede Funktion vollständig, und
Leitungen nur zwischen sichtbaren Knoten. Ohne Auswahl MUST jede zugelassene
Funktion sichtbar sein. Ein anderer Graph MUST ohne Filter beginnen.

#### Scenario: Eine Funktion allein

- **WHEN** im Standard-Graphen nur die Funktion Screen-Modus gewählt ist
- **THEN** zeigen Fläche und Liste genau die acht Knoten des Screen-Modus

#### Scenario: Auswahl leeren

- **WHEN** der Bediener „Alle“ in der Funktionsauswahl wählt
- **THEN** sind wieder alle vom Gerätefilter zugelassenen Funktionen sichtbar

#### Scenario: Anderer Graph

- **WHEN** bei aktivem Filter ein anderer Graph geöffnet wird
- **THEN** zeigt die Ansicht diesen Graphen ungefiltert

### Requirement: Mehrfach-Gerätefilter

Die Ansicht SHALL die Geräte des Graphen als Mehrfachauswahl anbieten. Sind
Geräte gewählt, MUST nur Funktionen mit mindestens einem Knoten eines gewählten
Geräts zugelassen sein, jeweils vollständig. Die Funktionsauswahl MUST nur
zugelassene Funktionen anbieten; nicht mehr zugelassene MUST abgewählt werden.

#### Scenario: Gerät schränkt Funktionen ein

- **WHEN** im Standard-Graphen nur `cherry-g86` gewählt ist
- **THEN** sind nur Funktionen mit einem Cherry-Knoten sichtbar und die Funktionsauswahl bietet nur diese an

#### Scenario: Funktion mit zwei Geräten bleibt ganz

- **WHEN** eine zugelassene Funktion Knoten von `midicraft-enc` und `asl-mk2-e4b3` enthält und nur `midicraft-enc` gewählt ist
- **THEN** bleibt die Funktion samt ASL-Knoten sichtbar

#### Scenario: Gewählte Funktion fällt heraus

- **WHEN** die Funktion Nipple-LED gewählt ist und der Bediener ein Gerät wählt, das in ihr nicht vorkommt
- **THEN** wird Nipple-LED abgewählt und ist ausgeblendet

#### Scenario: Kein Gerätebezug

- **WHEN** kein Knoten des Graphen einem Gerät zugeordnet ist
- **THEN** erscheint keine Geräteauswahl

### Requirement: Einheitliche Filteransicht

Fläche, Liste und Knotensuche MUST dieselbe sichtbare Menge verwenden. Ein
Filterwechsel MUST ausgeblendete Knoten aus der Auswahl nehmen. Bearbeiten und
Speichern MUST weiterhin den gesamten Graphen betreffen.

#### Scenario: Liste folgt der Fläche

- **WHEN** bei aktivem Filter die Listenansicht geöffnet wird
- **THEN** listet sie dieselben Knoten und Leitungen wie die Fläche

#### Scenario: Suche nur im Sichtbaren

- **WHEN** bei aktivem Filter nach einem Knoten gesucht wird, der ausgeblendet ist
- **THEN** meldet die Suche keinen Treffer

#### Scenario: Auswahl wird bereinigt

- **WHEN** zwei Knoten ausgewählt sind und einer durch einen Filterwechsel ausgeblendet wird
- **THEN** ist nur noch der sichtbare Knoten ausgewählt, und Löschen oder Kopieren betrifft nur ihn

#### Scenario: Speichern ungeachtet des Filters

- **WHEN** bei aktivem Filter ein Parameter geändert und gespeichert wird
- **THEN** bleibt der vollständige Graph einschließlich ausgeblendeter Knoten in der Konfiguration erhalten

### Requirement: Bearbeiten unter Filter blendet nicht aus

Solange ein Filter aktiv ist, MUST Bearbeiten keinen Knoten ausblenden: Neu
gesetzte oder eingefügte Knoten und Knoten, deren Leitungen gelöst werden,
MUST sichtbar bleiben, bis sich der Filter ändert. Die Ansicht MUST sichtbar
anzeigen, dass sie gefiltert ist.

#### Scenario: Neuer Knoten bleibt sichtbar

- **WHEN** bei aktivem Filter ein Knoten aus der Palette gesetzt wird
- **THEN** erscheint er auf der Fläche, obwohl er noch keine Leitung hat

#### Scenario: Leitung lösen

- **WHEN** bei aktivem Filter die einzige Leitung eines sichtbaren Knotens gelöscht wird
- **THEN** bleibt der Knoten sichtbar

#### Scenario: Hinweis auf Filter

- **WHEN** ein Funktions- oder Gerätefilter aktiv ist
- **THEN** zeigt die Ansicht einen Hinweis, dass sie gefiltert ist

### Requirement: Ansichts-Neuordnung bei Filterwechsel

Bei jedem Filterwechsel SHALL die Oberfläche die sichtbaren Funktionen als
getrennte Blöcke untereinander anordnen, in jedem Block Quellen links von
Endknoten, ohne Überlappung, Verteiler einmal links der Blöcke, und die Fläche
einpassen. Ohne Filter MUST die Ausgangslage gelten.

#### Scenario: Blöcke je Funktion

- **WHEN** der Bediener zwei Funktionen wählt
- **THEN** liegen deren Knoten in zwei getrennten Blöcken übereinander, ohne überlappende Knoten, und die Fläche ist auf sie eingepasst

#### Scenario: Zurück zur Ausgangslage

- **WHEN** der Bediener alle Filter leert
- **THEN** erscheinen alle Knoten wieder an ihren gespeicherten Positionen, in den Standard-Szenarien in deren üblicher Anordnung

### Requirement: Positionen unter Filter nur in der Ansicht

Bei aktivem Filter MUST Verschieben (Ziehen oder Tastatur) und „Anordnen“ nur
die gefilterte Ansicht ändern und MUST NOT Positionen im Entwurf ändern. Der
Filterhinweis MUST darauf hinweisen, dass Positionen in dieser Ansicht nicht
gespeichert werden.

#### Scenario: Ziehen unter Filter

- **WHEN** bei aktivem Filter ein Knoten verschoben und danach der Filter geleert wird
- **THEN** steht der Knoten wieder an seiner gespeicherten Position und der Entwurf zeigt keine Positionsänderung

#### Scenario: Entwurf bleibt unberührt

- **WHEN** bei aktivem Filter neu angeordnet, ein Knoten verschoben und „Anordnen“ gewählt wird
- **THEN** gilt der Entwurf weiterhin als ungeändert und Rückgängig bietet keinen Schritt an
