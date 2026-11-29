## ADDED Requirements

### Requirement: Anschlüsse mit Klartext

Der Knotenkatalog MUST jeden Anschluss mit einer deutschen Bezeichnung (`label`) und optional einem Hilfesatz (`help`) veröffentlichen, in den Anschlussregeln wie in den aufgelösten Anschlüssen (`{n}` wird durch die Nummer ersetzt). Die Kennung (`name`) bleibt unverändert und ist weiterhin die Grundlage von Leitungen und TOML. Die Oberfläche MUST Anschlüsse und Signalarten (Ein/Aus, Impuls, Drehschritte, Zahl) in Klartext nennen und die Kennung nur dort zeigen, wo eine Leitung benannt wird.

#### Scenario: Jeder Anschluss hat eine Bezeichnung

- **WHEN** der Knotenkatalog abgefragt wird
- **THEN** hat jeder Anschluss jedes Knotentyps eine Bezeichnung, die nicht seine Kennung ist, und keine enthält einen offenen Platzhalter

#### Scenario: Optionale Anschlüsse werden erklärt

- **WHEN** ein Anschluss optional ist und einen festen Parameter ersetzt, etwa Farbe oder Helligkeit am LED-Knoten
- **THEN** nennt der Katalog dazu einen Hilfesatz, und der Inspektor zeigt ihn mit dem Zusatz „optional“ an

#### Scenario: Leitungen bleiben unverändert

- **WHEN** ein Graph gespeichert wird, dessen Anschlüsse mit Klartext angezeigt wurden
- **THEN** enthält die Konfiguration weiter nur die Kennungen (`key.pressed`)
