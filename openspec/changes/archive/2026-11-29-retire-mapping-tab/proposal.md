# Proposal

## Why

Seit ADR-0025 bearbeiten Mapping- und Geräte-Tab dasselbe Zuweisungsmodell mit
demselben Dialog. Der Geräte-Tab kann alles Wesentliche (Fläche oder Tabelle,
Bänke, Mehrfachauswahl, globaler und Bank-Scope, Erkennen und Anlernen) und ist
besser bedienbar. Der Mapping-Tab ist damit eine zweite, schwächere Ansicht,
die über eine Paritätsregel und eigene Tests mitgepflegt werden muss.

Mit dem Verdrahtungs-Editor (`wiring-graph-editor`) sind außerdem die
Standard-Szenarien als Graph sichtbar. Deren Parameter stehen heute verstreut
in den „einfachen Abschnitten“ von Geräte- und Mapping-Tab (Screen-Modus,
Encoder-Zuordnung, Modus-, Fine- und Nipple-LED) und tragen nach einer
Übernahme nur noch den Hinweis „durch Graph ersetzt“. Gehört der Parameter zu
einem Knoten, gehört er auch dorthin, wo der Knoten zu sehen ist.

## What Changes

- **Mapping-Tab entfällt.** Ein gespeicherter Tab „Mapping“ öffnet den
  Geräte-Tab.
- **Geräte-Tab für Menschen:** Unter der Fläche gibt es keine
  Einstellungsabschnitte mehr. Stattdessen:
  - **Klick auf ein Control** (auch Rechtsklick oder langes Drücken) öffnet
    darunter ein Panel, das in einem Satz sagt, was das Control tut, und es
    bearbeiten lässt. Es ersetzt den Zuweisungsdialog.
  - Das Panel hat zwei Reiter: **„Control“** (was Drücken oder Drehen
    auslöst, dazu Auflösung und Beschleunigung bei Encodern, als „gilt für
    alle …“ gekennzeichnet) und **„Feedback“** (was die LED zeigt und woher:
    Executor-Rückmeldung mit ihren Einstellungen, ein LED-Knoten der
    Verdrahtung mit Verweis, oder nichts).
  - **„Einstellungen“ am Gerät** für Bänke und LED-Ausgabe.
  - **„Ohne Gerät“** als Eintrag in der Geräteliste für verwaiste Belegungen.
  - **Fläche / Liste** umschaltbar je Gerät.
  - Mehrfachauswahl per Checkbox am Control (tablettauglich), Shift- oder Strg-Klick als Abkürzung, mit Auswahlleiste.
- **Ein Schalter „Lernen“** statt „Anlernen“, „Taste erkennen“ und
  „Encoder erkennen“: Bedienen am Gerät markiert das Control und öffnet das
  Panel; eine unbekannte Note wird per Klick auf ein Feld gebunden und sofort
  gespeichert; Taste oder Encoder ergibt sich aus dem Ereignis. Der geführte
  Durchlauf bleibt als Option und speichert nach dem letzten Control selbst.
- **Parameter der Standard-Szenarien in der Verdrahtung.** Encoder-Zuordnung
  und Modus-, Fine- und Nipple-LED verschwinden aus dem Geräte-Tab. In der
  Ansicht „Standard-Szenarien“ zeigt der Inspektor zum gewählten Knoten die
  Felder, aus denen er entsteht, und speichert sie. Die Screen-Encoder-Nummer
  je Encoder bleibt im Reiter „Control“ des Encoders.
- **API:** `GET /api/graph/standard` liefert je Knoten die Katalogpfade seiner
  Parameter (`settings`); `POST /api/learn/start` kennt `kind: "any"`; neu
  `POST /api/device-learn/bind` bindet eine einzelne Note.
- **Katalog:** `led.enabled` und `led.device` wandern in eine eigene Gruppe
  `led.output`.
- Die Paritätsregeln zwischen den beiden Tabs entfallen. Das Zuweisungsmodell
  aus ADR-0025 bleibt; ein neues ADR hält fest, dass es nur noch einen
  Zuweisungsort gibt.
- **BREAKING (Oberfläche):** Tab „Mapping“ und Zuweisungsdialog entfallen.
  Keine Änderung an Konfigurationsformat oder Laufzeit.

**Nicht enthalten:** Änderungen an Zuweisungsmodell oder TOML-Format; Icons für
die übrigen Seiten; `[mapping.bank_select]` aus `software-device-banks` (siehe
Impact).

## Capabilities

### New Capabilities

Keine.

### Modified Capabilities

- `config-ui`: Mapping-Tab, Zuweisungsdialog und Paritätsregeln entfallen;
  Geräte-Tab mit Panel „Control“/„Feedback“, Geräteeinstellungen, „Ohne
  Gerät“, Listenansicht und einem Lernmodus; die einfache Ansicht der
  Standard-Szenarien zieht in die Verdrahtung.
- `device-learn`: Geführter Durchlauf speichert nach dem letzten Control
  selbst; einzelne Note per Klick binden.
- `config-catalog`: Platzierung der Felder bei Control, Gerät oder Knoten
  statt in Tabs; neue Gruppe `led.output`.
- `signal-graph`: `GET /api/graph/standard` nennt je Knoten die Katalogpfade
  seiner Parameter.
- `graph-editor`: Inspektor der Standard-Szenarien bearbeitet deren Parameter;
  der Verweis aus den entfallenen einfachen Abschnitten entfällt. Setzt voraus,
  dass `wiring-graph-editor` archiviert ist.

## Impact

- **Frontend:** `App.svelte` (Tab, Adresse, gespeicherte Auswahl),
  `MappingPage.svelte` und `ScreenModeSection.svelte` entfallen,
  `DevicesPage.svelte` (Panel, Reiter, Geräteeinstellungen, Lernmodus),
  `AssignmentDialog.svelte` wird zum Panel, `LearnPanel.svelte` und
  `LearnStatusBar.svelte` gehen im Lernmodus auf,
  `settings/layout.ts` (Gruppen, Gates, Hinweise),
  `graph/StandardView.svelte` und `graph/Inspector.svelte`, Tests
  (`ParityMatrix.test.ts`, `ScreenModeSection.test.ts`, Mapping-Tests),
  `docs/acceptance-config-ui.md`, README.
- **Backend:** `ma2pi/graph/standard.py` (Feldzuordnung je Knoten), Lerndienst
  (`kind: "any"`),
  `ma2pi/web/routes/graph.py`, Katalog `ma2pi/config/catalog/` (Gruppe
  `led.output`), `docs/api.md`, Tests.
- **ADR:** neues ADR zu „ein Zuweisungsort“, Verweis in ADR-0025.
- **Abhängigkeiten:** setzt das archivierte `wiring-graph-editor` voraus.
  `software-device-banks` (offen) ergänzt `[mapping.bank_select]` im
  Standard-Graphen und den Bank-Editor; wer später archiviert, legt die
  `bank_select`-Felder ebenfalls in den Inspektor der Standard-Szenarien und
  den Bank-Editor in den Geräte-Tab.
