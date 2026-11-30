# Proposal

## Why

Die grandMA2 schickt MSC über Ethernet, spricht aber kein OSC nach außen. QLab
und andere Zuspieler erwarten OSC. Der Pi empfängt OSC schon und setzt es in
MSC zur Konsole um. Derselbe Weg fehlt rückwärts, und Eingang und Ausgang
müssen sich getrennt schalten lassen, weil das Ziel nicht die Konsole ist.

## What Changes

- **Ausgang neben dem Eingang:** `osc.out` ist ein eigener Schalter. Der
  bestehende Empfänger (`osc.enabled`, MSC-Unicast zur Konsole, Befehlszeilen)
  bleibt. Beide lassen sich unabhängig an- und ausschalten, ohne Neustart.
- **MSC der Konsole annehmen:** Der Ausgang lauscht auf einem eigenen UDP-Port
  (Default 6005) auf grandMA2-Ethernet-MSC. Go, Stop, Resume und Off werden in
  die schon bekannten Dialekte QLab und Cue-Nummer übersetzt, Cue-only oder
  Exec.Page.
- **Eigene Ziele:** Eine Liste aus Host und Port. Ein Host darf eine
  Broadcast-Adresse sein. Der MSC-Versand zur Konsole bleibt Unicast.
- **Sonderzeile pro Executor:** `Executor 11.2` (Seite 11, Executor 2) schickt
  bei Go nur die gespeicherte OSC-Adresse. Alle anderen Go, Stop und Off
  bleiben die Dialekt-Übersetzung. Dafür steht MSC Out auf Exec.Page.
- **Oberfläche:** Im Tab OSC werden Eingang und Ausgang zwei getrennte
  Bereiche, jeder mit eigenem An-Schalter. Der Ausgang nennt Lauschport,
  Dialekt, Art, Ziele und die Sonderzeilen.

## Capabilities

### New Capabilities

- `osc-output`: MSC der Konsole annehmen und als OSC an gewählte Ziele senden,
  inklusive einer Sonderzeile, die Go auf einem Executor ersetzt.

### Modified Capabilities

- `config-ui`: Der OSC-Tab trennt Eingang und Ausgang. Der Ausgang hat einen
  eigenen Schalter, eigene Ziele und Sonderzeilen pro Executor.
- `runtime-config`: Neuer Abschnitt `osc.out` mit Schalter, Lauschport, Dialekt,
  Art, Zielliste und freien Adressen. Unbekannte Schlüssel bleiben ungültig.

## Impact

- Daemon: zweiter UDP-Empfänger für grandMA2-Ethernet-MSC, OSC-Versand an
  mehrere Ziele, Activity-Log. Keine neue Abhängigkeit. Der bisherige
  OSC-Empfänger und sein Unicast-MSC zur Konsole bleiben.
- Konfiguration und Web-Oberfläche: Tab OSC. Die Konsole selbst wird nicht
  konfiguriert. MSC Out (Ethernet, Port, Exec.Page) stellt der Operator dort
  ein.
- Nicht enthalten: OSC aus der Web-Remote-Sitzung, Fader (MSC Set), Timed-Go-
  Zeiten, MSC Fire, MidiNote, Pixera, disguise, Resolume, MCP-Werkzeuge für
  den Ausgang.
