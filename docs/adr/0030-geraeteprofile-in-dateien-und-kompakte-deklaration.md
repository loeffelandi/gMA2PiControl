# 0030. Geräteprofile in Dateien und kompakte Deklaration

* Datum: 2026-11-29
* Entscheider: Andreas
* Konsultiert: –
* Informiert: –

## Status

Accepted (2026-11-29)

Ergänzt [6. Konfigurationsschema in TOML](0006-konfigurationsschema-in-toml.md)

Ergänzt [9. Konfigurationsspeicherung unter /var/lib/ma2pi](0009-konfigurationsspeicherung-unter-var-lib-ma2pi.md)

Related to [28. Modulstruktur: Pakete mit stabiler Fassade](0028-modulstruktur-pakete-mit-stabiler-fassade.md)

## Kontext und Problemstellung

`config.toml` wuchs auf rund 2700 Zeilen, davon etwa 2000 für Geräteprofile und
Layouts: sechs MIDICRAFT-Modelle, die sich fast nur im Präfix und in der Zahl der
Controls unterscheiden, jeweils 16 Bänke und je Control ein eigener
`[[…controls]]`-Block. Die Datei ist kaum zu überblicken, und ein neues Gerät
bedeutet, Hunderte Zeilen zu kopieren. Gleichzeitig sind gelernte Bank-Noten
Nutzerdaten, das Control-Inventar dagegen Hardware-Beschreibung.

## Entscheidungstreiber

* Ein Gerät soll an einem Ort stehen und als Ganzes kopierbar sein.
* Eine monolithische `config.toml` bleibt gültig; kein Zwang zur Migration.
* Alles hinter dem Parser (`mapping`, `feedback`, `web`, API, UI) bleibt
  unverändert; `GET /api/config` liefert dieselbe Struktur.
* Das Schreiben darf die Garantie „ein Abbruch zerstört nichts“ nicht aufweichen.
* Gelernte Noten gehen bei einem Update nie verloren.

## Betrachtete Optionen

* Profildateien als vollwertiger Speicherort (Option A) plus kompakte Deklaration
* Profildateien nur lesend, gelernte Noten als Überlagerung in `config.toml` (Option B)
* Nur die kompakte Deklaration, alles bleibt in `config.toml`
* Generische Vererbung (`extends`) statt Mustern

## Entscheidung

Gewählt: **Profile und Layouts in je einer Datei (Option A), dazu eine kompakte
Deklaration; beides unabhängig voneinander nutzbar.**

* **R1 Alles in der Profildatei.** Eine Datei `<profil>.toml` enthält `[profile]`
  und optional `[layout]`, auch gelernte Noten; `ConfigStore` schreibt dorthin.
* **R2 Datei je Profil (= Gerätemodell).** Dateiname = Profilname. `[devices.*]`
  bleibt in `config.toml` (USB-IDs sind anlagenspezifisch).
* **R3 Mehrdatei-Schreiben.** Vorab Backup des vollständigen alten Satzes; jede
  Datei einzeln per temp+fsync+rename, Profildateien zuerst, `config.toml` zuletzt;
  unveränderte Dateien werden nicht geschrieben. Ein Abbruch dazwischen hinterlässt
  vollständig lesbare Dateien; ein Querverweis-Fehler wird beim Start mit Dateiname
  gemeldet, das Backup ist der Rückweg.
* **R4 Explizit über `profiles_dir`.** Kein Auto-Discovery. Nur relativer Pfad ohne
  `..`, aufgelöst im Konfigurationsverzeichnis, Symlinks hinaus werden abgelehnt;
  `PUT /api/config` verwirft den Schlüssel.
* **R5 Backup als Satz.** Mit `profiles_dir` ist ein Backup ein Verzeichnis
  `config-<Zeit>/` (`config.toml` plus Profildateien), ebenso `last-good/`; ohne
  `profiles_dir` bleibt es bei `config-<Zeit>.toml`. `GET /api/backups` liefert
  zusätzlich `kind` (`file`/`set`). Restore eines Satzes ersetzt den Satz, ein
  Einzeldatei-Backup aktiviert eine Konfiguration ohne `profiles_dir`. Rotation
  zählt Backups, nicht Dateien.
* **R6 Kompakte Syntax mit einem Platzhalter `{n}`.** `bank_count`,
  `control_groups` (`prefix`, `kind`, `count`, `label`, `label_start`) und Layout-
  Zellmuster (`count`, `start`). Expansion beim Laden; die ausgeschriebene Form
  bleibt gültig und ist, was die API liefert (Äquivalenztest).
* **R7 Schreibnormalisierung nur für `banks`.** Bänke, die dem Erzeugten
  entsprechen, werden nicht ausgeschrieben; alle anderen Schlüssel bleiben
  unangetastet. Ein Patch mit `controls` gegen `control_groups` wird abgelehnt.
* **R8 Beide Teile, kompakte Deklaration zuerst.** Sie liefert fast den ganzen
  Größengewinn (Konfiguration plus Profile rund 2700 → 1260 Zeilen) ohne Eingriff in
  Schreiben und Backups.
* **R9 Ein Profil je physischem Gerät.** Zwei Geräte desselben Modells teilen sich
  kein Profil, weil Noten je Bank gerätespezifisch sind; das Rezept dazu steht im README.

Umsetzung: `ma2pi/config/profiles/{files,templates}.py`, `ma2pi/config/patterns.py`,
das Paket `ma2pi/config_store/` (ADR-0028: Fassade `ma2pi.config_store` bleibt),
`ma2pi/split_config.py` (`--split-config`), `deploy/install.sh` kopiert mitgelieferte
`profiles.d/*.toml` nur, wenn die Datei fehlt.

### Konsequenzen

* Gut, weil `config.toml` übersichtlich bleibt und ein Gerät eine Datei ist.
* Gut, weil Parser-Nachbarn, API und UI unverändert bleiben (D1: Expansion beim Laden).
* Gut, weil Updates gelernte Noten nie überschreiben.
* Schlecht, weil „die Konfiguration“ aus mehreren Dateien besteht und Schreiben,
  Backup und Restore Mehrdatei-Logik brauchen.
* Schlecht, weil Änderungen an mitgelieferten Profilen bestehende Installationen
  nicht erreichen; sie müssen von Hand übernommen werden.
* Schlecht, weil die kompakte Syntax eine zusätzliche kleine Sprache ist.
* Schlecht, weil ein Layout, dessen Schlüssel vom Profilnamen abweicht
  (zum Beispiel `[layouts.front]` für `cherry-g86`), in `config.toml` bleibt.

### Bestätigung

Accepted. Der Hardware-Smoke vom 2026-11-29 auf dem Pi (`--split-config`,
`--check-config`, Neustart, Bank lernen: nur die Profildatei ändert sich,
Backup-Liste, Restore eines Satzes) ist protokolliert in
`docs/hardware-smoke-2026-11-29b.log`. Äquivalenztest, Golden-Tests auf
`redacted_config()` und die Dateisatz-Tests sichern die Umsetzung zusätzlich ab.
Die mitgelieferten Layouts tragen den Profilnamen als Schlüssel
(`[layout]` in `cherry-g86.toml` und `asl-mk2-e4b3.toml`).

## Vor- und Nachteile der Optionen

### Profildateien (A) plus kompakte Deklaration

* Gut, weil ein Gerät an einem Ort liegt und als Ganzes kopierbar ist.
* Schlecht, weil das Schreiben mehrere Dateien betrifft (R3, R5).

### Profildateien nur lesend, Überlagerung in `config.toml` (B)

* Gut, weil Schreiben und Backups unverändert blieben.
* Schlecht, weil die Daten eines Geräts an zwei Orten liegen und Überlagerungsregeln nötig sind.

### Nur kompakte Deklaration

* Gut, weil kein Mehrdatei-Risiko entsteht.
* Schlecht, weil `config.toml` lang bleibt und Geräte nicht als Datei kopierbar sind.

### Vererbung (`extends`)

* Gut, weil sie auch `led_feedback` teilen könnte.
* Schlecht, weil sie ein neues Konzept mit Zyklenprüfung ist; für sechs Profile
  unverhältnismäßig.

## Weitere Informationen

OpenSpec-Change `device-profile-files`. Folge-Ideen: Geräteerkennung als Profil-Katalog
mitliefern, Versionsnummer für mitgelieferte Profile, Layout-Schlüssel an Profilnamen
angleichen.
