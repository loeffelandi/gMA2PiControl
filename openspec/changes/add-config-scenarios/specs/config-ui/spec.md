# Spec Delta

## ADDED Requirements

### Requirement: Szenario-Auswahl in der Kopfzeile

Die Kopfzeile SHALL das aktive Szenario mit seinem Titel anzeigen und eine
Auswahl zum Wechseln bieten, solange mehr als ein Szenario besteht. Ein Wechsel
MUST bei ungespeicherten Änderungen nachfragen und nach der Antwort entweder
abbrechen oder wechseln und die Entwürfe verwerfen. Während des Wechsels MUST die
Auswahl gesperrt sein, ein Fehler MUST als bleibende Meldung erscheinen.

#### Scenario: Wechsel ohne Entwürfe

- **WHEN** der Nutzer ein anderes Szenario wählt und nichts ungespeichert ist
- **THEN** wechselt der Daemon, die Kopfzeile zeigt das neue Szenario und die Editoren laden dessen Inhalt

#### Scenario: Wechsel mit Entwürfen

- **WHEN** der Geräte-Tab ungespeicherte Änderungen hat und ein anderes Szenario gewählt wird
- **THEN** wird nachgefragt, und „Abbrechen“ lässt Szenario und Entwurf unverändert

### Requirement: Szenarien in den Einstellungen verwalten

Die Einstellungen SHALL einen Abschnitt „Szenarien“ mit der Liste (Titel,
Kennung, aktiv), Anlegen als Kopie, Titel ändern, Löschen und „Standard
wiederherstellen“ bieten. Löschen und Wiederherstellen MUST bestätigt werden;
das aktive Szenario ist nicht löschbar und die Oberfläche MUST das mit einem
Hinweis zeigen. Bei einer Konfiguration ohne Szenarienverzeichnis MUST der
Abschnitt die Umwandlung anbieten und erklären, dass sich das Verhalten nicht
ändert.

#### Scenario: Szenario kopieren

- **WHEN** der Nutzer „Kopieren“ wählt und einen Titel eingibt
- **THEN** erscheint das neue Szenario in der Liste, das aktive bleibt unverändert

#### Scenario: Konfiguration ohne Szenarien

- **WHEN** die Konfiguration kein Szenarienverzeichnis hat
- **THEN** zeigt der Abschnitt das implizite Szenario `standard` und die Schaltfläche zur Umwandlung
