# Spec Delta

## ADDED Requirements

### Requirement: Filter im Terminal-Log

Das Terminal-Log der Statusseite SHALL einen Gerätefilter („Alle“ oder eine
Gerätekennung) und einen Richtungsfilter (Alle, RX, TX) anbieten. Beide Filter
MUST kombinierbar sein und MUST nur die Anzeige einschränken, nicht den Ring
der Einträge im Browser. Die Anzeige MUST nach dem Filtern die letzten 100
Treffer zeigen, nicht die Treffer unter den letzten 100 Einträgen insgesamt. Die Auswahl MUST nach einem Neuladen der Seite wieder
auf „Alle“ stehen.

#### Scenario: Nach Gerät filtern

- **WHEN** der Bediener im Gerätefilter `midicraft-enc` wählt
- **THEN** zeigt das Log nur Einträge mit der Gerätekennung `midicraft-enc`,
  und neue Einträge anderer Geräte erscheinen nicht

#### Scenario: Nach Richtung filtern

- **WHEN** der Bediener im Richtungsfilter RX wählt
- **THEN** zeigt das Log nur `rx`-Einträge

#### Scenario: Filter kombinieren

- **WHEN** Gerätefilter `midicraft-enc` und Richtungsfilter TX gewählt sind
- **THEN** zeigt das Log nur `tx`-Einträge von `midicraft-enc`

#### Scenario: Auswahl im Gerätefilter

- **WHEN** der Gerätefilter geöffnet wird
- **THEN** bietet er „Alle“ sowie jede Gerätekennung an, die im Log vorkommt
  (einschließlich `ma2` und `system`) oder als Gerät auf der Statusseite
  gelistet ist

#### Scenario: Gewähltes Gerät fällt aus dem Ring

- **WHEN** `midicraft-enc` gewählt ist und sein letzter Eintrag aus dem Ring
  fällt
- **THEN** bleibt `midicraft-enc` gewählt, und das Log zeigt den Hinweis für
  einen Filter ohne Treffer

#### Scenario: Filter ohne Treffer

- **WHEN** die gewählten Filter auf keinen Eintrag im Log passen
- **THEN** zeigt das Terminal „Keine Einträge für diesen Filter.“ statt einer
  leeren Fläche

#### Scenario: Letzte 100 zählen in der gefilterten Ansicht

- **WHEN** ein Gerätefilter aktiv ist und der Ring mehr als 100 Einträge dieses
  Geräts enthält, auch wenn die letzten 100 Einträge insgesamt von anderen
  Geräten stammen
- **THEN** zeigt das Terminal die letzten 100 Einträge dieses Geräts

#### Scenario: Filter ändert den Ring nicht

- **WHEN** ein Filter aktiv ist und neue Einträge eintreffen
- **THEN** bleiben alle Einträge im Ring des Browsers erhalten, und das
  Zurücksetzen auf „Alle“ zeigt wieder die letzten 100 Einträge
