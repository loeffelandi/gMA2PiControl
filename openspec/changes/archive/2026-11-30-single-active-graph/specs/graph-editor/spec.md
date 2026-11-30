## MODIFIED Requirements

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

## ADDED Requirements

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
