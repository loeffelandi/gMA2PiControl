# Spec Delta

## ADDED Requirements

### Requirement: Telnet-Login ohne Geheimnis-Leak

Der Telnet-Login MUST das MA2-Passwort weder in Logzeilen noch in Fehlermeldungen
noch im Status der Web-UI offenlegen. Ein fehlgeschlagener Login MUST mit seinem
Grund geloggt und im Status sichtbar bleiben. Die Log-Redaction MUST auch die
positionale Form `login "benutzer" "passwort"` schwärzen.

#### Scenario: Login-Timeout ohne Passwort

- **WHEN** der Telnet-Login in einen Timeout oder OSError läuft
- **THEN** nennen Fehlermeldung und Status den Grund (z. B. „Telnet abgebrochen
  bei login"), enthalten aber nicht das Passwort, und der Fehler wird geloggt

#### Scenario: Abgelehnter Login bleibt geloggt

- **WHEN** die MA die Anmeldung ablehnt
- **THEN** wird genau eine Fehlermeldung ohne Passwort geloggt, der Status zeigt
  den Grund, und der Backoff-Retry läuft weiter

#### Scenario: DEBUG-Log maskiert das Login-Kommando

- **WHEN** ein Telnet-Befehl auf DEBUG geloggt wird und es der Login ist
- **THEN** erscheint das Passwort als `***`, Benutzer und Befehl bleiben lesbar

#### Scenario: Redaction der positional Login-Form

- **WHEN** eine Logzeile oder ein Traceback `login "svt" "geheim"` enthält
- **THEN** wird `geheim` zu `***` geschwärzt

#### Scenario: Passwort mit Anführungszeichen

- **WHEN** das Passwort ein `"` enthält und `quote()` einen ValueError wirft
- **THEN** enthält die Meldung keinen Klartext des Passworts, und der Sync-Loop
  fängt den Fehler, meldet ihn ohne Secret und wiederholt mit Backoff, statt den
  Task zu beenden