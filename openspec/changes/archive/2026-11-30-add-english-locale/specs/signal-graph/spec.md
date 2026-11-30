# Spec Delta

## MODIFIED Requirements

### Requirement: Anschlüsse mit Klartext

Der Knotenkatalog MUST jeden Anschluss mit Bezeichnung (`label`) und optionalem
Hilfesatz (`help`) in der per `Accept-Language` gewählten Sprache liefern, in
den Regeln wie in den aufgelösten Anschlüssen (`{n}` wird die Nummer). Ohne
unterstützte Sprache MUST der Text deutsch sein. Die Kennung (`name`) bleibt
die Grundlage von Leitungen und TOML. Die Oberfläche MUST Anschlüsse und
Signalarten in der aktiven Sprache in Klartext nennen und die Kennung nur dort
zeigen, wo eine Leitung benannt wird.

#### Scenario: Jeder Anschluss hat eine Bezeichnung

- **WHEN** der Knotenkatalog abgefragt wird
- **THEN** hat jeder Anschluss jedes Knotentyps eine Bezeichnung, die nicht seine Kennung ist, und keine enthält einen offenen Platzhalter

#### Scenario: Optionale Anschlüsse werden erklärt

- **WHEN** ein Anschluss optional ist und einen festen Parameter ersetzt, etwa Farbe oder Helligkeit am LED-Knoten
- **THEN** nennt der Katalog dazu einen Hilfesatz, und der Inspektor zeigt ihn mit dem Zusatz „optional“ an

#### Scenario: Leitungen bleiben unverändert

- **WHEN** ein Graph gespeichert wird, dessen Anschlüsse mit Klartext angezeigt wurden
- **THEN** enthält die Konfiguration weiter nur die Kennungen (`key.pressed`)

#### Scenario: Anschluss auf Deutsch

- **WHEN** `GET /api/graph/nodes` ohne `Accept-Language` abgerufen wird
- **THEN** heißt der Eingang `in` von `ma.command` „Bank wählen“, und die Signalarten heißen in der Oberfläche „Ein/Aus“, „Impuls“, „Drehschritte“ und „Zahl“

#### Scenario: Anschluss auf Englisch

- **WHEN** `GET /api/graph/nodes` mit `Accept-Language: en` abgerufen wird und die Oberfläche Englisch ist
- **THEN** heißt der Eingang `in` von `ma.command` „Select bank“, und die Signalarten heißen „On/Off“, „Pulse“, „Encoder steps“ und „Number“

#### Scenario: Pflichtmarkierung folgt der Sprache

- **WHEN** der Inspektor einen Pflicht-Anschluss vom Typ Ein/Aus zeigt
- **THEN** lautet die Beschriftung auf Deutsch „Ein/Aus · Pflicht“ und auf Englisch „On/Off · required“
