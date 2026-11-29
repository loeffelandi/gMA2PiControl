# 0028. Modulstruktur: Pakete mit stabiler Fassade

* Datum: 2026-11-29
* Entscheider: Andreas
* Konsultiert: –
* Informiert: –

## Status

Accepted

## Kontext und Problemstellung

Sechs Dateien im Backend waren über Monate zu Sammelstellen geworden:
`config.py` (≈ 3000 Zeilen), `network.py` (1623), `ma2_client.py` (1199),
`feedback.py` (1067), `web/__init__.py` und `__main__.py`. Jede Änderung an einem
Feature berührte dieselben Dateien, Reviews wurden unübersichtlich, und
`create_app`, `main` und der Konfigurations-Parser waren Einzelfunktionen von
mehreren hundert Zeilen. Die laufenden Changes (`device-profile-files`,
`encoder-mode-led-ui`) erweitern genau diese Stellen weiter.

Der Umbau soll **nur Struktur** ändern: gleiches Verhalten, gleiche öffentliche
Namen, gleiche Logger, gleiche API-Antworten.

## Entscheidungstreiber

* Kein Verhaltenswechsel; die Test-Suite (912 Tests) bleibt der Maßstab.
* Bestehende Importe in `ma2pi/` und `tests/` bleiben gültig.
* Die Konfiguration darf keine Laufzeitmodule laden (Importzyklen, Startzeit).
* Die Struktur soll sich nicht wieder zurückbilden.

## Betrachtete Optionen

* Module in Pakete mit unveränderter Fassade zerlegen
* Untermodule mit neuen Namen und alle Importe umstellen
* Struktur belassen und nur Funktionen innerhalb der Dateien kürzen

## Entscheidung

Gewählt: **Pakete mit stabiler Fassade**.

* `config`, `network`, `ma2_client`, `feedback` und `web` sind Pakete. Ihr
  `__init__.py` re-exportiert jeden bisherigen Namen mit explizitem `__all__`
  (auch `_belongs_to_block` und `_block_key`, die Tests nutzen).
* `__main__.py` ist nur noch der Einstieg; `cli`, `daemon`, `pipeline`,
  `snapshots`, `led_service` und `web_service` tragen die Verdrahtung.
* **Config ist ein Blatt**: Auf Modulebene importiert `ma2pi.config` nur Stdlib,
  `ma2pi.hardkeys`, `ma2pi.palette` und sich selbst. Typen wandern zur
  Konfiguration (`LedSettings`, `ValueAccelerationSettings`), nicht umgekehrt.
  Die wenigen Querprüfungen gegen Laufzeitmodule (`config/checks.py`) laden diese
  erst in der Funktion, auf einer Whitelist (`feedback.targets`, `midi_remote`,
  `playback_targets`).
* **Abbildung statt Closure**: `create_app` ist reine Verdrahtung; Abhängigkeiten
  liegen in `web.AppKey`s, Routen in `web/routes/*`. Ein fehlender Dienst
  antwortet über `require(...)` mit demselben 503-JSON wie vorher.
* Große Funktionen werden in Teilschritte zerlegt (`parse_ma2`, `parse_led`,
  `_validate_locked`, `_rollback_locked`, `_dispatch`). Die Reihenfolge der
  Prüfungen und Meldungen bleibt gleich; sie ist durch Golden-Tests festgehalten
  (`tests/test_config_golden.py`, Routen-Tabelle, Daemon-Start-/Shutdown-Reihenfolge).
* Logger-Namen bleiben (`ma2pi`, `ma2pi.client`, `ma2pi.network`, `ma2pi.feedback`).
* **Wächter statt Konvention**: `tests/test_module_structure.py` prüft die
  Importrichtung der Config, die Fassaden-Exporte, höchstens 600 Zeilen je Modul
  (Config-Paket: 400 Zeilen, 80 pro Funktion) und, dass `create_app` nur verdrahtet.
  Ausnahmen stehen mit Begründung in `ALLOWED_LARGE`; eine Ausnahme für ein inzwischen
  kleines Modul lässt den Test rot werden.

Offene Ausnahmen: `midi_input.py`, `mapping.py`, `hid_input.py` (je ein
zusammenhängendes Backend bzw. Engine, auf der Beobachtungsliste) und
`ma2_client/client.py` (eine Sitzungs-Zustandsmaschine, deren Tests den privaten
Zustand prüfen).

### Konsequenzen

* Gut, weil Änderungen an einem Feature eine kleine Datei betreffen.
* Gut, weil kein Aufrufer, keine Konfigurationsdatei und keine API-Antwort sich ändert.
* Gut, weil der Wächter-Test ein Zurückwachsen sichtbar macht.
* Schlecht, weil Patch-Pfade in Tests auf die Verwendungsstelle zeigen müssen
  (`ma2pi.web.routes.network.…` statt `ma2pi.web.…`).
* Schlecht, weil offene Changes ihre Dateipfade nachziehen müssen
  (`device-profile-files`, `encoder-mode-led-ui`).

### Bestätigung

Die komplette Test-Suite lief nach jeder Phase grün; die Golden-Tests wurden vor
dem jeweiligen Umbau geschrieben. `openspec validate` und eine frische
Installation (`python -m ma2pi --help`) gehören zum Abschluss.

## Vor- und Nachteile der Optionen

### Module in Pakete mit unveränderter Fassade zerlegen

* Gut, weil der Importpfad und die Historie erhalten bleiben.
* Schlecht, weil die Fassade gepflegt werden muss.

### Untermodule mit neuen Namen und alle Importe umstellen

* Gut, weil keine Fassade nötig ist.
* Schlecht, weil rund 35 Dateien und der Stapel offener Changes Rauschen bekämen.

### Struktur belassen und nur Funktionen kürzen

* Gut, weil der Diff klein ist.
* Schlecht, weil die Dateien weiter Sammelstellen blieben.

## Weitere Informationen

* Change: `modularize-backend-packages` (Design D1–D10)
* Test: `tests/test_module_structure.py`
