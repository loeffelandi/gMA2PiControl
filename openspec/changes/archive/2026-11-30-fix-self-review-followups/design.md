# Design

## Context

Siehe `proposal.md`. Der Dienst startet mit `python -m ma2pi` und Arbeitsverzeichnis `/opt/ma2pi/app`, also dem Baum, den `install.sh` vor dem `pip`-Aufruf kopiert. `pip install --no-build-isolation` braucht setuptools im venv. Die bisherige Installation mit Build-Isolation lässt setuptools dort nicht zurück. Im venv dieses Checkouts fehlt es.

Die Fader-Warte, die Backup-Rotation und der Apply-Pfad sind in `ma2pi/playback.py`, `ma2pi/config_store/backups.py` und `ma2pi/runtime.py` schon umgebaut. Dieser Change korrigiert das Verhalten, ohne die offenen Changes `fix-second-review-findings` und `ensure-web-dist-sync` umzuschreiben.

## Goals / Non-Goals

**Goals:**

- Ein Deploy auf einem venv ohne setuptools und ohne Netz läuft durch, wenn die Laufzeitabhängigkeiten schon da sind.
- Ein abgelaufener Fader-Wait sendet nichts und fordert nicht im Takt neu an. Ein später gemeldeter Wert wird die Basis der nächsten Bewegung.
- Passwort-Kopien und Konfigurations-Backups haben getrennte Kontingente à `MAX_BACKUPS`.
- Alle Aktivierungsschritte laufen. Der erste Fehler wird nach der Schleife ausgelöst.
- `git status --porcelain` sieht unversionierte Dateien unter `web/dist`.

**Non-Goals:**

- Den schon getauschten Konfigurationsstand zurückrollen, wenn ein Aktivierungsschritt fehlschlägt.
- setuptools ins Repo legen oder PyPI vom Pi aus ansprechen.
- P2, P4, Lint in der CI, das Commit von `web/dist`, das Archivieren der anderen Changes.

## Decisions

### D1: Kopierter Baum gilt, pip nur mit vorhandenem setuptools

`install.sh` prüft `import setuptools` im venv.

- Vorhanden: `pip install --no-index --no-build-isolation --no-deps` wie heute.
- Fehlt: kein `pip`, eine Zeile ins Log, dass die Paketmetadaten in site-packages nicht aktualisiert wurden. Der kopierte Baum ist der Stand, den der Dienst importiert. Der Deploy geht weiter.
- Die Importprüfung von `aiohttp`, `tomlkit` und `websockets` bleibt danach. Schlägt sie fehl, endet das Skript mit dem einmaligen Online-Befehl `pip install "${APP_DIR}" "setuptools>=68"`. Der Befehl steht auch in `docs/deploy.md`.

Verworfen: setuptools bei jedem Deploy aus dem Netz holen. Das Show-Netz hat keins. Verworfen: ein Wheel mit ausliefern. Der Dienst braucht es zur Laufzeit nicht, und die Kopie nach `/opt/ma2pi/app` ist der laufende Code.

### D2: Ablauf beendet die Warte, ohne zu senden oder neu anzufragen

In `_handle_encoder`, nachdem eine abgelaufene Warte samt Bewegungen verworfen wurde:

- Kein gemeldeter Faderwert: `return True`. Kein `_request_fader`, kein `_adopt`. `_adopt` würde bei fehlendem Wert eine neue Warte anlegen und damit die Anfrage-Schleife wieder öffnen.
- Gemeldeter Wert, Beschleuniger für diesen Schlüssel noch ohne Basis: `seed` mit der aktuellen Rohposition und dem gemeldeten Wert, dann `return True`. Dieser Tick sendet nicht. Der nächste Tick läuft über die bestehende Differenz.
- Sonst der bisherige Beschleuniger-Pfad.

Ein Wert, der eintrifft, solange die Warte noch lebt, bleibt beim bestehenden Replay der behaltenen Bewegungen. Ein Bankwechsel ruft weiter `_adopt` und darf bei fehlendem Wert neu anfragen. Das ist die Neuübernahme aus der Spec.

### D3: Zwei Listen in `rotate_backups`

`_is_backup` teilt in Passwort-Dateien (Endung `.password`) und den Rest. Jede Liste behält die neuesten `keep` Einträge, Default `MAX_BACKUPS` (20). `_backup_entries` listet Passwortdateien schon nicht. Die Migration, die eine Kopie anlegt, bleibt. Sie verdrängt damit kein `config-*.toml` und kein Satz-Verzeichnis.

Verworfen: Passwortdateien von der Rotation ausnehmen. Dann lägen die Migrationskopien unbegrenzt. Verworfen: ein kleineres eigenes Kontingent. Ein gemeinsamer Deckel von 20 ist derselbe Wert wie bei der Konfiguration und reicht für die eine Migrationskopie.

### D4: Hooks durchlaufen, Fehler danach auslösen

Die Schleife in `_activate` fängt Ausnahmen weiter pro Schritt, merkt sich die erste und führt die übrigen Schritte aus, einschließlich `apply_config`. Danach, noch vor dem Erfolgs-Log und vor `reconnect`: wenn eine Ausnahme liegt, diese auslösen. `finally` taut weiter auf. `reconnect` läuft nur, wenn kein Aktivierungsschritt fehlgeschlagen ist.

Der Tausch und die Generation sind dann schon erfolgt. Die API antwortet mit dem bisherigen Apply-Fehler. Ein Zurückrollen des Tauschs ist bewusst nicht Teil dieses Changes.

### D5: Dist-Vergleich über `git status --porcelain`

Der CI-Schritt nach dem Build wird `git status --porcelain --untracked-files=all -- web/dist`. Jede Ausgabe, auch `??` für eine neue `index-*.js`, lässt den Schritt fehlschlagen. `git diff --exit-code` bleibt nicht die einzige Prüfung, weil es unversionierte Dateien nicht zeigt.

## Risks / Trade-offs

- [Risk] Ohne setuptools bleibt die Distribution in site-packages alt, während `/opt/ma2pi/app` neu ist. → Der Unit-Start importiert das Arbeitsverzeichnis zuerst. `docs/deploy.md` sagt das. Der einmalige Online-Befehl installiert setuptools, damit spätere Deploys `pip` wieder laufen lassen.
- [Risk] Nach dem Timeout ignoriert der Encoder weitere Ticks, bis ein Faderwert oder ein Bankwechsel kommt. → Das ist das Spec-Verhalten. Die erste Anfrage der ursprünglichen Warte ist schon raus.
- [Risk] Ein Apply, dessen Hook fehlschlägt, hat die Generation schon erhöht und meldet trotzdem einen Fehler. → Die Oberfläche zeigt den Fehler. Der Stand auf der Platte ist der neue. Ein Rollback des Tauschs wäre ein eigener Change.
- [Risk] `git status` auf dem Runner sieht Zeilenenden oder Dateirechte als Drift. → Derselbe Vergleich, den ein sauberer zweiter Build lokal schon besteht. Schlägt CI dauerhaft fehl, ist das ein echter Build-Unterschied, kein blinder Exit.

## Migration Plan

Der kaputte `pip`-Aufruf ist noch nicht deployed. Dieser Change muss in dem Commit liegen, der `install.sh` zum ersten Mal so auf den Pi schiebt. Ein schon laufender Dienst bleibt unberührt, bis `./deploy/push.sh` durchläuft. Rollback ist der vorherige Commit über `git push --force-with-lease pi <commit>:main`, wie in `docs/deploy.md`.

## Open Questions

Keine. Die Kontingentgröße bleibt 20, der Deploy überspringt `pip` ohne setuptools, und ein fehlgeschlagenes Apply rollt den Tausch nicht zurück.
