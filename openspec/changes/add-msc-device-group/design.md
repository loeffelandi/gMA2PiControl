# Design

## Context

Siehe proposal.md. `build_sysex` schreibt die Device-ID fest als `7F`. `parse_ethernet` prüft den SysEx-Rahmen und liest die Device-ID nicht. `packet_for` ist der einzige Bauweg für Protokollzeilen und freie MSC-Zeilen. `OscReceiver.set_config` und `OscOutput.set_config` tauschen die Konfiguration; das nächste Paket sieht sie, ohne den Socket neu zu binden.

## Goals / Non-Goals

**Goals:**

- Eine Device-ID-Rechnung für Senden und Filtern, an die Konsole und den MSC-Standard gebunden.
- Defaults, die heutige Pakete mit `7F` unverändert lassen.
- Dieselben Grenzen in Konfiguration, API und OSC-Seite.

**Non-Goals:**

- Command Format bleibt `7F`. Kein MIDI-Kanal, kein zweites UDP-Ziel, kein Broadcast für MSC zur Konsole.
- Der Einstellungskatalog bleibt ohne `osc.*`.

## Decisions

1. **Ein Byte, drei Bedeutungen.** `all` ist `0x7F`. `device` `n` ist `n` (`0x00`–`0x6F`). `group` `n` ist `0x6F + n`, also Group 1 = `0x70` und Group 15 = `0x7E`. Dieselbe Funktion baut das Byte und prüft es. Alternative wäre, die ID als Rohbyte zu speichern. Die Konsole zeigt Device und Group getrennt, also bleiben es zwei Zahlen plus `send`.

2. **`send` nur auf dem Weg zur Konsole.** `osc.msc.send` wählt, welches der drei Bytes `packet_for` schreibt. `osc.out` hat kein `send`: der Pi nimmt All, sein Device und seine Group gleichzeitig an, wie MSC In an der Konsole. Alternative wäre ein eigener Filtermodus `all`. Der würde das Trennen wieder ausschalten und widerspricht der Konsole. `osc.out.mode` bleibt `cue`, `exec_page` oder `addresses`. Dieser Change setzt `mode` nicht zurück.

3. **Filtern nach dem Parsen.** `parse_ethernet` bleibt für kaputte Pakete und für Set, Timed Go und Fire zuständig und liefert die Device-ID am Ereignis mit. `OscOutput` verwirft danach eine fremde ID, bevor OSC entsteht. So bleibt „kaputt“ von „fremde Adresse“ in den Tests unterscheidbar.

4. **Defaults ohne Schlüssel.** Fehlende Schlüssel sind `send = all`, `device = 0`, `group = 1`. Bestehende Dateien bleiben gültig. `all` schreibt weiter `7F`. Der Ausgang nimmt `7F`, Device 0 und Group 1 an und verwirft jede andere ID.

5. **Oberfläche an den vorhandenen MSC-Falten.** Eingang: Auswahl Alle / Device / Group, dazu beide Zahlen. Ausgang: nur die beiden Zahlen. Die Erklärung sitzt im bestehenden Fragezeichen-Hinweis, nicht als neuer Absatz. Deutsche Schlüssel, englische Übersetzung in `messages.ts`.

## Risks / Trade-offs

- [Fremde Device-ID wird still verworfen] → Der Hinweis auf der OSC-Seite sagt das. All (`7F`) bleibt angenommen, der bisher dokumentierte Weg der Konsole.
- [Gespeicherte neue Schlüssel und ein Rollback auf eine ältere Version] → Die ältere Validierung lehnt unbekannte Schlüssel ab. Vor einem Rollback die drei Schlüssel aus `[osc.msc]` und `device`/`group` aus `[osc.out]` nehmen, oder nicht zurückrollen, nachdem gespeichert wurde. Ohne Speichern ändert die Datei sich nicht.
- [Device 0 und Group 1 sind echte Adressen] → Ein Paket an Device 0 trifft den Ausgang auch mit Defaults. Nur IDs außerhalb von All, Device 0 und Group 1 fallen weg.

## Migration Plan

Keine Datei wird umgeschrieben. Der erste Apply, der die Felder speichert, ergänzt sie. Zurücknehmen heißt die Schlüssel entfernen oder auf dem neuen Stand bleiben. Kein Dienstneustart über das gewöhnliche Apply hinaus.
