# 0032. Software-Bänke statt Gerätebänke

* Datum: 2026-11-29
* Entscheider: Andreas
* Konsultiert: –
* Informiert: –

## Status

Proposed

Ersetzt die Konsequenz aus [22. Geraete-Baenke als MIDI-Kanaele und Bank-Offset](0022-geraete-baenke-als-midi-kanaele-und-bank-offset.md),
dass eine „aktive Bank“ nicht angezeigt werden kann.

Related to [21. Executor-Feedback über Playback-Polling und MIDI-Duplex-Ausgabe](0021-executor-feedback-ueber-playback-polling-und-midi-duplex-ausgabe.md)

Related to [31. Verdrahtungsgraph als Logikschicht über dem Mapping](0031-verdrahtungsgraph-als-logikschicht-ueber-dem-mapping.md)

## Kontext und Problemstellung

MIDICRAFT-Controller wechseln Bank ohne Ereignis und akzeptieren LED-Noten nur
der angezeigten Bank. ma2pi führte deshalb LEDs aller Bänke und frischte sie
periodisch auf (`refresh_interval_ms`). Das Auffrischen verzögert echte
LED-Änderungen. Gleichzeitig kennt ma2pi die angezeigte Bank nicht.

Gewollt: Die Bank in der Software halten und per Modifier + Taste (zuerst MA + U1–U4, später Nipple + Spaltentasten)
umschalten, ohne die Hardware-Bänke zu nutzen. Bankunterstützung in Profil und
Mapping bleibt; das Auffrischen entfällt.

## Entscheidungstreiber

* LED-Feedback muss dem Executor ohne Auffrisch-Verzug folgen.
* Die aktive Bank muss anzeigbar sein (Web, Graph, kurze LED-Bestätigung).
* Umschaltung muss als Layout belegbar sein (welche Taste schaltet welches
  Gerät auf welche Bank).
* Bestehende Profile ohne Software-Bänke bleiben gültig.

## Betrachtete Optionen

* Weiter alle Bänke führen und Auffrischen priorisieren (Change
  `prioritize-live-led-output`).
* Aktive Bank aus Eingaben am Gerät ableiten (Kanal/Note).
* Software-Bänke: Gerät bleibt auf einer Hardware-Bank, ma2pi hält active/shown.
  Umschalten entweder über einen eigenen Filter vor dem Graph oder als
  Graph-Anwendung.

## Entscheidung

Gewählt: **Software-Bänke je Gerät** (`software_banks = true`). Das Gerät bleibt
auf `hardware_bank` (Default Bank 1). ma2pi hält `active` (Mapping-Ebene) und
`shown` (Kanal und Noten am Gerät), versieht Eingaben auf dem Kanal von `shown`
mit `active` und führt LEDs nur für die aktive Bank auf dem Kanal von `shown`.
Ein Ereignis mit bekannter Note auf dem Kanal einer anderen Bank setzt `shown`
und `active` (Hardware-Erkennung).

Umgeschaltet wird **im Verdrahtungsgraphen** (ADR 0031): Ausgangsknoten
„Bank wählen“, Eingangsknoten „Bank“. Die einfache Belegung
`[mapping.bank_select]` (Modifier + Control → Gerät/Bank) wird wie der
Screen-Modus in den impliziten Standard-Graphen übersetzt; eigene Layouts
entstehen im Verdrahtungs-Editor. Beim Wechsel auf eine Bank mit MA-Page geht
`Page <n>` sofort hinaus. Periodisches Auffrischen entfällt;
`refresh_interval_ms` wird nur noch als veraltet gelesen. Nach jedem Wechsel
leuchtet kurz Spalte n der LED-fähigen Reihen als Bank-Anzeige.

Nachtrag (Change `bank-select-on-device`): Am ENC selbst wird mit der
Nipple-Taste (`asl_button_3`, jetzt ein Modifier mit `hardkey = "NIPPLE"`) als
Modifier umgeschaltet: Nipple halten, Taste der Reihen 1–3 in Spalte n drücken
wählt Bank n; U1–U4 bleiben. Der Ausgangsknoten „Bank-Anzeige halten“
(`bank.indicator`) zeigt die aktive Spalte, solange der Modifier gehalten wird;
das kurze Aufleuchten bleibt für Wechsel ohne gehaltenen Modifier.

ADR 0022 bleibt für Kanal/Note, Offset und Mapping-Ebenen gültig; die Aussage,
eine aktive Bank könne nicht angezeigt werden, gilt für Geräte mit
Software-Bänken nicht mehr.

### Konsequenzen

* Gut, weil LEDs ohne Auffrischen dem Executor folgen und die Bank bekannt ist.
* Gut, weil die Umschaltung als Mapping-Layout konfigurierbar ist.
* Schlecht, weil der Bediener das Gerät physisch auf der Hardware-Bank lassen
  muss; ein stiller Hardware-Wechsel wird erst mit der nächsten bekannten Note
  erkannt.
* Schlecht, weil Geräte ohne Software-Bänke nach Entfernen des Auffrischens
  nach einem Hardware-Bankwechsel verzögert falsche Farben zeigen können.

## Vor- und Nachteile der Optionen

### Option A: Auffrischen priorisieren

* Gut, weil kein Bedienkonzept ändert.
* Schlecht, weil der Verzug bei Dauerlast bleibt und die Bank unbekannt bleibt.

### Option B: Bank nur aus Eingaben ableiten

* Gut, weil keine neuen Tasten nötig wären.
* Schlecht, weil ohne Ereignis nach dem Wechsel die Bank unbekannt bleibt – genau
  das LED-Problem.

### Option C: Software-Bänke

* Gut, weil Zustand und Anzeige deterministisch sind.
* Gut, weil die Umschaltung als Graph im Editor sichtbar und änderbar ist und
  keine zweite Chord-Logik neben der Weiche entsteht.
* Schlecht, weil die physische Bank des Geräts diszipliniert bleiben muss.
* Ein eigener Filter vor dem Graph wurde verworfen: er dupliziert die Weiche
  und bricht, wenn ein Graph den Modifier übernimmt.

## Weitere Informationen

* Change: `software-device-banks`
* Verwandt: Change `prioritize-live-led-output` (Terminal-Log-Filter bleibt;
  Auffrisch-Vorrang entfällt mit diesem Change)
