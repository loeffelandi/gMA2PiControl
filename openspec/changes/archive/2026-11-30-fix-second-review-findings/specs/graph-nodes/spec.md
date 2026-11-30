# Spec Delta

## ADDED Requirements

### Requirement: Begrenzte Port-Expansion

Die Port-Expansion MUST die Anzahl auf das Maximum des jeweiligen Parameters
begrenzen. Ein Entwurf mit einer Portzahl über dem Maximum MUST von der
Validierung mit Feldbezug abgelehnt werden, bevor der Anordnen-Pfad Ports
expandiert; er MUST NOT den Daemon blockieren oder den Speicher erschöpfen.

#### Scenario: Übergroße Portzahl wird abgelehnt

- **WHEN** ein Graph-Entwurf z. B. `outputs = 1000000000` setzt und geprüft oder
  gespeichert wird
- **THEN** lehnt die Validierung das Feld mit Bezug ab, es werden keine
  übergroßen Port-Mengen gebaut, und der Daemon bleibt bedienbar

#### Scenario: Anordnen expandiert nicht ungeklemmt

- **WHEN** der Anordnen-Pfad die Höhe eines Knotens mit unvalidiertem
  Riesen-`count` berechnet
- **THEN** bleibt die Portzahl auf das Feld-Maximum begrenzt (kein `range` über
  das Maximum)

#### Scenario: Gültige Portzahl bleibt unverändert

- **WHEN** ein Knoten eine Portzahl innerhalb des Maximums nutzt (z. B. „Und"
  mit 8 Eingängen)
- **THEN** expandiert er genau diese Ports wie bisher