# Spec Delta

## MODIFIED Requirements

### Requirement: Abschnitt OSC

Die Konfiguration SHALL `[osc]` akzeptieren: `enabled` (Bool, Default
`false`), `bind` (Default `0.0.0.0`), `port` (Default `8000`),
`allow_commands` (Default `false`), optional `[osc.msc]` (`enabled` Default
`false`, `host` nullable, `port` 6000–6100, Default `6004`, `mode` `cue`
oder `exec_page`, `protocols` aus `qlab` und `cue`, `send` Default `all`,
`device` 0–111, `group` 1–15) und `[[osc.routes]]`. Unbekannte Schlüssel
MUST abgelehnt werden. Fehlt `[osc]`, bleibt der Empfänger aus.

#### Scenario: MSC aus

- **WHEN** `osc.msc.enabled = false` und eine MSC-Zeile konfiguriert ist
- **THEN** ist die Konfiguration gültig und es wird kein MSC-Paket gesendet

#### Scenario: Defaults

- **WHEN** `[osc]` fehlt
- **THEN** gilt `enabled = false`, Port `8000`, Bind `0.0.0.0`, `allow_commands = false` und kein Lauschen

#### Scenario: MSC-Port ungültig

- **WHEN** `osc.msc.port = 5999` gesetzt wird
- **THEN** lehnt die Validierung mit Pfad `osc.msc.port` ab

#### Scenario: Unbekannter Schlüssel

- **WHEN** unter `[osc]` ein unbekannter Schlüssel steht
- **THEN** lehnt die Validierung ab

#### Scenario: Leere Zuordnungsliste

- **WHEN** `enabled = true` und `[[osc.routes]]` leer ist
- **THEN** ist die Konfiguration gültig und der Empfänger lauscht, sendet aber nichts

#### Scenario: MSC-Adresse fehlt

- **WHEN** `[osc.msc]` ohne `send`, `device` und `group` gelesen wird
- **THEN** gilt `send = all`, `device = 0` und `group = 1`

#### Scenario: MSC-Device ungültig

- **WHEN** `osc.msc.device = 112` gesetzt wird
- **THEN** lehnt die Validierung mit Pfad `osc.msc.device` ab

### Requirement: OSC folgt der aktiven Konfiguration

Nach einem erfolgreichen Apply SHALL der OSC-Empfänger ohne Neustart der neuen
Konfiguration folgen: `enabled`, Bind, Port, MSC-Ziel, MSC-Adresse und die
Zuordnungsliste. Ein Wechsel von Bind oder Port MUST den Socket schließen und
neu öffnen.

#### Scenario: OSC zur Laufzeit eingeschaltet

- **WHEN** der Daemon mit `osc.enabled = false` gestartet wurde und ein Apply
  `osc.enabled = true` setzt
- **THEN** lauscht der Empfänger auf dem konfigurierten Port ohne Neustart

#### Scenario: OSC-Zuordnungen nach Apply

- **WHEN** ein Apply die Liste `[[osc.routes]]` ändert, während der Empfänger an ist
- **THEN** verwenden nachfolgende OSC-Nachrichten die neue Liste ohne Neustart

#### Scenario: Portwechsel ohne Neustart

- **WHEN** ein Apply `osc.port` ändert, während der Empfänger an ist
- **THEN** lauscht er danach nur noch auf dem neuen Port

#### Scenario: MSC-Adresse nach Apply

- **WHEN** ein Apply `osc.msc.send` auf `device` und `osc.msc.device` auf `5` setzt
- **THEN** trägt das nächste MSC-Paket die Device-ID `05`, ohne Neustart

### Requirement: Abschnitt osc.out

Die Konfiguration SHALL `[osc.out]` akzeptieren: `enabled` (Default
`false`), `port` (Default `6005`, nur 6000–6100), `mode` (`cue` oder
`exec_page`), `protocols` aus `qlab` und `cue`, `[[osc.out.targets]]` mit
`host` und `port` (1–65535, Broadcast-Host erlaubt) und
`[[osc.out.messages]]` mit `executor` (`Seite.Executor`, etwa `11.2`) und
`address` (beginnt mit `/`). `device` 0–111 (Default 0) und `group` 1–15
(Default 1). Unbekannte Schlüssel und ein doppelter Executor MUST
abgelehnt werden.

#### Scenario: Defaults

- **WHEN** `[osc.out]` fehlt
- **THEN** gilt `enabled = false`, Port `6005`, `mode = cue` und keine Ziele

#### Scenario: Lauschport ungültig

- **WHEN** `osc.out.port = 53000` gesetzt wird
- **THEN** lehnt die Validierung mit Pfad `osc.out.port` ab

#### Scenario: Broadcast-Ziel gültig

- **WHEN** ein Ziel `host = 255.255.255.255` und `port = 53000` gesetzt wird
- **THEN** ist die Konfiguration gültig

#### Scenario: Adresse ohne Schrägstrich

- **WHEN** eine freie Adresse nicht mit `/` beginnt
- **THEN** lehnt die Validierung ab

#### Scenario: Unbekannter Schlüssel

- **WHEN** unter `[osc.out]` ein unbekannter Schlüssel steht
- **THEN** lehnt die Validierung ab

#### Scenario: Empfängeradresse fehlt

- **WHEN** `[osc.out]` ohne `device` und `group` gelesen wird
- **THEN** gilt `device = 0` und `group = 1`

#### Scenario: Group ungültig

- **WHEN** `osc.out.group = 16` gesetzt wird
- **THEN** lehnt die Validierung mit Pfad `osc.out.group` ab

### Requirement: Ausgang folgt dem Apply

Nach einem Apply SHALL der Ausgang ohne Neustart lauschen, schweigen oder die
neuen Ziele, freien Adressen und die MSC-Adresse verwenden.

#### Scenario: Zur Laufzeit eingeschaltet

- **WHEN** der Daemon mit ausgeschaltetem Ausgang läuft und ein Apply ihn einschaltet
- **THEN** lauscht er auf dem konfigurierten Port, ohne dass der Dienst neu startet

#### Scenario: Ziel nach Apply

- **WHEN** ein Apply die Zielliste ändert
- **THEN** verwendet die nächste Übersetzung nur noch die neue Liste

#### Scenario: Adresse nach Apply

- **WHEN** ein Apply `osc.out.device` ändert, während der Ausgang an ist
- **THEN** filtert das nächste Datagramm mit der neuen Device-ID, ohne Neustart
