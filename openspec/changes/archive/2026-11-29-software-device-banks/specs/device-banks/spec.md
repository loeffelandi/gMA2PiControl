# Spec Delta

## MODIFIED Requirements

### Requirement: Bank als Editorzustand

Ein MIDI-Geräteprofil SHALL bis zu 16 Bänke definieren. Die Oberfläche MUST eine
Bank zum Anlernen und Bearbeiten auswählen lassen; diese Auswahl MUST nur den
Editorzustand ändern und weder an das Gerät noch an die MA gesendet werden.
Die Editorauswahl MUST unabhängig von der Laufzeit-Bank (aktive und angezeigte
Bank) bleiben.

#### Scenario: Bank zum Bearbeiten wählen

- **WHEN** im Editor Bank 3 gewählt wird
- **THEN** zeigt die Fläche die Belegung der Bank 3 und speichert Änderungen in deren Ebene, ohne das Gerät oder die MA zu beeinflussen

#### Scenario: Kein automatischer Bankwechsel im Editor

- **WHEN** am Gerät die Page gewechselt wird oder die Software-Bank umgeschaltet wird
- **THEN** ändert sich die Editorauswahl nicht, bis der Benutzer sie selbst ändert

### Requirement: Optionale MA-Page-Bindung

Eine Bank MAY eine MA-Page referenzieren; für diese Bank MUST kein Bank-Offset
angewendet werden. Bei einem Gerät mit Software-Bänken MUST der Daemon
`Page <n>` einmalig beim Wechsel der aktiven Bank auf eine Bank mit MA-Page
senden. Ohne Software-Bänke MUST er `Page <n>` einmalig beim ersten Ereignis
einer Bank senden, die sich von der zuletzt verarbeiteten unterscheidet. Ein
Fehlschlag MUST die Eingabeverarbeitung nicht blockieren.

#### Scenario: Bank schaltet MA-Page

- **WHEN** ein Ereignis aus Bank 2 eintrifft, Bank 2 die MA-Page 4 hinterlegt hat und das Gerät keine Software-Bänke nutzt
- **THEN** wird genau einmal `Page 4` gesendet und die Ziele gelten auf MA-Page 4 ohne Offset

#### Scenario: Software-Bank schaltet MA-Page beim Wechsel

- **WHEN** die aktive Bank eines Geräts mit Software-Bänken auf Bank 2 wechselt und Bank 2 die MA-Page 4 hinterlegt hat
- **THEN** wird beim Wechsel genau einmal `Page 4` gesendet, bevor ein Ereignis der Bank 2 eintrifft

#### Scenario: Kein erneutes Senden

- **WHEN** weitere Ereignisse derselben Bank eintreffen
- **THEN** wird der MA-Page-Befehl nicht erneut gesendet

#### Scenario: Bank ohne MA-Bindung

- **WHEN** eine Bank keine MA-Page hinterlegt hat
- **THEN** bleibt die MA-Page unverändert und der Bank-Offset greift

## ADDED Requirements

### Requirement: Software-Bänke

`[mapping.device_banks.<device>] software_banks = true` SHALL für dieses Gerät
eine aktive Bank (Mapping-Ebene) und eine angezeigte Bank (Kanal und Noten am
Gerät) führen. Ein Ereignis auf dem Kanal der angezeigten Bank MUST über deren
Noten dem Control zugeordnet werden und die aktive Bank tragen; Mapping,
Playback-Router und Graph MUST diese Bank sehen. Ohne `software_banks` MUST die
Bank wie bisher aus dem Kanal stammen.

#### Scenario: Ereignis trägt die aktive Bank

- **WHEN** angezeigte Bank 1, aktive Bank 3 und eine Taste auf Kanal 1 Note 65 ankommt
- **THEN** hat das Ereignis Bank 3 und das Playback-Ziel folgt Offset bzw. Mapping-Ebene von Bank 3

#### Scenario: Graph sieht die aktive Bank

- **WHEN** ein Control-Eingang im Graph auf Bank 3 gefiltert ist und dieselbe Taste bei aktiver Bank 3 gedrückt wird
- **THEN** reagiert der Knoten

#### Scenario: Release nach dem Umschalten

- **WHEN** eine Taste bei aktiver Bank 1 gedrückt, dann auf Bank 3 umgeschaltet und die Taste losgelassen wird
- **THEN** geht das Release an das Ziel der Bank 1

#### Scenario: Gerät ohne Software-Bänke

- **WHEN** `software_banks` fehlt und ein Ereignis auf Kanal 2 ankommt
- **THEN** stammt die Bank wie bisher aus dem Kanal

#### Scenario: Startzustand

- **WHEN** ein Gerät mit Software-Bänken erstmals geöffnet wird
- **THEN** sind aktive und angezeigte Bank die `hardware_bank` (Default: erste Bank des Profils)

### Requirement: Erkennung eines Hardware-Wechsels

Kommt bei Software-Bänken ein Ereignis auf dem Kanal einer anderen Bank als der
angezeigten an und ist die Note dort bekannt, SHALL `ma2pi` diese Bank als
angezeigte und aktive Bank setzen und das Ereignis mit ihr verarbeiten. Ist die
Note in dieser Bank unbekannt, MUST das Ereignis ignoriert werden und der
Zustand unverändert bleiben.

#### Scenario: Hardware-Bankwechsel erkannt

- **WHEN** das ENC physisch von Bank 1 auf Bank 2 geschaltet wird und eine bekannte Note von Bank 2 ankommt
- **THEN** werden angezeigte und aktive Bank 2

#### Scenario: Software-Wechsel bleibt bei Eingaben bestehen

- **WHEN** das Gerät physisch auf Bank 2 steht, die aktive Bank per Software auf 3 gesetzt wird und danach eine Taste auf Kanal 2 kommt
- **THEN** bleibt die aktive Bank 3 und das Ereignis trägt Bank 3

#### Scenario: Unbekannte Note auf anderem Kanal

- **WHEN** ein Ereignis auf Kanal 3 ankommt und Bank 3 diese Note nicht kennt
- **THEN** wird es ignoriert und der Bank-Zustand bleibt unverändert

### Requirement: Bank-Zustand über Neuladen und Wiederverbinden

Nach einer Konfigurationsänderung oder einem Graph-Tausch SHALL die aktive Bank
erhalten bleiben, solange das Gerät weiter Software-Bänke nutzt und die Bank
im Profil existiert; sonst MUST sie auf `hardware_bank` fallen. Wird das Gerät
neu geöffnet, MUST die aktive Bank erhalten bleiben und die angezeigte Bank auf
`hardware_bank` gesetzt werden. Ein Dienstneustart MAY auf `hardware_bank`
zurücksetzen.

#### Scenario: Konfiguration gespeichert

- **WHEN** die aktive Bank 3 ist und eine Konfigurationsänderung übernommen wird, die das Gerät nicht betrifft
- **THEN** bleibt die aktive Bank 3

#### Scenario: Bank entfällt

- **WHEN** die aktive Bank 3 ist und das Profil nach der Änderung nur zwei Bänke hat
- **THEN** wird die aktive Bank `hardware_bank`

#### Scenario: Gerät neu gesteckt

- **WHEN** das ENC bei aktiver Bank 2 abgezogen und wieder eingesteckt wird
- **THEN** bleibt die aktive Bank 2 und die angezeigte Bank ist `hardware_bank`
