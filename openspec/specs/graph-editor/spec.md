# graph-editor Specification

## Purpose

Beschreibt die Oberfläche, in der Verdrahtungsgraphen gebaut, geprüft und im
Betrieb beobachtet werden: Zeichenfläche mit Palette, Leitungen und Inspektor,
Live-Werte, Entwurf und Speichern sowie der Umgang mit den Standard-Szenarien.

## Requirements

### Requirement: Tab Verdrahtung

Die Oberfläche SHALL einen Tab „Verdrahtung“ anbieten. Der Tab MUST den gespeicherten Graphen ohne Neuladen der Seite zeigen und fremde Generationen gebündelt nachladen. Ein sauberer Entwurf MUST den neuen Stand übernehmen und die Ansicht darauf rücken. Ein unsauberer Entwurf MUST nur gefragt werden, wenn die fremde Änderung einen Knoten oder eine Leitung trifft, die der Entwurf selbst geändert hat.

#### Scenario: Tab öffnen

- **WHEN** der Benutzer den Tab „Verdrahtung“ öffnet
- **THEN** sieht er die Graphen der aktiven Konfiguration und den zuletzt gewählten Graphen mit seinen Knoten und Leitungen an den gespeicherten Positionen

#### Scenario: Konfiguration ändert sich anderswo

- **WHEN** ein anderer Client die Konfigurationsgeneration ändert und der Entwurf des offenen Graphen sauber ist
- **THEN** zeigt die Fläche den neu gespeicherten Graphen, rückt die Ansicht darauf und meldet nicht „Entwurf veraltet“

#### Scenario: Generationen in kurzer Folge

- **WHEN** die Generation kurz hintereinander mehrfach steigt
- **THEN** läuft höchstens ein Neuladen; ein weiteres folgt erst, wenn das laufende geendet hat und die Generation inzwischen weiter ist

#### Scenario: Neuladen schlägt fehl

- **WHEN** das Neuladen mit einem Netzwerkfehler fehlschlägt
- **THEN** wird es erneut versucht, und „Laden fehlgeschlagen“ erscheint erst, wenn die Versuche fehlschlagen

#### Scenario: Offener Entwurf bei fremder Änderung

- **WHEN** ein Entwurf offen ist und die Generation sich extern ändert
- **THEN** wird der gespeicherte Stand neu geladen. Ohne Überlappung bleibt der Entwurf ohne Warnung. Mit Überlappung fragt die Fläche, bevor der Entwurf wechselt

#### Scenario: Entwurf ohne Überlappung

- **WHEN** ein unsauberer Entwurf offen ist und die fremde Änderung andere Knoten und Leitungen trifft als der Entwurf
- **THEN** bleibt der Entwurf erhalten, übernimmt den neuen gespeicherten Stand daneben und fragt nicht

#### Scenario: Entwurf mit Überlappung

- **WHEN** ein unsauberer Entwurf offen ist und die fremde Änderung einen Knoten oder eine Leitung trifft, die der Entwurf selbst geändert hat
- **THEN** fragt die Fläche, ob der Entwurf bleibt oder die Fläche den gespeicherten Stand übernimmt, und ändert den Entwurf bis zur Antwort nicht

#### Scenario: Frage nennt die Sitzung

- **WHEN** die Frage ein Stück betrifft und eine fremde Sitzung dieses Stück angefasst oder in ihrem letzten Schreibvorgang geändert hat
- **THEN** nennt die Frage den Namen dieser Sitzung

#### Scenario: Frage nennt das Stück

- **WHEN** die Frage einen Knoten oder eine Leitung betrifft, den der Filter ausblendet
- **THEN** nennt sie dieses Stück und öffnet den Filter nicht

#### Scenario: Einstellungsentwurf blockiert die Fläche nicht

- **WHEN** nur ein Einstellungsentwurf offen ist und die Generation sich extern ändert
- **THEN** übernimmt die Fläche den neuen Graphen und meldet nicht, dass ein Verdrahtungsentwurf behalten wurde

#### Scenario: Filter bleibt beim Nachladen

- **WHEN** ein Funktions- oder Gerätefilter aktiv ist und ein sauberer Entwurf den neuen Stand übernimmt
- **THEN** bleiben Filter, Blockanordnung und Ausschnitt, und ein Knoten außerhalb des Filters verschiebt den Ausschnitt nicht

### Requirement: Palette und Knoten setzen

Die Oberfläche SHALL eine durchsuchbare, nach Kategorie gegliederte Palette
aus dem Knotentyp-Katalog anbieten. Ein Knoten MUST per Ziehen oder per
Auswahl auf die Fläche gesetzt werden können und mit Standardparametern
beginnen. Die Palette MUST ohne seitenspezifischen Code neue Typen zeigen.

#### Scenario: Knoten suchen und setzen

- **WHEN** der Benutzer „Umschalter“ sucht und den Treffer auswählt
- **THEN** erscheint ein Umschalter-Knoten mit seinen Ports und Standardparametern auf der Fläche

#### Scenario: Neuer Typ im Katalog

- **WHEN** der Daemon einen weiteren Knotentyp meldet
- **THEN** erscheint er in der Palette ohne Änderung der Oberfläche

### Requirement: Leitungen ziehen mit Typprüfung

Der Benutzer SHALL Leitungen von einem Ausgang zu einem Eingang ziehen
können. Die Oberfläche MUST beim Ziehen passende Ziele hervorheben, typfremde
oder bereits belegte Eingänge ablehnen und den Grund nennen, und MUST eine
Leitung löschbar machen. Schleifen ohne Zustandsknoten MUST beim Verbinden
gemeldet werden.

#### Scenario: Passende Verbindung

- **WHEN** der Benutzer einen `bool`-Ausgang über einen `bool`-Eingang loslässt
- **THEN** entsteht die Leitung und ist im Entwurf enthalten

#### Scenario: Typfremdes Ziel

- **WHEN** der Benutzer einen `pulse`-Ausgang über einen `bool`-Eingang loslässt
- **THEN** entsteht keine Leitung und die Oberfläche nennt beide Typen

#### Scenario: Belegter Eingang

- **WHEN** der Benutzer eine zweite Leitung auf einen belegten Eingang zieht
- **THEN** fragt die Oberfläche, ob die bestehende Leitung ersetzt werden soll

#### Scenario: Schleife ohne Zustand

- **WHEN** eine Leitung eine Schleife ohne Zustandsknoten schließen würde
- **THEN** wird sie abgelehnt und die beteiligten Knoten werden markiert

### Requirement: Verdrahten ohne Ziehen

Jede Leitung MUST sich auch ohne Maus-Ziehen anlegen, ändern und löschen
lassen: Im Inspektor eines Knotens kann zu jedem Eingang die Quelle aus einer
Liste der typpassenden Ausgänge gewählt werden. Die Funktion MUST per Tastatur
bedienbar sein und die Liste nach Typ filtern.

#### Scenario: Quelle wählen

- **WHEN** der Benutzer im Inspektor eines LED-Knotens beim Eingang `on` einen passenden Ausgang aus der Liste wählt
- **THEN** entsteht dieselbe Leitung wie beim Ziehen

#### Scenario: Tastaturbedienung

- **WHEN** der Benutzer nur die Tastatur verwendet
- **THEN** kann er Knoten setzen, Parameter ändern, Leitungen anlegen und löschen

### Requirement: Parameter über den Katalog

Der Inspektor SHALL die Parameter eines Knotens mit den Feldkomponenten des
Konfigurationskatalogs darstellen, samt Wertebereich, Hilfe, Farbvorschau und
Control-Referenz. Fehler MUST am Feld erscheinen; solange ein Feld ungültig
ist, MUST Speichern gesperrt sein.

#### Scenario: Wertebereich

- **WHEN** der Benutzer einen Takt unter dem Minimalintervall eingibt
- **THEN** zeigt das Feld den gültigen Bereich und der Speichern-Schalter bleibt gesperrt

#### Scenario: Farbvorschau

- **WHEN** ein LED-Knoten einen Farbindex trägt
- **THEN** zeigt der Inspektor Index, Bezeichnung und Farbfeld, ohne ein LED-Frame zu senden

### Requirement: Control per Learn wählen

Der Inspektor eines Eingangsknotens SHALL das Control durch Betätigen der
Taste oder des Encoders am Gerät wählen lassen. Der Lernlauf MUST den
bestehenden Learn-Mechanismus verwenden, gehaltene Controls freigeben und
nach Abbruch den vorherigen Wert beibehalten.

#### Scenario: Taste lernen

- **WHEN** der Benutzer „Lernen“ wählt und eine Taste am Gerät drückt
- **THEN** trägt der Knoten das erkannte Control ein, ohne dass die Taste eine MA-Aktion auslöst

#### Scenario: Abbruch

- **WHEN** der Benutzer den Lernlauf abbricht
- **THEN** bleibt das bisherige Control erhalten

### Requirement: Live-Ansicht

Die Oberfläche SHALL die vom Daemon gemeldeten Signalwerte auf Leitungen und
Zustände in Knoten anzeigen: Pegel als an/aus, Impulse als kurzes Aufleuchten,
Zahlen mit Wert, Encoder-Schritte mit Richtung. Die Ansicht MUST beim Verlassen
des Tabs den Beobachter abmelden und ohne Daemon-Verbindung als veraltet
gekennzeichnet sein.

#### Scenario: Taste halten

- **WHEN** der Benutzer die Taste eines Eingangsknotens am Gerät hält
- **THEN** zeigen `held` und die daran hängenden Leitungen innerhalb einer Sekunde „an“

#### Scenario: Umschalter wechselt

- **WHEN** ein Umschalter seinen Zustand ändert
- **THEN** zeigt der Knoten den neuen Zustand und die nachfolgenden Leitungen folgen

#### Scenario: Tab verlassen

- **WHEN** der Benutzer den Tab wechselt
- **THEN** meldet die Oberfläche den Beobachter ab und der Daemon sendet keine Signalmeldungen mehr

#### Scenario: Verbindung verloren

- **WHEN** die Verbindung zum Daemon abbricht
- **THEN** kennzeichnet die Live-Ansicht die Werte als veraltet

### Requirement: Entwurf, Prüfung und Speichern

Änderungen am Graphen MUST zunächst im Entwurf liegen und erst mit
„Speichern“ über den gemeinsamen Konfigurationspfad angewendet werden.
Backend-Fehler MUST Knoten, Leitung oder Feld markieren und die bisherige
Konfiguration bleibt aktiv. Ein veralteter Entwurf MUST als Konflikt behandelt
werden. Verlassen mit ungespeicherten Änderungen MUST nachgefragt werden.

#### Scenario: Fehler an einem Knoten

- **WHEN** das Backend einen Parameter eines Knotens ablehnt
- **THEN** wird der Knoten markiert, die Meldung erscheint am Feld und der Entwurf bleibt unverändert erhalten

#### Scenario: Speichern wirkt sofort

- **WHEN** der Benutzer einen gültigen Entwurf speichert
- **THEN** wirkt der Graph ohne Dienstneustart und die Oberfläche zeigt ihn als gespeichert

#### Scenario: Veralteter Entwurf

- **WHEN** die Konfiguration zwischen Laden und Speichern geändert wurde
- **THEN** meldet das Speichern den Konflikt, ohne die neuere Konfiguration zu überschreiben

### Requirement: Rückgängig, Kopieren und Orientierung

Die Fläche SHALL Rückgängig und Wiederholen für Änderungen im Entwurf,
Kopieren, Einfügen und Löschen von Knotenauswahlen samt interner Leitungen,
Zoomen, Verschieben und eine Suche über Knoten anbieten. Kopierte Knoten
MUST neue Kennungen erhalten, kopierte Zustandsknoten ihren Initialwert.

#### Scenario: Rückgängig

- **WHEN** der Benutzer einen Knoten löscht und Rückgängig wählt
- **THEN** erscheint der Knoten mit seinen Leitungen wieder

#### Scenario: Auswahl kopieren

- **WHEN** der Benutzer zwei verbundene Knoten kopiert und einfügt
- **THEN** entstehen zwei neue Knoten mit neuen Kennungen und der verbindenden Leitung

#### Scenario: Knoten suchen

- **WHEN** der Benutzer in einem großen Graphen nach einem Namen sucht
- **THEN** springt die Ansicht zum Treffer und hebt ihn hervor

### Requirement: Graphen verwalten

Der Benutzer SHALL Graphen anlegen, benennen, duplizieren und löschen sowie
genau einen davon aktivieren können. Die Liste MUST den aktiven Graphen
markieren und bei jedem anderen „Aktivieren“ anbieten. Löschen MUST bestätigt
werden und gehaltene Ausgänge des Graphen freigeben; für den aktiven Graphen und
für `standard` ist es nicht möglich. Fehler eines Graphen MUST in der Liste
sichtbar sein.

#### Scenario: Graph aktivieren

- **WHEN** der Benutzer bei einem anderen Graphen „Aktivieren“ wählt
- **THEN** wirkt dieser Graph ohne Neustart, der bisherige zeigt „inaktiv“ und die Liste kennt genau einen aktiven Graphen

#### Scenario: Graph ausschalten

- **WHEN** der Benutzer einen anderen Graphen aktiviert
- **THEN** endet die Wirkung des bisherigen ohne Neustart, seine Konfiguration bleibt erhalten und die Liste zeigt ihn als inaktiv

#### Scenario: Aktiven Graphen löschen

- **WHEN** der Benutzer den aktiven Graphen löschen will
- **THEN** ist die Aktion nicht möglich und ein Hinweis nennt, dass zuerst ein anderer Graph aktiv sein muss

#### Scenario: Gestörter Graph

- **WHEN** der Daemon einen Graphen als gestört meldet
- **THEN** zeigt die Liste den Fehler mit Knoten und Ursache

### Requirement: Standard-Szenarien ansehen und übernehmen

Die Oberfläche SHALL den Standard-Graphen in der Liste als ersten Eintrag
zeigen und wie jeden Graphen bearbeiten lassen. Das erste Speichern einer
Strukturänderung MUST vorher erklären, dass der Graph danach als gespeicherter
Graph `standard` die Standard-Logik ersetzt und die einfachen Felder der
Geräteseite dafür nicht mehr wirken. Parameteränderungen am unveränderten
Standard-Graphen laufen weiter über den Inspektor in die Konfigurationsfelder.

#### Scenario: Impliziten Graphen ansehen

- **WHEN** der Benutzer die Verdrahtung ohne eigene Graphen öffnet
- **THEN** zeigt die Liste den Eintrag „Standard“ als aktiv, mit Knoten für Screen-Modus, Auflösung, die drei LEDs und die Bank-Umschaltung

#### Scenario: Parameter eines Knotens bearbeiten

- **WHEN** der Benutzer am unveränderten Standard-Graphen den Knoten der Fine-LED wählt, ihre Note ändert und speichert
- **THEN** speichert die Oberfläche das zugehörige Konfigurationsfeld, lädt den Graphen neu und der Knoten zeigt die neue Note

#### Scenario: Übernehmen

- **WHEN** der Benutzer im Standard-Graphen eine Leitung ändert und speichert
- **THEN** erklärt die Oberfläche die Folge und nach der Bestätigung gilt der gespeicherte Graph `standard`, und das Gerät verhält sich wie gezeichnet

#### Scenario: Einfache Felder nach Übernahme

- **WHEN** ein gespeicherter Graph `standard` die Vorgabe ersetzt hat
- **THEN** führt der Hinweis „durch Graph ersetzt“ in den einfachen Abschnitten der Geräteeinstellungen per Verweis direkt zu diesem Graphen

#### Scenario: Nach Übernahme

- **WHEN** ein gespeicherter Graph `standard` die Vorgabe ersetzt hat und der Benutzer den Eintrag „Standard“ öffnet
- **THEN** zeigt er den gespeicherten Graphen bearbeitbar und bietet „Auf Standard zurücksetzen“ an

### Requirement: Standard zurücksetzen

Der Eintrag „Standard“ SHALL die Aktion „Auf Standard zurücksetzen“ anbieten,
sobald ein gespeicherter Graph `standard` besteht. Sie MUST vor dem Ausführen
bestätigt werden und erklären, dass die eigenen Änderungen am Standard-Graphen
verloren gehen und andere Graphen unberührt bleiben.

#### Scenario: Zurücksetzen

- **WHEN** der Benutzer „Auf Standard zurücksetzen“ bestätigt
- **THEN** zeigt der Eintrag wieder die Vorgabe, ein Backup liegt vor und andere Graphen sind unverändert

#### Scenario: Abbrechen

- **WHEN** der Benutzer die Rückfrage abbricht
- **THEN** bleibt alles unverändert

#### Scenario: Schon die Vorgabe

- **WHEN** kein gespeicherter Graph `standard` besteht
- **THEN** ist die Aktion nicht angeboten und der Eintrag sagt, dass die Vorgabe gilt

### Requirement: Aktivieren mit offenem Entwurf

Wechselt der Benutzer den aktiven Graphen, während ein ungespeicherter Entwurf
besteht, SHALL die Oberfläche vorher fragen, ob der Entwurf verworfen oder der
Wechsel abgebrochen wird. Wechselt ein anderer Client den aktiven Graphen,
MUST die Liste neu geladen und der Entwurf mit Hinweis als veraltet erkannt werden.

#### Scenario: Entwurf offen

- **WHEN** ein Entwurf besteht und der Benutzer einen anderen Graphen aktivieren will
- **THEN** fragt die Oberfläche; bei Abbruch bleiben Entwurf und aktiver Graph unverändert

#### Scenario: Wechsel durch anderen Client

- **WHEN** ein anderer Client einen Graphen aktiviert
- **THEN** zeigt die Liste ihn als aktiv, ohne dass die Seite neu geladen werden muss

### Requirement: Bausteine und Vorlagen

Die Oberfläche SHALL Vorlagen als Einfügehilfe anbieten (etwa
„Zweitbelegung per Ebenen-Taste“, „Modus mit LED“, „Halten für Modus“,
„Bank per Modifier + Taste“). Eine
Vorlage MUST sich in gewöhnliche Knoten und Leitungen auflösen, ohne Verweis
auf die Vorlage und ohne versteckte Logik, und MUST danach vollständig bearbeitbar
sein.

#### Scenario: Vorlage einfügen

- **WHEN** der Benutzer „Zweitbelegung per Ebenen-Taste“ einfügt
- **THEN** entstehen gewöhnliche Knoten und Leitungen, die einzeln änderbar und löschbar sind

#### Scenario: Bank per Modifier + Taste

- **WHEN** der Benutzer „Bank per Modifier + Taste“ einfügt und Modifier, Taste, Gerät und Bank wählt
- **THEN** entstehen Control-Eingänge, Weiche, Standard-Belegung, Flanke und „Bank wählen“ wie im Standard-Szenario `mapping.bank_select`, einzeln änderbar

### Requirement: Offline und Lesbarkeit

Die Zeichenfläche MUST ohne externe Ressourcen funktionieren. Signaltypen
MUST nicht allein durch Farbe unterscheidbar sein (zusätzlich Form oder
Beschriftung), und Knoten, Ports und Leitungen MUST mit Texten für
Hilfstechnik beschriftet sein. Die Oberfläche MUST sich bei zu kleinem Fenster
auf eine lesbare Liste der Knoten und Leitungen zurückziehen.

#### Scenario: Offline

- **WHEN** der Pi ohne Internetzugang betrieben wird
- **THEN** lädt und bedient sich der Editor vollständig und der Offline-Check des Builds bleibt grün

#### Scenario: Schmales Fenster

- **WHEN** das Fenster zu klein für die Fläche ist
- **THEN** zeigt der Tab die Knoten und Leitungen als Liste mit denselben Bearbeitungsmöglichkeiten im Inspektor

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

### Requirement: Fläche neu laden

Die Fläche SHALL einen Reload anbieten, der nur den offenen Graphen vom Daemon neu liest. Er MUST die Seite, die Einstellungen und die Entwürfe anderer Graphen unverändert lassen.

#### Scenario: Saubere Fläche

- **WHEN** der Nutzer den Reload der Fläche wählt und der Entwurf dieses Graphen sauber ist
- **THEN** zeigt die Fläche den gespeicherten Graphen, rückt die Ansicht darauf und lädt die Seite nicht neu

#### Scenario: Unsaubere Fläche

- **WHEN** der Nutzer den Reload der Fläche wählt und der Entwurf dieses Graphen unsauber ist
- **THEN** fragt die Fläche, ob der Entwurf bleibt oder die Fläche den gespeicherten Stand übernimmt, und ändert bis zur Antwort nichts

#### Scenario: Anderer Graph bleibt

- **WHEN** ein zweiter Graph einen eigenen Entwurf hat und der Reload den offenen Graphen neu liest
- **THEN** bleibt der Entwurf des zweiten Graphen erhalten

#### Scenario: Lesen schlägt fehl

- **WHEN** der Reload den Graphen nicht lesen kann
- **THEN** bleibt die Fläche unverändert, und „Laden fehlgeschlagen“ erscheint erst nach den vorhandenen Wiederholungen

### Requirement: Frage je Graph

Die Frage MUST genau einen Graphen betreffen. Sie MUST eine fremde Sitzung nur nennen, wenn diese das betroffene Stück angefasst oder in ihrem letzten Schreibvorgang geändert hat, und sie MUST jede solche Sitzung nennen. Die Antwort MUST den Entwurf eines anderen Graphen unverändert lassen. Verwerfen des Entwurfs MUST die Frage dieses Graphen schließen.

#### Scenario: Zuschauer wird nicht genannt

- **WHEN** die Frage ein Stück betrifft und eine fremde Sitzung den Graphen offen hat, ohne dieses Stück angefasst oder geschrieben zu haben
- **THEN** nennt die Frage den Namen dieser Sitzung nicht

#### Scenario: Zwei Graphen

- **WHEN** zwei Graphen jeweils einen überlappenden Entwurf haben
- **THEN** stellt die Fläche je Graph eine eigene Frage, und die Antwort auf eine lässt den anderen Entwurf unverändert

#### Scenario: Verwerfen schließt die Frage

- **WHEN** eine Frage für einen Graphen offen ist und der Nutzer den Entwurf dieses Graphen verwirft
- **THEN** schließt die Frage und die Fläche zeigt den gespeicherten Stand

### Requirement: Abgerissene Speicherantwort

Ein Speichern, dessen Antwort ausbleibt, MUST den Entwurf nur dann als gespeichert führen, wenn der danach gelesene Stand den gesendeten Patch enthält. Eine gestiegene Generation allein MUST dafür nicht reichen. Schlägt das Nachlesen fehl, MUST „Speichern fehlgeschlagen“ bleiben.

#### Scenario: Stand enthält den Patch nicht

- **WHEN** die Antwort auf das Speichern ausbleibt und der danach gelesene Stand den gesendeten Patch nicht enthält
- **THEN** bleibt der Entwurf ungespeichert und die Fläche meldet „Speichern fehlgeschlagen“

#### Scenario: Stand enthält den Patch

- **WHEN** die Antwort auf das Speichern ausbleibt und der danach gelesene Stand den gesendeten Patch enthält
- **THEN** gilt das Speichern als gelungen

#### Scenario: Nachlesen schlägt fehl

- **WHEN** die Antwort auf das Speichern ausbleibt und das Nachlesen ebenfalls fehlschlägt
- **THEN** bleibt die Meldung „Speichern fehlgeschlagen“

#### Scenario: Filter bleibt

- **WHEN** ein Filter aktiv ist und der Reload einen sauberen Entwurf übernimmt
- **THEN** bleibt der Filter und die Ansicht rückt auf die sichtbaren Blöcke

### Requirement: Standard-Reset hält fremde Entwürfe

„Auf Standard zurücksetzen" MUST überlappende Entwürfe anderer Graphen genauso
halten wie der Save-Pfad: Sie werden nicht still rebased, und die Konfliktfrage
je Graph bleibt bestehen, bis der Nutzer antwortet.

#### Scenario: Anderer Graph mit Überlappung

- **WHEN** der Standard zurückgesetzt wird und ein anderer Graph einen
  überlappenden Entwurf mit offener Frage hat
- **THEN** bleibt dieser Entwurf gehalten und die Frage bestehen; der Reset
  rebased ihn nicht still

#### Scenario: Sauberer anderer Graph

- **WHEN** ein anderer Graph einen sauberen Entwurf hat
- **THEN** übernimmt er den neuen Stand ohne Frage wie bisher
