# Spec Delta

## ADDED Requirements

### Requirement: Abschnitt OSC

Die Konfiguration SHALL `[osc]` akzeptieren: `enabled` (Bool, Default
`false`), `bind` (Default `0.0.0.0`), `port` (Default `8000`),
`allow_commands` (Default `false`), optional `[osc.msc]` (`enabled` Default
`false`, `host` nullable, `port` 6000–6100, Default `6004`, `mode` `cue`
oder `exec_page`, `protocols` aus `qlab` und `cue`) und `[[osc.routes]]`.
Unbekannte Schlüssel MUST abgelehnt werden. Fehlt `[osc]`, bleibt der
Empfänger aus.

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

### Requirement: OSC folgt der aktiven Konfiguration

Nach einem erfolgreichen Apply SHALL der OSC-Empfänger ohne Neustart der neuen
Konfiguration folgen: `enabled`, Bind, Port, MSC-Ziel und die Zuordnungsliste.
Ein Wechsel von Bind oder Port MUST den Socket schließen und neu öffnen.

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

## MODIFIED Requirements

### Requirement: Hilfsdienste folgen der aktiven Konfiguration

Nach einem erfolgreichen Apply SHALL jeder Hilfsdienst ohne Neustart mit der
neuen Konfiguration arbeiten: Eingabegeräte, Executor-Feedback, beide
Learn-Modi, `[led]`, `logging.level`, `keepalive_interval` und `[osc]`. Wird
`led.enabled` umgeschaltet oder ändern sich `[led]`-Werte, MUST die ASL-LED-
Ausgabe zur Laufzeit aktiviert, deaktiviert (`DISABLE` senden) oder aktualisiert
werden.

#### Scenario: Learn-Sitzung nach Apply

- **WHEN** eine Konfiguration angewendet wird und danach eine Learn-Sitzung
  eine Eingabe auflöst
- **THEN** verwendet die Auflösung die neue Konfiguration

#### Scenario: LED zur Laufzeit aktiviert

- **WHEN** der Daemon mit `led.enabled = false` gestartet wurde und ein Apply
  `led.enabled = true` setzt und das Gerät vorhanden ist
- **THEN** aktiviert die LED-Ausgabe den Modus innerhalb eines Prüfintervalls
  ohne Neustart

#### Scenario: LED zur Laufzeit deaktiviert

- **WHEN** die LED-Ausgabe aktiv ist und ein Apply `led.enabled = false` setzt
- **THEN** sendet sie die Abschaltsequenz (`DISABLE`) und der Client nutzt keine
  Modus-LED mehr

#### Scenario: Geänderte LED-, Log- und Keepalive-Einstellungen

- **WHEN** ein Apply Farben/Noten in `[led]`, `logging.level` oder
  `keepalive_interval` ändert
- **THEN** werden LED-Anzeige, Root-Logger und Keepalive-Takt ohne Neustart
  aktualisiert

#### Scenario: OSC folgt dem Apply

- **WHEN** ein Apply `[osc]` ändert
- **THEN** arbeitet der Empfänger ohne Neustart mit der neuen Konfiguration
