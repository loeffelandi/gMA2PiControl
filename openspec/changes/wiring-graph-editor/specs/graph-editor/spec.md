# Spec Delta

## Purpose

Beschreibt die Oberfläche, in der Verdrahtungsgraphen gebaut, geprüft und im
Betrieb beobachtet werden: Zeichenfläche mit Palette, Leitungen und Inspektor,
Live-Werte, Entwurf und Speichern sowie der Umgang mit den Standard-Szenarien.

## ADDED Requirements

### Requirement: Tab Verdrahtung

Die Oberfläche SHALL einen Tab „Verdrahtung“ anbieten, der die Graphen der
aktiven Konfiguration mit einer Zeichenfläche zeigt. Der Tab MUST ohne
Neuladen den aktuellen Stand und die Generation der Konfiguration verwenden
und über den gemeinsamen Konfigurationszustand speichern.

#### Scenario: Tab öffnen

- **WHEN** der Benutzer den Tab „Verdrahtung“ öffnet
- **THEN** sieht er die Graphen der aktiven Konfiguration und den zuletzt gewählten Graphen mit seinen Knoten und Leitungen an den gespeicherten Positionen

#### Scenario: Konfiguration ändert sich anderswo

- **WHEN** die Konfiguration über einen anderen Tab oder Client geändert wird
- **THEN** aktualisiert der Tab den Stand oder meldet bei offenem Entwurf einen Konflikt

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

Der Benutzer SHALL Graphen anlegen, benennen, duplizieren, löschen sowie
ein- und ausschalten können. Löschen MUST bestätigt werden und gehaltene
Ausgänge des Graphen freigeben. Der Zustand „aktiv“ und etwaige Fehler eines Graphen MUST
in der Liste sichtbar sein.

#### Scenario: Graph ausschalten

- **WHEN** der Benutzer einen Graphen ausschaltet und speichert
- **THEN** endet seine Wirkung ohne Neustart, die Konfiguration bleibt erhalten und die Liste zeigt „aus“

#### Scenario: Gestörter Graph

- **WHEN** der Daemon einen Graphen als gestört meldet
- **THEN** zeigt die Liste den Fehler mit Knoten und Ursache

### Requirement: Standard-Szenarien ansehen und übernehmen

Die Oberfläche SHALL den impliziten Graphen der Standard-Szenarien
schreibgeschützt anzeigen und eine Aktion „Zum Bearbeiten übernehmen“
anbieten, die ihn in einen normalen Graphen überführt. Die Aktion MUST vor
dem Speichern erklären, dass die bisherigen Felder dadurch nicht mehr wirken.

#### Scenario: Impliziten Graphen ansehen

- **WHEN** der Benutzer eine Konfiguration ohne eigene Graphen öffnet
- **THEN** zeigt die Liste den Eintrag „Standard-Szenarien“ mit Knoten für Screen-Modus, Auflösung und die drei LEDs, nicht bearbeitbar

#### Scenario: Übernehmen

- **WHEN** der Benutzer „Zum Bearbeiten übernehmen“ bestätigt und speichert
- **THEN** ist der Graph bearbeitbar, die Standard-Szenarien sind abgeschaltet und das Gerät verhält sich unverändert

#### Scenario: Einfache Felder nach Übernahme

- **WHEN** ein Graph die Standard-Szenarien ersetzt hat
- **THEN** führt der Hinweis „durch Graph ersetzt“ in den einfachen Abschnitten von Mapping- und Geräte-Tab per Verweis direkt zu diesem Graphen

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
