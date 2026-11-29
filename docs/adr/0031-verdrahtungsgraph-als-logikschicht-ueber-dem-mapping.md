# 0031. Verdrahtungsgraph als Logikschicht über dem Mapping

* Datum: 2026-11-29
* Entscheider: Andreas
* Konsultiert: –
* Informiert: –

## Status

Proposed

Ergänzt [25. Gemeinsames Zuweisungsmodell für Mapping- und Geräte-Tab](0025-gemeinsames-zuweisungsmodell-fuer-mapping-und-geraete-tab.md)

Related to [5. Rate-Limiting gegen onPC-Lockup](0005-rate-limiting-gegen-onpc-lockup.md)

Related to [6. Konfigurationsschema in TOML](0006-konfigurationsschema-in-toml.md)

Related to [7. Hardkey-Transport und Press-Release-Sicherheit](0007-hardkey-transport-und-press-release-sicherheit.md)

Related to [28. Modulstruktur: Pakete mit stabiler Fassade](0028-modulstruktur-pakete-mit-stabiler-fassade.md)

Related to [29. Kataloggetriebene Konfigurationsoberfläche](0029-kataloggetriebene-konfigurationsoberflaeche.md)

## Kontext und Problemstellung

Screen-Modus, momentaner Modifier, Auflösungswechsel sowie Fine-, Nipple- und
Modus-LED sind im Code fest verdrahtet (`SCREEN_ENCODER_MODIFIER`, Modusschalter
im `Ma2Client`, LED-Hooks im Daemon). Jede neue Idee dieser Art – Zweitbelegung,
Ebenen, Rückmeldung der MA auf eine LED – erfordert Python-Änderungen an
mehreren Stellen. Gewollt ist ein Baukasten, in dem solche Funktionen
verdrahtet statt programmiert werden.

## Entscheidungstreiber

* Neue Funktionen dieser Art sollen ohne Code-Änderung baubar sein.
* Eingabesicherheit (ADR-0005, ADR-0007) darf nicht leiden: keine hängenden
  Tasten, kein Replay, keine Befehlsfluten.
* Bestehende Konfigurationen verhalten sich unverändert.
* Einfache Zuweisungen bleiben im Mapping (ADR-0025).

## Betrachtete Optionen

* Datenflussgraph mit typisierten Ports als Logikschicht vor dem Mapping
* Regelliste („wenn X, dann Y“)
* Skript je Taste (Lua/Python)
* Externer Dienst (Node-RED)

## Entscheidung

Gewählt: **Datenflussgraph als Logikschicht vor dem Mapping.**

* Signaltypen `bool`, `pulse`, `delta`, `number`; keine stille Umwandlung.
* Auswertung rein und ereignisgetrieben: `(Zustand, Ereignis) → (Zustand,
  Wirkungen)`; Wirkungen gehen erst danach an die gesicherten Pfade.
  Schleifen nur über Zustandsknoten.
* Der Graph hängt in `dispatch` (nach Learn und Shutdown-Filter, vor
  Playback-Router und Mapping). Eingänge lesen mit; `consume` übernimmt ein
  Control, „Standard-Belegung“ gibt es an Playback und Mapping zurück.
* Wirkungsausgänge nutzen die vorhandenen Pfade (Tasten-Register mit Besitzern,
  Encoder-Akkumulation, Playback-Router, LED-Protokolle); nach Start und
  Tausch sind sie unscharf (kein Replay) und je Ausgang auf 10/s begrenzt.
* Graphen sind Konfiguration (`[graphs.<id>]`, Leitungen als Tabelle
  „Eingang → Quelle“); die bisherigen Szenarien laufen als impliziter Graph
  `standard`.

### Konsequenzen

* Gut, weil neue Funktionen ohne Python-Änderung entstehen und die Laufzeit
  ohne Hardware testbar ist.
* Gut, weil Mapping, AssignmentDialog und Parität der Tabs unverändert bleiben.
* Schlecht, weil der Eingabepfad um eine Stufe wächst; Äquivalenztests und
  Fehlerisolierung fangen das ab.
* Schlecht, weil ältere Parser `[graphs]` ablehnen (Rollback braucht Backup).

### Bestätigung

Bestätigt, wenn die Äquivalenztests der Standard-Szenarien grün sind und der
Hardware-Smoke-Test (`signal-graph-runtime`, Task 6.4) bestanden ist.

## Vor- und Nachteile der Optionen

### Regelliste

* Gut, weil einfach.
* Schlecht, weil keine Rückkopplung und keine geteilten Zustände.

### Skript je Taste

* Gut, weil beliebig mächtig.
* Schlecht, weil nicht visuell und riskant im Eingabepfad.

### Externer Dienst

* Gut, weil fertig.
* Schlecht, weil zweiter Dienst auf dem Pi mit eigenem Update- und Sicherheitspfad.

## Weitere Informationen

* OpenSpec-Changes `signal-graph-runtime` und `wiring-graph-editor`.
