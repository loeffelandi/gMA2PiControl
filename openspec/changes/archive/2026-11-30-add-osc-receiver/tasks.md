# Tasks

## 1. Konfiguration `[osc]`

- [x] 1.1 `OscSettings` / Route-Modell und Parser (enabled, bind, port, allow_commands, msc.host/port, routes): Defaults, Port 6000–6100, unbekannte Schlüssel ablehnen. Test: Defaults ohne `[osc]`, ungültiger MSC-Port, unbekanntes Kommando, leere Routen mit enabled gültig.
- [x] 1.2 `AppConfig` und Loader um `osc` erweitern; Sektion in der bekannten-Schlüssel-Liste. Test: `--check-config` mit und ohne `[osc]`.
- [x] 1.3 Vorlagen-Daten (QLab, Cue-Nummer, Befehlszeile) als reine Funktionen, die Page/Executor in `[[osc.routes]]` schreiben. Test: angewandte QLab-Vorlage enthält start/stop/pause/resume/panic und Workspace-Varianten; keine Pixera-/disguise-/Resolume-Vorlage.

## 2. OSC-Parser und MSC-Paketbau

- [x] 2.1 OSC-1.0-Parser ohne Socket: Adresse, Typ-Tags, Argumente, Bundles. Test: Einzelmessage, Bundle in Reihenfolge, kaputtes Paket wirft kontrolliert.
- [x] 2.2 Muster-Match mit `{name}` und `*`, Einsetzen von `{name}` und `$n` in Zielwerten. Test: `/cue/{cue}/start` → Cue `21.5`; `/workspace/*/cue/{cue}/start`; `$1` aus Argument.
- [x] 2.3 Ethernet-MSC-Paketbau (Header, Länge LE, SysEx, Exec.Page, drei Nachkommastellen) für Go/Stop/Resume/Timed Go/Set/Fire/Go Off. Test: Goldpakete Cue 35, Makro 1; SysEx-Daten Cue 37.2 Exec 5 Page 1; Cue `21.5` → `21.500`.

## 3. Empfänger und Daemon

- [x] 3.1 UDP-Empfänger: binden, Stoß begrenzen, erste passende Route, MSC-Unicast (nie Broadcast, Host-Default `[ma2].host`) und `client.command` nur bei `allow_commands`. Test: Unicast-Ziel; Command mit Schalter aus sendet nicht; MSC ohne Schalter sendet; Dry-Run loggt ohne Senden.
- [x] 3.2 Einbindung in `daemon.py`: Start, `set_config`-Hook, Shutdown vor Client, Task in `watched()`. Test: `tests/test_daemon_order.py` enthält Start/Close; Apply schaltet enabled und Port ohne Neustart.
- [x] 3.3 Aktivitätslog mit Quelle `osc`. Test: Treffer erscheint mit Adresse und Zielweg.

## 4. Oberfläche

- [x] 4.1 OSC-Block auf `Ma2Page.svelte`: enabled, Port, MSC-Host/Port, allow_commands, Routenliste, Vorlagen mit Page/Executor-Abfrage; Speichern über Config-API. Test: Browser – Vorlage anwenden, Zeile ändern, speichern, neu laden; Katalog der Einstellungsseite ohne `osc.*`.
- [x] 4.2 Deutsche Texte und englische Einträge in `messages.ts` / Locale. Test: Locale-Check bzw. vorhandene i18n-Tests grün.

## 5. Dokumentation und Integration

- [x] 5.1 Abschnitt `[osc]` in `docs/configuration.md` (Defaults, MSC-onPC-Hinweis, Beispiel-Route, Vorlagen). Verifizieren: dokumentierte Defaults stimmen mit Spec überein.
- [x] 5.2 Suite: `pytest -q` für neue Tests; bei Web-Änderungen in `web/` `npm run check`, `npm run test`, `npm run check:offline`, `npm run build`; `openspec validate add-osc-receiver --strict`.

## Workflow follow-up

- Nach Umsetzung und Abnahme archivieren; Delta-Spec nach `openspec/specs/osc-receiver/spec.md` und die Deltas in `runtime-config` / `config-ui` syncen.
