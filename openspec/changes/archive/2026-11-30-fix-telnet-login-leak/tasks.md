# Tasks

## 1. Maskierung im Telnet-Pfad

- [x] 1.1 `ma2_telnet.py`: Login-Kommando im `command()`-DEBUG-Log und in
  `TelnetError`/`CommandError` maskieren (Passwort → `***`), `connect()`-Fehler
  ohne Klartext-Kommando, `quote()`-ValueError ohne Klartextwert. Prüfen: neue
  Tests in `tests/test_ma2_telnet.py` (Login-Timeout, abgelehnter Login,
  DEBUG-Log, `quote` mit `"`) bestehen und enthalten kein Passwort.
- [x] 1.2 Fehler-Log des fehlgeschlagenen Logins bleibt erhalten
  (`_sync_loop` loggt den Grund ohne Secret). Prüfen: bestehender
  `test_failed_sync_reports_and_retries` plus neuer Test „Login-Fehler wird
  geloggt, ohne Passwort".

## 2. Redaction und Sync-Loop

- [x] 2.1 `logging_setup._SECRET_KEYS` um die positionale Login-Form erweitern.
  Prüfen: neuer Test in `tests/test_logging.py` (`login "svt" "geheim"` → `***`,
  auch im Traceback).
- [x] 2.2 `_sync_loop` fängt `ValueError`; Status-Fehler ohne Secret. Prüfen:
  neuer Test in `tests/test_midi_remote_service.py` (Passwort mit `"` → Retry,
  kein Task-Tod, `status.error` ohne Passwort).

## 3. Integration

- [x] 3.1 `/api/status` und `/api/events` liefern kein Passwort im `sync.error`.
  Prüfen: Test in `tests/test_web.py` / `tests/test_api_integration.py` mit
  simuliertem Login-Fehler.
- [x] 3.2 Volle Python-Suite grün. Prüfen: `pytest -q`.

## Workflow follow-up

- Change nach Review archivieren und die Haupt-Spec `midi-remote-sync` prüfen.