# Spec Delta

## MODIFIED Requirements

### Requirement: Standard-Szenarien ansehen und übernehmen

Die Oberfläche SHALL den impliziten Graphen der Standard-Szenarien mit
schreibgeschützter Struktur anzeigen, die Parameter seiner Knoten über den
Inspektor bearbeiten lassen und eine Aktion „Zum Bearbeiten übernehmen“
anbieten, die ihn in einen normalen Graphen überführt. Die Aktion MUST vor
dem Speichern erklären, dass die Parameter danach im übernommenen Graphen
statt in den Standard-Szenarien gepflegt werden.

#### Scenario: Impliziten Graphen ansehen

- **WHEN** der Benutzer eine Konfiguration ohne eigene Graphen öffnet
- **THEN** zeigt die Liste den Eintrag „Standard-Szenarien“ mit Knoten für Screen-Modus, Auflösung und die drei LEDs; Knoten und Leitungen lassen sich weder hinzufügen, löschen noch umverdrahten

#### Scenario: Parameter eines Knotens bearbeiten

- **WHEN** der Benutzer in den Standard-Szenarien den Knoten der Fine-LED wählt, ihre Note ändert und speichert
- **THEN** speichert die Oberfläche das zugehörige Konfigurationsfeld, lädt den Graphen neu und der Knoten zeigt die neue Note

#### Scenario: Übernehmen

- **WHEN** der Benutzer „Zum Bearbeiten übernehmen“ bestätigt und speichert
- **THEN** ist der Graph bearbeitbar, die Standard-Szenarien sind abgeschaltet und das Gerät verhält sich unverändert

#### Scenario: Einfache Felder nach Übernahme

- **WHEN** ein Graph die Standard-Szenarien ersetzt hat
- **THEN** führt der Hinweis „durch Graph ersetzt“ in den einfachen Abschnitten der Geräteeinstellungen per Verweis direkt zu diesem Graphen

#### Scenario: Nach Übernahme

- **WHEN** ein Graph die Standard-Szenarien ersetzt hat und der Benutzer die Standard-Szenarien öffnet
- **THEN** sind deren Parameter nicht bearbeitbar und ein Verweis führt direkt zum ersetzenden Graphen
