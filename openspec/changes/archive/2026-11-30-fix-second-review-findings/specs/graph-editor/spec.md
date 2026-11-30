# Spec Delta

## ADDED Requirements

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