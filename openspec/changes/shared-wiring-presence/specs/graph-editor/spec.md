# Spec Delta

## ADDED Requirements

### Requirement: Fläche neu laden

Die Fläche SHALL einen Reload anbieten, der nur den offenen Graphen vom Daemon neu liest. Er MUST die Seite, die Einstellungen und die Entwürfe anderer Graphen unverändert lassen.

#### Scenario: Saubere Fläche

- **WHEN** der Nutzer den Reload der Fläche wählt und der Entwurf dieses Graphen sauber ist
- **THEN** zeigt die Fläche den gespeicherten Graphen, rückt die Ansicht darauf und lädt die Seite nicht neu

#### Scenario: Unsaubere Fläche

- **WHEN** der Nutzer den Reload der Fläche wählt und der Entwurf dieses Graphen unsauber ist
- **THEN** fragt die Fläche, ob der Entwurf bleibt oder die Fläche den gespeicherten Stand übernimmt, und ändert bis zur Antwort nichts

#### Scenario: Anderer Graph bleibt

- **WHEN** ein zweiter Graph einen eigenen Entwurf hat und der Reload den offenen Graphen neu liest
- **THEN** bleibt der Entwurf des zweiten Graphen erhalten

#### Scenario: Lesen schlägt fehl

- **WHEN** der Reload den Graphen nicht lesen kann
- **THEN** bleibt die Fläche unverändert, und „Laden fehlgeschlagen“ erscheint erst nach den vorhandenen Wiederholungen

### Requirement: Frage je Graph

Die Frage MUST genau einen Graphen betreffen. Sie MUST eine fremde Sitzung nur nennen, wenn diese das betroffene Stück angefasst oder in ihrem letzten Schreibvorgang geändert hat, und sie MUST jede solche Sitzung nennen. Die Antwort MUST den Entwurf eines anderen Graphen unverändert lassen. Verwerfen des Entwurfs MUST die Frage dieses Graphen schließen.

#### Scenario: Zuschauer wird nicht genannt

- **WHEN** die Frage ein Stück betrifft und eine fremde Sitzung den Graphen offen hat, ohne dieses Stück angefasst oder geschrieben zu haben
- **THEN** nennt die Frage den Namen dieser Sitzung nicht

#### Scenario: Zwei Graphen

- **WHEN** zwei Graphen jeweils einen überlappenden Entwurf haben
- **THEN** stellt die Fläche je Graph eine eigene Frage, und die Antwort auf eine lässt den anderen Entwurf unverändert

#### Scenario: Verwerfen schließt die Frage

- **WHEN** eine Frage für einen Graphen offen ist und der Nutzer den Entwurf dieses Graphen verwirft
- **THEN** schließt die Frage und die Fläche zeigt den gespeicherten Stand

### Requirement: Abgerissene Speicherantwort

Ein Speichern, dessen Antwort ausbleibt, MUST den Entwurf nur dann als gespeichert führen, wenn der danach gelesene Stand den gesendeten Patch enthält. Eine gestiegene Generation allein MUST dafür nicht reichen. Schlägt das Nachlesen fehl, MUST „Speichern fehlgeschlagen“ bleiben.

#### Scenario: Stand enthält den Patch nicht

- **WHEN** die Antwort auf das Speichern ausbleibt und der danach gelesene Stand den gesendeten Patch nicht enthält
- **THEN** bleibt der Entwurf ungespeichert und die Fläche meldet „Speichern fehlgeschlagen“

#### Scenario: Stand enthält den Patch

- **WHEN** die Antwort auf das Speichern ausbleibt und der danach gelesene Stand den gesendeten Patch enthält
- **THEN** gilt das Speichern als gelungen

#### Scenario: Nachlesen schlägt fehl

- **WHEN** die Antwort auf das Speichern ausbleibt und das Nachlesen ebenfalls fehlschlägt
- **THEN** bleibt die Meldung „Speichern fehlgeschlagen“

#### Scenario: Filter bleibt

- **WHEN** ein Filter aktiv ist und der Reload einen sauberen Entwurf übernimmt
- **THEN** bleibt der Filter und die Ansicht rückt auf die sichtbaren Blöcke

## MODIFIED Requirements

### Requirement: Tab Verdrahtung

Die Oberfläche SHALL einen Tab „Verdrahtung“ anbieten. Der Tab MUST den gespeicherten Graphen ohne Neuladen der Seite zeigen und fremde Generationen gebündelt nachladen. Ein sauberer Entwurf MUST den neuen Stand übernehmen und die Ansicht darauf rücken. Ein unsauberer Entwurf MUST nur gefragt werden, wenn die fremde Änderung einen Knoten oder eine Leitung trifft, die der Entwurf selbst geändert hat.

#### Scenario: Tab öffnen

- **WHEN** der Benutzer den Tab „Verdrahtung“ öffnet
- **THEN** sieht er die Graphen der aktiven Konfiguration und den zuletzt gewählten Graphen mit seinen Knoten und Leitungen an den gespeicherten Positionen

#### Scenario: Konfiguration ändert sich anderswo

- **WHEN** ein anderer Client die Konfigurationsgeneration ändert und der Entwurf des offenen Graphen sauber ist
- **THEN** zeigt die Fläche den neu gespeicherten Graphen, rückt die Ansicht darauf und meldet nicht „Entwurf veraltet“

#### Scenario: Generationen in kurzer Folge

- **WHEN** die Generation kurz hintereinander mehrfach steigt
- **THEN** läuft höchstens ein Neuladen; ein weiteres folgt erst, wenn das laufende geendet hat und die Generation inzwischen weiter ist

#### Scenario: Neuladen schlägt fehl

- **WHEN** das Neuladen mit einem Netzwerkfehler fehlschlägt
- **THEN** wird es erneut versucht, und „Laden fehlgeschlagen“ erscheint erst, wenn die Versuche fehlschlagen

#### Scenario: Offener Entwurf bei fremder Änderung

- **WHEN** ein Entwurf offen ist und die Generation sich extern ändert
- **THEN** wird der gespeicherte Stand neu geladen. Ohne Überlappung bleibt der Entwurf ohne Warnung. Mit Überlappung fragt die Fläche, bevor der Entwurf wechselt

#### Scenario: Entwurf ohne Überlappung

- **WHEN** ein unsauberer Entwurf offen ist und die fremde Änderung andere Knoten und Leitungen trifft als der Entwurf
- **THEN** bleibt der Entwurf erhalten, übernimmt den neuen gespeicherten Stand daneben und fragt nicht

#### Scenario: Entwurf mit Überlappung

- **WHEN** ein unsauberer Entwurf offen ist und die fremde Änderung einen Knoten oder eine Leitung trifft, die der Entwurf selbst geändert hat
- **THEN** fragt die Fläche, ob der Entwurf bleibt oder die Fläche den gespeicherten Stand übernimmt, und ändert den Entwurf bis zur Antwort nicht

#### Scenario: Frage nennt die Sitzung

- **WHEN** die Frage ein Stück betrifft und eine fremde Sitzung dieses Stück angefasst oder in ihrem letzten Schreibvorgang geändert hat
- **THEN** nennt die Frage den Namen dieser Sitzung

#### Scenario: Frage nennt das Stück

- **WHEN** die Frage einen Knoten oder eine Leitung betrifft, den der Filter ausblendet
- **THEN** nennt sie dieses Stück und öffnet den Filter nicht

#### Scenario: Einstellungsentwurf blockiert die Fläche nicht

- **WHEN** nur ein Einstellungsentwurf offen ist und die Generation sich extern ändert
- **THEN** übernimmt die Fläche den neuen Graphen und meldet nicht, dass ein Verdrahtungsentwurf behalten wurde

#### Scenario: Filter bleibt beim Nachladen

- **WHEN** ein Funktions- oder Gerätefilter aktiv ist und ein sauberer Entwurf den neuen Stand übernimmt
- **THEN** bleiben Filter, Blockanordnung und Ausschnitt, und ein Knoten außerhalb des Filters verschiebt den Ausschnitt nicht
