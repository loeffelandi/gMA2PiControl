# Spec Delta

## ADDED Requirements

### Requirement: Konsistentes Web-Bundle

Das committed `web/dist` MUST dem frischen Build aus den committed
`web/src`-Quellen entsprechen. Die CI MUST das nach dem Build prüfen und bei
Abweichung fehlschlagen. Das Installationsskript MUST das committed Bundle
ausliefern.

#### Scenario: CI erkennt Dist-Drift

- **WHEN** `web/src` geändert wurde, ohne `web/dist` neu zu bauen, und die CI
  baut frisch
- **THEN** schlägt der Dist-Vergleich fehl und die CI meldet Drift

#### Scenario: Frische Installation zeigt aktuelle UI

- **WHEN** der Installer das committed `web/dist` auf den Pi kopiert
- **THEN** entspricht die Oberfläche den committed Sources inklusive der
  neuesten Einstellungen

#### Scenario: Src-Änderung erfordert Rebuild

- **WHEN** eine `web/src`-Datei geändert wird (auch verhaltensgleich)
- **THEN** wird `web/dist` im selben Commit neu gebaut und mit-committed