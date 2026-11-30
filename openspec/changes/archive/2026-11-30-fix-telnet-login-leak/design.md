# Design

## Context

Siehe proposal.md – Why. Leak-Stellen: `ma2_telnet.py` `command()` DEBUG-Log
(Z. 192) und `TelnetError`-Raise (Z. 199) mit `command!r`; `CommandError` (Z. 33)
mit vollem Befehl; `connect()` `from exc` hängt die Original-Exception an die
Traceback-Kette; `quote()` ValueError (Z. 126) mit Klartextwert. Weitergabe über
`midi_remote_service._sync_loop` → `status()["sync"]["error"]` → `/api/status`
(JSON, ohne Log-Redaction). `logging_setup._SECRET_KEYS` matcht nur
`schlüssel=value`, nicht das positionale `login`.

## Goals / Non-Goals

**Goals:**

- Kein Passwort in Log, Fehlermeldung oder Status; der Fehler-Log des
  fehlgeschlagenen Logins bleibt erhalten.
- Redaction als Defense-in-depth, auch für Tracebacks.

**Non-Goals:**

- Änderung des LAN-Bedrohungsmodells (ADR-0013 bleibt).
- Änderung der Login-Protokoll-Bytes; PIN-/Token-Themen.

## Decisions

### D1: Maskierung an der Quelle, nicht nur Redaction

Das Login-Kommando wird beim Loggen und in Fehlermeldungen maskiert (Passwort →
`***`), bevor es Log oder Status erreicht. `command()` loggt das Login-Kommando
maskiert; `TelnetError`/`CommandError` tragen eine maskierte Befehl-Referenz
(z. B. `login "user" "***"` oder nur `login`). `connect()` verpackt Fehler ohne
Klartext-Kommando; die `from exc`-Kette darf kein Passwort tragen.

*Alternativen:* nur die Redaction-Regex erweitern — verworfen, weil die
Status-API (JSON) nicht durch den Log-Filter läuft; die Quelle muss sauber sein.

### D2: Redaction-Regex erweitern (Defense-in-depth)

`_SECRET_KEYS` um ein Muster für `login\s+"[^"]*"\s+"[^"]*"` erweitern, das den
zweiten Wert schwärzt. Fängt Tracebacks und Reste.

*Alternativen:* generisches positionales Muster — zu breit, verworfen.

### D3: quote()-Fehler ohne Klartext, ValueError im Sync-Loop

`quote()` nennt im ValueError das Feld, nicht den Wert. `_sync_loop` fängt
zusätzlich `ValueError`, meldet ohne Secret und wiederholt mit Backoff.

*Alternativen:* Passwort-Zeichensatz schon in `parse_ma2` ablehnen — möglich,
aber der Sync-Loop muss den Fehler trotzdem sauber behandeln; daher beides.

## Risks / Trade-offs

- [Risk] Maskierung verdeckt Diagnose-Info → Befehl und Grund bleiben lesbar,
  nur das Secret wird maskiert.
- [Risk] Regex zu breit → nur die Login-Form; Tests decken Nicht-Treffer ab.

## Migration Plan

Reiner Code-Fix, keine Datenmigration. Deploy über `push.sh`. Bereits bestehende
Journal-Einträge können das Passwort enthalten und werden nicht nachträglich
bereinigt (Journal ist volatil, SD-Schonung).