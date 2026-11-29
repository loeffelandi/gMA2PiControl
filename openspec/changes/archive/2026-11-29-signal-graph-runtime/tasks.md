# Tasks

## 1. Vorbereitung

- [x] 1.1 `encoder-mode-led-ui` als überholt kennzeichnen (Hinweis oben in `proposal.md` und `tasks.md` mit Verweis auf diesen Change und `wiring-graph-editor`; dessen Task 7.3 geht in 6.4 hier auf); den Change nicht archivieren. Verifizieren: `openspec list` zeigt ihn weiter, `openspec validate encoder-mode-led-ui` bleibt gültig (die Längenwarnungen bestanden schon vorher).
- [x] 1.2 ADR-0031 „Verdrahtungsgraph als Logikschicht über dem Mapping“ mit `adr new` anlegen (Status `Proposed`), mit ADR-0005, 0006, 0007, 0025, 0028 und 0029 verlinken, Index in `docs/adr/README.md` prüfen.
- [x] 1.3 (umgesetzt als `tests/test_graph_standard.py`: dieselbe Eingabefolge gegen eingebaute Umsetzung und Standard-Graph; die bestehenden Tests blieben unverändert grün) Äquivalenz-Grundlage: die bestehenden Engine-, Client- und LED-Tests für Screen-Modus (inklusive Reconnect), MA + Encoder, Wechsel zwischen Detents, Auflösung per Klick, Fine-/Nipple-/Modus-LED und Cleanup auflisten und so parametrisieren, dass sie später gegen den impliziten Graphen laufen; verifizieren, dass sie vorher unverändert grün sind.

## 2. Modell, Konfiguration und Validierung

- [x] 2.1 Benannte Grenzen in `ma2pi/config/limits.py` (ID-Länge, Takt-Minimum, Eingangszahl von Und/Oder, Zyklus-Anzahl, Schrittgrenze, Wirkungsbremse) und Paket `ma2pi/graph/` mit Modell (`Graph`, `Node`, `Wire`, Signaltypen); `[graphs.*]` und `[graph]` in `parse_config` lesen, serialisieren und defaulten. Test: Round-Trip, `x`/`y` bleiben erhalten und beeinflussen nichts.
- [x] 2.2 Validierung: Knotentyp, Parameter und Bereiche, Portnamen, Porttypen, Pflichteingänge, eine Leitung je Eingang, Schleifenregel, Control-, Hardkey- und Executor-Referenzen, doppelte Status-Signal-Namen, Gerät ohne LED-Protokoll; Fehler mit `graphs.<id>.nodes.<knoten>.<feld>`. Test: Matrix je Regel mit Fehlerpfad; Prüfreihenfolge als Golden.
- [x] 2.3 `check_led_note_owner` auf `(device, note)` mit LED-Knoten, `[led]`-Funktionen und Executor-Feedback als Verwender erweitern. Test: jede Paarung mit Nennung beider Verwender.
- [x] 2.4 Katalog: Kennzeichen `deprecated` im Feldmodell, die drei Bindungsfelder als veraltet führen, Abdeckungstest aktualisieren; verifizieren, dass sie in keinem Formular als Eingabe erscheinen (Vitest im bestehenden Settings-Renderer).

## 3. Laufzeit

- [x] 3.1 `NodeType`-Registry (`ma2pi/graph/nodes/`, ein Modul je Kategorie, je unter 400 Zeilen) mit Art (Quelle, Logik, Zustand, Wirkung, Anzeige), Ports als Funktion der Parameter, Feldbeschreibungen aus dem Konfigurationskatalog und reiner `evaluate`; Ausführungsplan mit Rückführung aus Zustandsknoten. Test: Plan für Graph mit Schleife über Umschalter.
- [x] 3.2 Quellen, Logik und Zustand: `input.control` (held/pressed/released, delta, value), `input.hardkey`, `input.constant`, `input.timer`, Nicht/Und/Oder, Vergleich, Flanke, Umschalter, Zyklus, Verzögerung, Auswahl, Wertetabelle, Skalieren. Test je Knoten: Ereignisfolge → Ausgangsfolge inklusive Reset-vor-Set und Randfällen.
- [x] 3.3 Weiche für `bool` (Bindung vom Drücken bis Loslassen), `pulse`, `delta` und `number` (Selektor im Moment, inaktive number-Ausgänge behalten den Wert). Test: Ebene wechselt bei gehaltener Taste, Encoder auf zwei Ziele, Fader auf zwei Ziele.
- [x] 3.4 Zeitknoten über `graph.tick(now)` in der Encoder-Schleife. Test mit injizierter Uhr: Takt, Verzögerung, Langdruck, `enable = false`, kein Tick während eingefrorener Engine.
- [x] 3.5 Anbindung in `dispatch` (nach Learn, Geräte-Learn und `power.filter`, vor Playback-Router und Mapping), `consume`, eigenes Halte-Register der Laufzeit, Protocol `GraphSinks`; Importgraph prüfen (`tests/test_module_structure.py`). Test: Mitlesen ändert nichts, `consume` ohne Verdrahtung löst nichts aus, Shutdown-Kombination und Learn unverändert mit übernommenem MA.
- [x] 3.6 Tasten-Register der Engine um Besitzer erweitern (`acquire(owner, keyname)`, `release_owner`, Hold-Upgrade je Besitzer), ohne das bestehende Verhalten zu ändern. Test: alle bestehenden Engine-Tests grün; Graph und Mapping halten dieselbe Konsolen-Taste (ein Press, ein Release).
- [x] 3.7 Wirkungsausgänge: `ma.hardkey`, `ma.command`, `ma.screen_shortcut`, `encoder.target`, `encoder.press`, `encoder.cycle_resolution`, `playback.button`, `playback.fader`, `mapping.default` (Rest von `dispatch` mit Originalereignis). Test: Encoder-Bündelung und Rate, Klick bleibt am Ziel, Playback mit gleicher Transportwahl wie Mapping, Standard-Belegung entspricht dem Mapping inklusive Playback-Ziel.
- [x] 3.8 Kein Replay und Wirkungsbremse: Wirkungsausgänge nach Start und Tausch unscharf; Token-Bucket 10/s je Wirkungsausgang mit Zählung und gedrosselter Warnung; Releases ausgenommen. Test: Taste beim Tausch gehalten, Konstante `true` am Hardkey beim Start, Takt 20 ms an MA-Befehl, Release an der Grenze.
- [x] 3.9 Anzeigeausgänge: `led.set` über `feedback/encoders.py` mit Zustands-Cache je `(device, note)`, Palettenfarbe oder Rohwert, Stufe oder Rohhelligkeit; `status.signal`, `debug.log`, `meta.note`. Test: gleicher Wert ohne Frame, `midicraft-v2` und `asl-mk2`, Gerät fehlt und erscheint wieder, doppelter Signalname, Log-Eintrag.
- [x] 3.10 Verlust und Freigabe: Geräteverlust, Verbindungsverlust (lokal, ohne Frames), Learn-Start setzen `held` ohne `released`; Zustandsknoten bleiben; `release_all` bei Tausch, Abschalten, Shutdown. Test je Auslöser, inklusive „Umschalter schaltet beim Steckerziehen nicht um“.
- [x] 3.11 Fehlerisolierung und Schrittgrenze. Test: absichtlich werfender Knoten legt nur seinen Graphen still, Ausgänge frei, Status `fault`, Mapping läuft weiter.
- [x] 3.12 Tausch im Betrieb im Apply-Pfad (Einfrieren, Freigabe, Plan, Zustandsübernahme, Halte-Register übertragen, unscharf schalten, Anzeigen aktualisieren). Test: unveränderter Umschalter behält Zustand, geänderter Initialwert gilt neu, LED zeigt nach dem Tausch sofort den Zustand.

## 4. Executor-Zustand

- [x] 4.1 Abfrageziele aus aktiven Graphen beim Executor-Feedback anmelden (Vereinigung mit LED-Zielen, unabhängig von `feedback.enabled`, aktuelle Master-Page wie beim Feedback); Änderungen von läuft/Fader/Farbe als Graph-Ereignis. Test: Start eines Executors, `feedback.enabled = false` ohne LED-Ausgabe des Feedbacks, unbelegter Executor, Verbindungsverlust (`valid` falsch).
- [x] 4.2 Rückmeldeschleife als Integrationstest: Playback-Taste startet Executor, `running` speist LED und Weiche; LED folgt der Rückmeldung der onPC, nicht dem Tastendruck.

## 5. Standard-Szenarien, API und Status

- [x] 5.1 `compile_standard(config)` für Screen-Modus (Toggle-Tasten inklusive Bank-Ebenen, momentaner Modifier, `screen_encoders`), Auflösung (`encoder_resolution`, Klick-Pfad) und die drei ASL-LEDs aus den bisherigen Feldern und den veralteten Bindungen; `[graph] standard_scenarios`. Test: kompilierter Graph der Standardkonfiguration als Golden.
- [x] 5.2 Äquivalenz: die in 1.3 parametrisierten Tests laufen mit implizitem Graphen unverändert grün; Eckfälle, die der Graph nicht exakt nachbildet, einzeln hier dokumentieren und in der Engine belassen.
  - Dokumentiert: (a) Eine Bank-Ebene, die eine Toggle-Taste mit etwas anderem überschreibt, bildet der Graph nicht ab (ein Graph kennt die Bank des Ereignisses nicht als Signal); `standard_notes()` meldet sie, `/api/graph/standard` zeigt die Hinweise. (b) Auflösung per Klick (`encoder_press`, Cycle-Modifier) und Executor-Tasten bleiben im Mapping und lesen bei `standard_scenarios = "off"` den Modus aus dem Signal `screen_encoder_active`. (c) Der Graph schreibt LEDs nur bei Änderung; die eingebaute Umsetzung schreibt bei jedem Ereignis, das Ergebnis am Gerät ist gleich.
- [ ] 5.3 (zurückgestellt: die eingebaute Umsetzung bleibt die native Fassung der Standard-Szenarien, sie ruht bei `standard_scenarios = "off"`; das Entfernen der Hooks ist ein reiner Umbau und braucht erst die Hardware-Abnahme 6.4) Feste Hooks entfernen: `SCREEN_ENCODER_MODIFIER`, `screen_modifier_hook`, `_install_modifier_hooks`, Moduslogik im `Ma2Client`, `set_fine`/`set_nipple`-Pfad. Verifizieren: `pytest -q` inklusive Daemon-Reihenfolge-Tests grün.
- [x] 5.4 Status: `status.signals`, Aliasfelder `screen_mode`, `screen_modifier_held`, `screen_encoder_active`, `status.graphs[id]`. Test: Momentan-Press/Release, Verbindungsverlust, Konfig-Tausch, kein Graph veröffentlicht den Modus.
- [x] 5.5 `GET /api/graph/nodes`, `GET /api/graph/standard`, `POST /api/graph/watch` (Lease 10 s, PIN, Header-Pflicht), `GET /api/graph/state`, Bus-Meldung `graph_signals` (nur Änderungen, höchstens 10/s). Test: Antwortformen, Registry = Katalog = Laufzeit, keine Geheimnisse, Watch ohne PIN abgelehnt, Drosselung bei 100 Schritten/s, Lease läuft ab; Route-Golden `tests/golden/web_routes.txt` mit `UPDATE_GOLDEN=1` ergänzen und Diff prüfen.
- [x] 5.6 Übernahme per Patch: Graph aus `/api/graph/standard` unter neuer ID plus `standard_scenarios = "off"`. Test: gleiche Wirkungsfolge vor und nach dem Speichern; ohne Abschalten Ablehnung mit doppelten LED-Noten und Status-Signalen.
- [x] 5.7 Einfache Abschnitte im Geräte- und Mapping-Tab: bei `standard_scenarios = "off"` Hinweis „durch Graph ersetzt“ und wirkungslose Felder nicht editierbar; veraltete Bindungsfelder ausgeblendet. Vitest für beide Zustände.
- [x] 5.8 `docs/api.md` (Knotenkatalog, Graph-Konfiguration, Standard, Watch/State, Status-Felder) und README-Abschnitt „Verdrahtung per TOML“ mit dem Beispiel „Zweitbelegung per Ebenen-Taste“; verifizieren, dass das Beispiel gegen die Validierung gültig ist (Test liest es aus der Doku).

## 6. Integration und Abnahme

- [x] 6.1 Vollständige Suite: `pytest -q`, in `web/` `npm run check`, `npm run test`, `npm run check:offline`, `npm run build`; `tests/test_module_structure.py` grün; `openspec validate signal-graph-runtime --strict` fehlerfrei.
- [x] 6.2 (Pi 4: 100 Knoten, alle 20 Ketten reagieren 501 µs, unbeteiligtes Ereignis 7,4 µs, Encoder-Schritt 27 µs; Entwicklungsrechner 71 µs / 1,1 µs / 3 µs; Protokoll `docs/hardware-smoke-2026-11-29c.log`) Leistungsmessung auf dem Pi: Auswertung je Ereignis bei 100 Knoten und Encoder-Dauerlast; Ziel unter 1 ms je Ereignis, keine höhere Encoder-Latenz als vorher; Ergebnis im Change festhalten.
- [x] 6.3 Deploy auf den Pi mit `web/dist`.
- [x] 6.4 (Protokoll `docs/hardware-smoke-2026-11-29c.log`) Hardware-Smoke-Test: Standard-Szenarien unverändert (Screen-Toggle, Reconnect behält Modus, MA + Encoder, Fine-/Nipple-/Modus-LED); Übernahme per Patch ohne Verhaltensänderung; TOML-Graph „Zweitbelegung per Ebenen-Taste“ mit Wechsel bei gehaltener Taste; Executor-Rückmeldung auf eine LED; Speichern ohne Dienstneustart. Ergebnis dokumentieren (löst `encoder-mode-led-ui` 7.3 ab).

## Workflow follow-up

- Nach bestandener Abnahme archivieren; danach `encoder-mode-led-ui` mit `openspec archive encoder-mode-led-ui --skip-specs` archivieren.
- Erst danach `wiring-graph-editor` (Teil B) umsetzen.
