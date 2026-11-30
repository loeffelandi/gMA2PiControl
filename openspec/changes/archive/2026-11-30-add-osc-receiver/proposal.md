# Proposal

## Why

Show-Steuerung aus QLab und von Medienservern kommt oft als OSC. Der Pi spricht
die grandMA2 bereits über Web Remote und RTP-MIDI an, kann OSC aber weder
empfangen noch in MSC oder Befehlszeilen umsetzen. Ein konfigurierbarer
OSC-Empfänger schließt diese Lücke, ohne Tastatur, MIDI oder den Graphen zu
ersetzen.

## What Changes

- **Neuer UDP-OSC-Empfänger** im Daemon: lauscht auf konfigurierbarem Port
  (Default 8000), parst OSC 1.0 inklusive Bundles, ohne neue Abhängigkeit.
- **Frei mappbare Zuordnungen** (`[[osc.routes]]`): erstes passendes Muster
  gewinnt; Platzhalter aus Pfad und Argumenten; Ziel je Zeile wählbar.
- **MSC-Modus:** Ethernet-MSC als UDP-Unicast an die onPC (grandMA2-Umschlag
  `GMA\0MSC\0` plus SysEx), Port 6000–6100, nie Broadcast. Die onPC gibt MSC
  in der Session an die Konsole weiter.
- **Web-Remote-Modus:** Zuordnungen mit Ziel `command` gehen als Befehlszeile
  über die bestehende `Ma2Client`-Send-Queue. Freie Befehle nur bei
  `allow_commands = true`.
- **Vorlagen** in der Oberfläche: QLab, allgemeines Cue-Nummern-Schema und eine
  Befehlszeilen-Vorlage; danach editierbare Zeilen.
- **Abschnitt `[osc]`** in der Konfiguration, Standard aus; Port-/Bind-Wechsel
  ohne Dienstneustart; Dry-Run ohne Senden; Aktivität unter Quelle `osc`.
- **Oberfläche:** eigener Tab „OSC“ (Schalter, MSC-Ziel, Liste, Vorlagen),
  nicht im Einstellungskatalog.
- **BREAKING:** keine. Ohne `[osc]` bleibt alles aus und unverändert.
- **Nicht enthalten:** RTP-MIDI-MSC, Broadcast, OSC als Graph-Eingang,
  Rückkanal von der onPC, erfundene Medienserver-Wörterbücher, neue
  Python-Abhängigkeit.

## Capabilities

### New Capabilities

- `osc-receiver`: OSC empfangen, zuordnen und als Ethernet-MSC oder
  Web-Remote-Befehlszeile an die grandMA2 senden; Vorlagen, Dry-Run und
  Aktivitätslog.

### Modified Capabilities

- `runtime-config`: Abschnitt `[osc]` (Lauschen, MSC-Ziel, Zuordnungen,
  `allow_commands`), Hot-Reload von Empfänger und Hilfsdienst.
- `config-ui`: OSC-Tab mit Schalter, Ziel, Liste und Vorlagen.

## Impact

- **Backend:** neuer Empfänger und reiner Paket-/Parser-Code ohne Socket;
  Sektion im Config-Parser; Einbindung in Daemon-Start, Shutdown und Apply;
  Aktivität `osc`.
- **Frontend:** Erweiterung der MA2-Seite; deutsche Texte und englische
  Übersetzung.
- **Doku:** Abschnitt in `docs/configuration.md`; Delta-Spec wird beim
  Archivieren zur Main-Spec `osc-receiver`.
- **Abhängigkeiten:** keine neuen Python-Pakete.
- **Tests:** Gold-Pakete aus dem MA-Handbuch, Zuordnung, Daemon-Reihenfolge,
  Konfigurationsparser; UI-Abnahme im Browser für Vorlagen und Speichern.
