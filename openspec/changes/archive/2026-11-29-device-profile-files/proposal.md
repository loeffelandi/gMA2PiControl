# Proposal

> **Status: Review abgeschlossen (Andreas, 2026-11-29).** Entscheidungen R1–R9
> stehen in `design.md` (Abschnitt „Review-Entscheidungen“).

## Why

`config.toml` hat 2617 Zeilen / 65 KB. Gemessen entfallen davon **2000 Zeilen
(76 %) auf Geräteprofile und Layouts** – allein die sechs MIDICRAFT-Modelle
samt Layout machen 1647 Zeilen (63 %) aus. Die eigentliche Betriebskonfiguration
(`ma2`, `mapping`, `devices`, `hardkeys`, Hilfsdienste) ist ~620 Zeilen groß.

Zwei Probleme überlagern sich:

- **Organisation**: Hardware-Beschreibungen (Control-Inventar, Layout, Bank-
  Schema eines Geräts) liegen in derselben Datei wie die Show-spezifische
  Konfiguration. Wer ein Gerät hinzufügt oder anpasst, scrollt durch 2000
  Zeilen fremde Geräte; Diffs und Backups mischen beides.
- **Redundanz**: Die sechs MIDICRAFT-Profile unterscheiden sich nur in Präfix
  und Control-Gruppen. Jedes Profil enthält 25–30 fast gleiche `[[controls]]`-
  Tabellen (5 Zeilen je Control) und 16 Bank-Tabellen, von denen 15 leer sind
  (`notes = {}`, Kanal = Nummer); die Layouts wiederholen das Raster mit
  denselben Labels.

Jedes Profil besitzt bereits einen natürlichen Schlüssel (`layouts` sind nach
Profil benannt, `devices.<name>.profile` verweist darauf). Das legt eine Datei
je Profil nahe. Zusätzlich lässt sich die Redundanz durch eine kompakte
Deklaration beseitigen, ohne dass Laufzeit, API oder UI davon etwas merken.

## What Changes

**Teil A – Eine Datei je Geräteprofil**

- Optionaler Schlüssel `profiles_dir` in `config.toml` (relativ zum
  Konfigurationsverzeichnis). Jede `<profilname>.toml` darin definiert genau
  ein Profil samt optionalem Layout. Ohne den Schlüssel bleibt alles wie heute;
  eine monolithische `config.toml` bleibt gültig, Mischbetrieb ist erlaubt,
  Doppeldefinitionen sind ein Fehler.
- `ConfigStore` schreibt Änderungen an einem Profil (typisch: gelernte
  Bank-Belegung) in die Datei **dieses** Profils, alles andere nach
  `config.toml`; Kommentare bleiben erhalten.
- Backups und Restore arbeiten auf dem **Dateisatz**; alte Einzeldatei-Backups
  bleiben wiederherstellbar.
- Migrationsbefehl `python -m ma2pi --split-config` teilt eine bestehende
  `config.toml` idempotent, mit Backup und Validierung auf.
- Fehlermeldungen nennen die betroffene Datei; `--check-config` prüft den
  gesamten Satz; `profiles_dir` ist per API nicht änderbar (kein Datei-Orakel).

**Teil B – Kompakte Profil-Deklaration („Templates“), unabhängig von Teil A**

- `bank_count` statt 16 ausgeschriebener Bank-Tabellen (Kanal = Nummer, leer);
  explizite Bänke überschreiben je Nummer.
- `control_groups` (Präfix, Art, Anzahl, Label-Muster) statt einzelner Controls.
- Layout-Zellen als Muster (`count`, Platzhalter `{n}`), mischbar mit
  ausgeschriebenen Zellen in derselben Reihe.
- Alles wird beim Laden zu denselben Datenstrukturen **expandiert**:
  `GET /api/config`, UI und Laufzeit sehen unverändert die ausgeschriebene Form.
  Beim Schreiben bleibt die kompakte Form erhalten.

Gemessen per Prototyp (Task 0.2, 2026-11-29; Wegwerf-Skript, nicht committet;
alle sechs Profile und Layouts lassen sich in die Syntax aus R6 überführen, die
Rückexpansion ist je Profil und Layout identisch zur ausgeschriebenen Fassung):

| Profil | Profil vorher | Profil nachher | Layout vorher | Layout nachher | Gruppen | Bank-Überschreibungen |
|---|---:|---:|---:|---:|---:|---:|
| midicraft-enc | 252 | 35 | 58 | 28 | 6 | 1 |
| midicraft-push | 232 | 6 | 54 | 24 | 1 | 0 |
| midicraft-fade | 207 | 7 | 49 | 24 | 2 | 0 |
| midicraft-turn | 232 | 7 | 58 | 28 | 2 | 0 |
| midicraft-mix | 207 | 8 | 49 | 24 | 3 | 0 |
| midicraft-spot | 208 | 8 | 49 | 24 | 3 | 0 |
| **Summe** | **1338** | **71** | **317** | **152** | | |

Zeilen inklusive Kommentare und Leerzeilen; „nachher“ nur für Teil B (kompakte
Deklaration). Die sechs Modelle schrumpfen von 1655 auf rund 223 Zeilen, die
`config.toml` damit von etwa 2680 auf rund 1250 Zeilen; mit Teil A (je
Profil eine Datei) bleiben für die Hauptdatei rund 600 Zeilen. Je MIDICRAFT-
Datei sind es 30–60 Zeilen statt 200–300 (Profil und Layout zusammen).

- **Keine BREAKING Changes**: bestehende Konfigurationen laufen unverändert;
  die Aufteilung ist ein bewusst ausgelöster Schritt.

## Capabilities

### New Capabilities

- `device-profile-files`: Profile und Layouts als Dateien je Profil laden,
  schreiben, sichern, migrieren und prüfen; Verhältnis zur monolithischen
  Konfiguration.
- `profile-templates`: kompakte Deklaration von Bänken, Control-Gruppen und
  Layout-Zellen mit identischer Expansion und erhaltenem Schreibformat.

### Modified Capabilities

- `runtime-config`: zusätzliche Anforderungen an Schreibreihenfolge,
  Wiederanlauf und Backup/Restore, wenn die Konfiguration aus mehreren Dateien
  besteht (bestehende Anforderungen bleiben unverändert).

## Impact

- **Backend** (Pfade nach `modularize-backend-packages`, das archiviert ist):
  `ma2pi/config/loader.py` (`profiles_dir` in `_TOP_LEVEL_KEYS`, Dateisatz laden),
  `ma2pi/config/profiles/` (neu: Profildatei-Leser und `templates.py` für die
  Expansion; `parse.py`, `registry.py` bleiben die Stelle der Eindeutigkeit),
  `ma2pi/config/layouts.py` (Zellenmuster),
  `ma2pi/config_store.py` (Dateisatz, Schreibrouting, Bundle-Backups; mit
  498 Zeilen nah am 600-Zeilen-Limit, siehe Design „Risks“),
  `ma2pi/runtime.py` (`_clean_patch`: `profiles_dir` verwerfen; Restore),
  `ma2pi/web/serialize.py` (unverändert erwartet, durch Golden-Test gesichert),
  `ma2pi/cli.py` (`--split-config`, `--check-config`).
- **Deploy**: `deploy/install.sh` (Beispieldateien kopieren, nie überschreiben;
  Verzeichnis-Modi `0750`/`0640`), `docs/api.md`, `README.md`, neue ADR
  (ergänzt ADR-0006 und ADR-0009).
- **Repository**: `config.toml` wird zur schlanken Beispielkonfiguration, neue
  `profiles.d/*.toml` als mitgelieferte Geräteprofile.
- **Nicht betroffen**: Frontend (liest nur die kanonische API), `[devices.*]`
  (USB-IDs bleiben in `config.toml`), Mapping-Schema.
- **Abhängigkeiten zu anderen Changes**: `modularize-backend-packages` ist
  archiviert (2026-11-29); der Loader liegt in `config/loader.py`.
  `add-per-device-led-protocols` und `fix-midicraft-led-output` (ändern
  `led_feedback` im Profil) sind archiviert (2026-11-27); kein Rebase nötig.
  Offen bleibt `encoder-mode-led-ui` (Katalog in `config/catalog/`, ändert die
  Profilfelder nicht, ergänzt aber `led_feedback`-Katalogeinträge).
