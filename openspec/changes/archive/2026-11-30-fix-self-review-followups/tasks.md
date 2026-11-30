# Tasks

## 1. Offline-Deploy ohne setuptools

- [x] 1.1 `deploy/install.sh`: `import setuptools` im venv. Liegt es vor, `pip install --no-index --no-build-isolation --no-deps` wie bisher. Fehlt es, `pip` überspringen und eine Zeile loggen, dass die Metadaten in site-packages nicht aktualisiert wurden. Die Importprüfung von `aiohttp`, `tomlkit` und `websockets` bleibt danach. Fehlen sie, endet das Skript mit dem einmaligen Befehl `pip install "${APP_DIR}" "setuptools>=68"`. Prüfen: `bash -n deploy/install.sh`. In einem venv ohne setuptools und mit den drei Paketen läuft der relevante Abschnitt ohne Netz durch und ruft `pip` nicht auf. Ohne die drei Pakete endet er mit dem Online-Befehl und Exit ungleich 0.
- [x] 1.2 `docs/deploy.md`: der einmalige Online-Befehl nennt `setuptools>=68`, und der Abschnitt sagt, dass ohne setuptools der kopierte Baum unter `/opt/ma2pi/app` der laufende Stand ist. Prüfen: die beiden Sätze stehen im Update-Abschnitt und nennen keinen zweiten Installationsweg.

## 2. Abgelaufener Fader-Wait

- [x] 2.1 `ma2pi/playback.py`: abgelaufene Warte verwerfen. Ohne gemeldeten Faderwert nichts senden und nicht neu anfragen. Liegt der Wert vor und der Beschleuniger hat keine Basis, `seed` und diesen Tick nicht senden. Bankwechsel bleibt bei `_adopt`. Prüfen: `test_unanswered_fader_wait_expires` plus neue Fälle in `tests/test_playback.py` für Weiterdrehen ohne Frame und ohne weitere `request_playbacks`, für einen nach dem Ablauf eintreffenden Wert als Basis des nächsten Schritts, und dafür, dass ein Wert vor Ablauf die behaltenen Bewegungen weiter übernimmt.

## 3. Getrennte Backup-Kontingente

- [x] 3.1 `rotate_backups` in `ma2pi/config_store/backups.py`: `.password`-Dateien und die übrigen Backups je mit `keep` rotieren. Prüfen: `tests/test_config_store.py` hält bei vollem Konfigurations-Kontingent plus einer Passwort-Kopie alle Konfigurations-Backups, löscht überzählige Passwort-Kopien und löscht dabei kein `config-*.toml`. `test_rotate_backups_drops_old_password_copies` bleibt grün.

## 4. Fehlgeschlagenes Apply

- [x] 4.1 `ma2pi/runtime.py`: Aktivierungsschritte und `apply_config` alle ausführen, die erste Ausnahme merken und nach der Schleife auslösen, bevor Erfolgs-Log und `reconnect`. `finally` taut weiter auf. Prüfen: `test_failing_activate_hook_does_not_skip_the_next` erwartet den Fehler vom Apply, `seen == ["boom", "later"]`, und ein fehlschlagendes `apply_config` lässt einen folgenden Hook laufen und überspringt `reconnect`.

## 5. Dist-Vergleich

- [x] 5.1 `.github/workflows/ci.yml`: nach dem Build `git status --porcelain --untracked-files=all -- web/dist`. Jede Ausgabe lässt den Schritt fehlschlagen. Prüfen: im Arbeitsbaum mit unversionierter `web/dist/assets/index-*.js` ist die Ausgabe nicht leer. Ein zweiter `npm run build` ohne Quellenänderung erzeugt keine neue Zeile über die schon bekannten Dist-Änderungen hinaus.

## Workflow follow-up

- Diesen Change archivieren, wenn die Umsetzung reviewed ist. `ensure-web-dist-sync` und `fix-second-review-findings` bleiben eigene Changes.
