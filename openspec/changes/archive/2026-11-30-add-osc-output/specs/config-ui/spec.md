# Spec Delta

## ADDED Requirements

### Requirement: OSC-Ausgang im Tab

Die OSC-Seite SHALL Eingang und Ausgang getrennt zeigen, jeden mit eigenem
An-Schalter und einem Untertitel zur Richtung. Der Ausgang zeigt Lauschport,
Dialekt, Art, Ziele aus Host und Port und Sonderzeilen aus Executor und
OSC-Adresse. Speichern MUST über die Konfigurations-API laufen. Der Eingang
behält Schalter, MSC-Ziel und Befehlszeilen. Der Status einer Faltung ist
ein Ein/Aus-Icon ohne Text, direkt am Titel.

#### Scenario: Getrennte Schalter

- **WHEN** der Tab OSC geöffnet wird
- **THEN** gibt es einen An-Schalter für den Eingang und einen für den Ausgang

#### Scenario: Ziel eintragen

- **WHEN** ein Host und ein Port als Ziel gespeichert werden
- **THEN** enthält `osc.out.targets` diesen Host und diesen Port

#### Scenario: Sonderzeile

- **WHEN** Executor `11.2` mit Adresse `/panic` gespeichert wird
- **THEN** enthält `osc.out.messages` diese Zuordnung

### Requirement: Hinweis zur Konsole

Der Ausgang SHALL erklären, dass jedes Go in den Dialekt übersetzt wird und
eine Zeile Go auf diesem Executor durch die gespeicherte Adresse ersetzt.
MSC Out MUST als Exec.Page genannt werden, und der Port MUST zum Lauschport
passen. Stimmen Lauschport und MSC-Zielport überein, MUST die Oberfläche
warnen. Die Konfiguration MUST gültig bleiben.

#### Scenario: Gleiche Ports

- **WHEN** der Lauschport und der MSC-Port zur Konsole denselben Wert haben
- **THEN** erscheint ein Hinweis und Speichern bleibt möglich

#### Scenario: Executor-Hinweis

- **WHEN** der Ausgang geöffnet wird
- **THEN** nennt der Hinweis `Executor 11.2` und `Exec.Page`
