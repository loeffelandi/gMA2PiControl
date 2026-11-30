# Design

## Context

Siehe `proposal.md` – Why. Der Daemon steuert die onPC bereits über die
Web-Remote-Sitzung (`Ma2Client`, ADR-0001/0016) und Executor-Tasten über
RTP-MIDI (ADR-0024). MSC über Ethernet ist ein eigener UDP-Pfad mit dem
grandMA2-Umschlag aus dem Handbuch; er ist weder RTP-MIDI noch Web Remote.

Randbedingungen: keine neuen Python-Abhängigkeiten (Pi ohne verlässliches Netz),
Hot-Reload wie bei `[mcp]` und `[led]`, Modulgrenze 600 Zeilen, Dry-Run ohne
Netzwerk-Senden, Oberfläche deutsch mit englischer Übersetzung.

## Goals / Non-Goals

**Goals:**

- OSC 1.0 empfangen und in MSC-Unicast oder Web-Remote-Befehlszeile umsetzen.
- Freie Zuordnungsliste mit Vorlagen; Standard aus.
- Reiner Paketbau und Parser ohne Socket, damit Handbuch-Beispiele als Tests
  festliegen.
- Empfänger als Hilfsdienst im Daemon mit sauberem Start/Shutdown und Apply.

**Non-Goals:**

- OSC als Graph-Quelle oder Geräte-Backend.
- MSC-Empfang vom onPC (Rückkanal).
- Broadcast, RTP-MIDI-MSC, offizielle OSC-Bibliothek.
- Fertige Vorlagen für Pixera, disguise oder Resolume.

## Decisions

### 1. Eigener Empfänger, kein Graph-Eingang

Gewählt: Hintergrunddienst parallel zu HID/MIDI, der direkt MSC oder
`client.command` auslöst.

Alternative: OSC als `InputEvent`-Quelle im Mapping/Graph.

Begründung: Cue-Go und Makros sind Show-Steuerung, keine Tastenbelegung. Der
Graph bleibt unberührt; Zuordnungen bleiben eine flache Liste.

### 2. OSC selbst parsen

Gewählt: schlanker OSC-1.0-Parser (Adresse, Typ-Tags, Argumente, Bundles) in
reinem Python.

Alternative: `python-osc` oder vergleichbares Paket.

Begründung: Deploy zieht Abhängigkeiten mit; der Pi hat oft kein Netz. Die
benötigte Teilmenge ist klein und testbar.

### 3. MSC als Ethernet-Unicast, nicht RTP-MIDI

Gewählt: UDP an `osc.msc.host` (Default `[ma2].host`) Port 6000–6100 mit Header
`GMA\0MSC\0` + Länge LE + SysEx. Device `7F`, Format `7F`, Exec.Page.

Alternative: SysEx über die bestehende AppleMIDI-Sitzung; oder Broadcast.

Begründung: Die onPC erwartet genau dieses Ethernet-Format und reicht MSC in
der Session an die Konsole weiter. Broadcast trifft unkontrolliert mehrere
Stationen. RTP-MIDI ist ein anderer Transport und bereits für Remotes belegt.

### 4. Web-Remote-Befehle über die bestehende Queue

Gewählt: `via = "command"` ruft `Ma2Client.command` auf; Rate-Limit und Dry-Run
bleiben beim Client. `allow_commands` sperrt nur diesen Weg.

Alternative: eigene Telnet-Sitzung; oder immer erlauben.

Begründung: ADR-0001/Send-Queue schützen die onPC. Freie Strings sind bewusst
enger als feste MSC-Verben.

### 5. Konfiguration und Oberfläche

Gewählt: `[osc]` im Parser (unbekannte Schlüssel abgelehnt), eigener Tab
„OSC“ in der Kopfzeile, nicht im Feldkatalog. `msc.enabled` schaltet MSC. Die OSC-Befehle sind eine Auswahl (QLab,
Cue-Nummer oder beides), keine zwei Checkboxen. `msc.mode` ist `cue` oder
`exec_page`. Befehlszeilen bleiben Zeilen.

Alternative: Block auf der MA2-Seite; Katalogfelder unter Einstellungen.

Begründung: OSC ist Show-Eingang neben der Verbindung, braucht aber eigene
Fläche für Routen und Vorlagen. Speichern über die bestehende Config-API.

### 6. Lebenszyklus

Gewählt: Start nach Client in `start_tasks`, Close vor Client-Shutdown, Apply
über `store.add_activate_hook`, Task in `watched()` und `test_daemon_order`.

Alternative: eigener Thread oder systemd-Socket.

Begründung: gleiches Muster wie MIDI-Remote und Feedback; Reihenfolge ist
bereits festgenagelt.

## Risks / Trade-offs

- [Falscher MSC-Host / Port] → Default auf `[ma2].host` und 6004; Validierung
  6000–6100; Doku nennt die onPC-Einstellungen (Ethernet, All, Exec.Page).
- [OSC-Stoß blockiert den Loop] → begrenzte Verarbeitung, Überschuss verwerfen;
  schwere Arbeit nicht im Datagramm-Callback.
- [Freie Befehle missbrauchen die Kommandozeile] → `allow_commands` Default aus;
  MSC braucht den Schalter nicht.
- [Cue-Format weicht ab] → immer drei Nachkommastellen; Goldtests aus dem
  Handbuch (Cue 35, Makro 1, Cue 37.2 Exec 5.1).
- [Medienserver mit abweichendem Wörterbuch] → freie Liste statt falscher
  Vorlagen; Cue-Nummern-Vorlage als Ausgangspunkt.

## Migration Plan

1. Deploy mit `[osc]` optional; ohne Abschnitt bleibt alles aus.
2. onPC: MSC In → Ethernet, Port gleich, Command All, Exec Exec.Page.
3. Empfänger einschalten, Vorlage anwenden oder Zeilen setzen, speichern.
4. Rollback: `enabled = false` oder Abschnitt entfernen; ältere Builds lehnen
   `[osc]` ab → Backup oder Abschnitt streichen vor Downgrade.

## Open Questions

Keine. Port-Default 8000, MSC-Default 6004 und die drei Vorlagen sind für die
erste Stufe festgelegt.
