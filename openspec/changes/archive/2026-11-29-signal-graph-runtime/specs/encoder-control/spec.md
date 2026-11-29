# Spec Delta

## ADDED Requirements

### Requirement: Effektiver Modus im Status

Der Status SHALL den festen Screen-Modus, den gehaltenen momentanen Modifier
und den effektiven Modus getrennt melden. Der effektive Modus MUST wahr sein,
wenn der feste Modus aktiv ist oder der momentane Modifier gehalten wird. Die
Modus-LED MUST dem effektiven Modus folgen. Bei Verbindungsverlust, Konfig-
Tausch und Freigabe gehaltener Tasten MUST der momentane Modus zurückgesetzt
werden.

#### Scenario: Momentaner Modus im Status

- **WHEN** der momentane Modifier gehalten wird, während der feste Modus ausgeschaltet ist
- **THEN** meldet der Status `screen_mode = false`, den Modifier als gehalten und den effektiven Modus als wahr

#### Scenario: Loslassen setzt zurück

- **WHEN** der momentane Modifier losgelassen wird
- **THEN** ist der effektive Modus wieder gleich dem festen Modus

#### Scenario: Verbindungsverlust

- **WHEN** die onPC-Verbindung während eines gehaltenen momentanen Modus abbricht
- **THEN** gilt der momentane Modus als losgelassen und die LED zeigt die Farbe des festen Modus

### Requirement: Encoder-Szenarien entstehen aus dem Verdrahtungsgraphen

Screen-Modus, momentaner Screen-Modus, Auflösungswechsel sowie Modus-, Fine-
und Nipple-LED MUST aus dem Verdrahtungsgraphen (`signal-graph`) entstehen,
statt an feste Tasten gebunden zu sein. Ohne eigenen Graphen MUST das
Verhalten der Standard-Szenarien dem bisherigen entsprechen: Screen-Modus per
Taste, momentan per MA, Fine- und Nipple-LED an ihren Tasten.

#### Scenario: Standard ohne eigenen Graphen

- **WHEN** keine Konfiguration eigene Graphen enthält
- **THEN** funktionieren Screen-Modus-Taste, MA-plus-Encoder, Auflösung per Klick und alle drei LEDs wie bisher

#### Scenario: Eigene Belegung

- **WHEN** ein eigener Graph den momentanen Modus an eine andere Taste legt und die Standard-Szenarien abgeschaltet sind
- **THEN** adressieren die Slot-Encoder die Screen-Encoder bei gehaltener neuer Taste und nicht mehr bei MA
