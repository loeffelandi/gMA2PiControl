# Spec Delta

## ADDED Requirements

### Requirement: Argument-Schema-Validierung

Werkzeuge MUST Argument-Schlüssel ablehnen, die nicht im deklarierten
`inputSchema` stehen (`additionalProperties: false`). Unbekannte oder falsch
geschriebene Felder MUST als Werkzeugergebnis mit `isError: true` und Nennung
des Schlüssels zurückkommen, statt still ignoriert zu werden.

#### Scenario: Unbekanntes Argument

- **WHEN** `tools/call` ein Argument wie `replace_override_in` (Tippfehler)
  mitgibt, das das Schema nicht kennt
- **THEN** ist die Antwort ein Ergebnis mit `isError: true`, das den unbekannten
  Schlüssel nennt, und die Konfiguration bleibt unverändert

#### Scenario: Bekanntes Argument bleibt gültig

- **WHEN** ein Werkzeug nur deklarierte Argumente erhält
- **THEN** läuft es wie bisher