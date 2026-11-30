# Spec Delta

## ADDED Requirements

### Requirement: Aktivierungsfehler bleiben ein fehlgeschlagenes Apply

Nach dem Tausch der Konfiguration SHALL jeder registrierte Aktivierungsschritt
und die Übernahme in die laufende MA-Session ausgeführt werden, auch wenn ein
früherer Schritt fehlschlägt. Schlägt mindestens einer fehl, MUST der
Apply-Aufruf mit einem Fehler enden und MUST NOT die neue Konfiguration als
erfolgreich angewendet melden.

#### Scenario: Ein Schritt fehlschlägt, der nächste läuft

- **WHEN** beim Aktivieren ein Aktivierungsschritt fehlschlägt und ein weiterer
  registriert ist
- **THEN** wird der weitere Schritt ausgeführt und der Apply-Aufruf meldet
  einen Fehler

#### Scenario: MA-Session übernimmt die Konfiguration nicht

- **WHEN** die Konfiguration getauscht ist und die Übernahme in die laufende
  MA-Session fehlschlägt
- **THEN** meldet der Apply-Aufruf einen Fehler und nicht einen erfolgreichen
  Apply

### Requirement: Passwort-Kopien rotieren getrennt

Zeitgestempelte Kopien der Passwortdatei im Backup-Verzeichnis SHALL in einem
eigenen Kontingent rotieren. Sie MUST NOT die Zahl der wiederherstellbaren
Konfigurations-Backups verringern und MUST NOT in der Backup-Liste der
Oberfläche erscheinen.

#### Scenario: Passwort-Kopie verdrängt kein Konfigurations-Backup

- **WHEN** das Kontingent der Konfigurations-Backups voll ist, eine
  Passwort-Kopie im selben Verzeichnis liegt und eine weitere Konfiguration
  gesichert wird
- **THEN** bleibt die Zahl der wiederherstellbaren Konfigurations-Backups
  gleich und die Passwort-Kopie belegt keinen dieser Plätze

#### Scenario: Alte Passwort-Kopien fallen heraus

- **WHEN** mehr Passwort-Kopien vorliegen, als ihr Kontingent erlaubt
- **THEN** werden die ältesten Passwort-Kopien gelöscht und kein
  Konfigurations-Backup
