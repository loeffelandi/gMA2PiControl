# Proposal

## Why

Das MA2-Passwort kann über den Telnet-Login-Pfad in Logs, Fehlermeldungen und
die Status-API gelangen: das DEBUG-Log des Login-Kommandos, `TelnetError` /
`CommandError` mit dem vollen Befehl und der `quote()`-ValueError mit Klartext.
Das verletzt das dokumentierte Sicherheitsversprechen (`docs/configuration.md`,
ADR-0013, `config-ui` „MA2-Zugangsdaten verwalten") — auch im akzeptierten
LAN-Modell. Der Log eines fehlgeschlagenen Logins soll dabei erhalten bleiben.

## What Changes

- Das Telnet-Login-Kommando wird nie mit Klartext-Passwort geloggt; das DEBUG-Log
  maskiert das Passwort.
- Fehlermeldungen und die Status-API enthalten kein Passwort; der Grund eines
  fehlgeschlagenen Logins bleibt sichtbar und wird geloggt.
- Die Log-Redaction erfasst auch die positionale Form `login "benutzer" "passwort"`.
- Der `quote()`-ValueError (Passwort mit `"`) leakt keinen Klartext und wird vom
  Sync-Loop sauber behandelt (Retry mit Backoff statt Task-Tod).

## Capabilities

### New Capabilities

_Keine._

### Modified Capabilities

- `midi-remote-sync`: neues Requirement „Telnet-Login ohne Geheimnis-Leak"
  (ADDED) — Maskierung in Log/Fehler/Status, Erhalt des Fehler-Logs, Redaction
  der Login-Form, `quote()`-Fehlerbehandlung.

## Impact

- `ma2pi/ma2_telnet.py` (`quote`, `command`, `connect`, `CommandError`),
  `ma2pi/logging_setup.py` (Redaction), `ma2pi/midi_remote_service.py`
  (`_sync_loop` fängt `ValueError`).
- Tests: `tests/test_ma2_telnet.py`, `tests/test_logging.py`,
  `tests/test_midi_remote_service.py`, `tests/test_web.py`.
- Keine API-Formänderung; die Status-Fehlermeldung bleibt, nur ohne Secret.