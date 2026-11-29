# Ideen

Karten mit Status parked / doing / done / dropped. Neue Karten unten anhängen.
Skills: /idee (anlegen), /ideen (auflisten), /idee-parked, /idee-doing, /idee-done, /idee-dropped (Status ändern).

## I-001 Feste Standard-Hooks entfernen (Standard-Szenarien nur noch als Graph)
- Status: parked
- Angelegt: 2026-11-29
- Tags: graph, refactoring, standard-szenarien
- Kontext: Task 5.3 aus `signal-graph-runtime` wurde bewusst zurückgestellt. Die Standard-Szenarien (Screen-Modus per ASL-Taste, momentaner Modifier, Modus-/Fine-/Nipple-LED) gibt es heute doppelt: fest eingebaut (`screen_modifier_hook` in `mapping.py`, `_install_modifier_hooks` und `SCREEN_ENCODER_MODIFIER` im Daemon, Moduslogik und `set_fine`/`set_nipple`-Pfad im `Ma2Client`) und als kompilierter Graph (`compile_standard`). Bei `standard_scenarios = "on"` läuft die feste Umsetzung, bei `"off"` ruht sie und ein übernommener Graph arbeitet. Beide Wege sind am 2026-11-29 auf dem Pi bestätigt (`docs/hardware-smoke-2026-11-29c.log`).
- Idee: Die feste Umsetzung löschen, sodass die Standard-Szenarien nur noch als normaler Graph existieren. Das bringt kein neues Verhalten, nur weniger doppelten Code.
- Nächster Schritt: Eckfälle klären, die der Graph nicht exakt nachbildet, und `pytest -q` samt Daemon-Reihenfolge-Tests als Sicherheitsnetz laufen lassen.
- Offen: Bank-Ebene, die eine Toggle-Taste überschreibt (der Graph kennt die Bank des Ereignisses nicht als Signal); Klick-/Auflösungspfade und Executor-Tasten liegen weiter im Mapping und lesen den Modus aus dem Signal `screen_encoder_active`. Nach dem Umbau braucht es eine erneute Hardware-Abnahme der Standard-Szenarien.
