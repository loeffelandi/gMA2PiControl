# Spec Delta

## MODIFIED Requirements

### Requirement: Bankabhängige Mapping-Auflösung

Die Engine SHALL jedes Ereignis anhand von Gerät, Bank und Control auflösen:
zuerst gegen die Bank-Ebene, danach gegen das globale Mapping. Gibt es in beiden
keinen Eintrag, MUST kein Frame gesendet werden. Ohne Software-Bänke stammt die
Bank aus dem MIDI-Kanal und der gelernten Notenzuordnung; mit Software-Bänken
MUST sie die aktive Bank des Geräts sein.

#### Scenario: Treffer in der Bank-Ebene

- **WHEN** ein Ereignis aus Bank 2 eintrifft und die Bank-Ebene für dieses Control einen Eintrag hat
- **THEN** wird ausschließlich dieser Eintrag ausgeführt

#### Scenario: Fallback auf globales Mapping

- **WHEN** ein Ereignis eintrifft und die zugehörige Bank-Ebene das Control nicht nennt
- **THEN** wird das globale Mapping mit Bank-Offset ausgeführt

#### Scenario: Kein Eintrag

- **WHEN** weder Bank-Ebene noch globales Mapping das Control nennen
- **THEN** wird kein Frame gesendet und das Ereignis nur auf Debug-Level protokolliert

#### Scenario: Software-Bank bestimmt die Ebene

- **WHEN** ein Gerät mit Software-Bänken auf Kanal 1 sendet und die aktive Bank 2 ist
- **THEN** löst die Engine das Ereignis gegen die Bank-Ebene von Bank 2 auf
