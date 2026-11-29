# Spec Delta

## MODIFIED Requirements

### Requirement: Geführter Ablauf

Die Oberfläche MUST das aktuelle Control hervorheben, den Fortschritt anzeigen
und Überspringen, Abbrechen und Fertig anbieten. Nach dem letzten Control MUST
die Sitzung ohne weiteren Klick abschließen. Es MUST höchstens eine
Learn-Sitzung gleichzeitig aktiv sein. Eine zweite Sitzung MUST abgelehnt
werden, ohne die laufende zu verändern.

#### Scenario: Erstes Control aktiv

- **WHEN** eine Sitzung mit drei ungebundenen Controls gestartet wird
- **THEN** ist das erste Control in Layout-Reihenfolge aktiv und der Fortschritt zeigt 0 von 3

#### Scenario: Zweite Sitzung

- **WHEN** bereits eine Learn-Sitzung läuft und eine weitere gestartet wird
- **THEN** wird die zweite abgelehnt und die laufende Sitzung bleibt unverändert

#### Scenario: Letztes Control erfasst

- **WHEN** das letzte ungebundene Control der Sitzung erfasst wird
- **THEN** schließt die Sitzung ab und speichert, ohne dass der Benutzer „Fertig“ wählen muss

### Requirement: Atomares Speichern der gelernten Belegung

Die Sitzung SHALL die gelernten Noten erst beim Abschluss in das Profil
schreiben: nach dem letzten Control oder wenn der Benutzer „Fertig“ wählt. Das
Speichern MUST über den bestehenden Konfigurationspfad erfolgen, die gesamte
Konfiguration validieren und bei einem Fehler keine Teiländerung hinterlassen.

#### Scenario: Sitzung abschließen

- **WHEN** die Sitzung mit gelernten Belegungen abgeschlossen wird
- **THEN** enthält das Profil der gewählten Bank genau diese Noten und die Gerätefläche zeigt die Belegung

#### Scenario: Speichern schlägt fehl

- **WHEN** die Konfiguration beim Abschluss ungültig ist
- **THEN** bleibt die gespeicherte Konfiguration unverändert und die Meldung nennt Profil, Bank, Kanal und Note

## ADDED Requirements

### Requirement: Einzelne Note binden

Die Oberfläche SHALL eine im Lernmodus erfasste, noch ungebundene Note ohne
geführte Sitzung einem gewählten Control der gewählten Bank zuordnen und sofort
speichern können. Dabei MUST dieselbe Kanal- und Eindeutigkeitsprüfung gelten
wie in der Sitzung.

#### Scenario: Note an Feld binden

- **WHEN** eine ungebundene Note auf dem Kanal von Bank 1 erfasst und das Feld `u3` angeklickt wird
- **THEN** enthält das Profil für Bank 1 die Note bei `u3` und die Fläche zeigt das Feld als gebunden

#### Scenario: Note schon vergeben

- **WHEN** die erfasste Note in Bank 1 bereits einem anderen Control gehört
- **THEN** wird nichts gespeichert und der Hinweis nennt das belegte Control
