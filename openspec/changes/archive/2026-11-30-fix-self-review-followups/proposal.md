# Proposal

## Why

Die Nacharbeit der Code-Review schützt das Passwort und begrenzt den Fader-Wartepuffer, bricht aber den nächsten Deploy und ändert drei sichtbare Verträge: ein abgelaufener Wait sendet die Knopfposition, eine Passwort-Kopie verdrängt ein Konfigurations-Backup, und ein fehlgeschlagener Aktivierungs-Hook gilt als erfolgreiches Apply.

## What Changes

- Offline-Deploy installiert das Paket weiter ohne PyPI, auch wenn im venv kein setuptools liegt. Der Hinweis auf die einmalige Online-Installation erscheint, wenn Laufzeitabhängigkeiten fehlen, und nennt setuptools mit.
- Ein Encoder, dessen Fader-Wait abläuft, ohne dass die Konsole einen Wert geliefert hat, sendet diese Bewegung nicht.
- Zeitgestempelte `.password`-Kopien rotieren in einem eigenen Kontingent. Die zwanzig wiederherstellbaren Konfigurations-Backups bleiben davon unberührt.
- Schlägt ein Activate-Hook oder `apply_config` fehl, laufen die übrigen Hooks weiter, und der Apply-Aufruf meldet den Fehler.
- Der CI-Vergleich von `web/dist` sieht auch unversionierte Dateien.

Deploy und der CI-Vergleich ändern kein Spec-Verhalten der laufenden Software. Ihr Plan steht im Design.

## Capabilities

### New Capabilities

### Modified Capabilities

- `executor-playback`: Ein abgelaufener Fader-Wait ohne Konsolenwert sendet keine Knopfposition.
- `runtime-config`: Aktivierungsfehler werden nicht als Erfolg gemeldet. Passwort-Kopien rotieren getrennt von den Konfigurations-Backups.

## Impact

- `deploy/install.sh`, `docs/deploy.md`
- `ma2pi/playback.py`, `tests/test_playback.py`
- `ma2pi/config_store/backups.py`, `tests/test_config_store.py`
- `ma2pi/runtime.py`, `tests/test_runtime.py`
- `.github/workflows/ci.yml`
- Offen und hier nicht erneut spezifiziert: `ensure-web-dist-sync` verlangt den Dist-Vergleich bereits. Dieser Change verschärft nur die Prüfung.
