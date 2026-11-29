# 33. Ein Zuweisungsort, Szenario-Parameter am Knoten

* Datum: 2026-11-29
* Entscheider: Andreas
* Konsultiert: –
* Informiert: –

## Status

Proposed

Teilweise ablöst [25. Gemeinsames Zuweisungsmodell für Mapping- und Geräte-Tab](0025-gemeinsames-zuweisungsmodell-fuer-mapping-und-geraete-tab.md)
(das Zuweisungsmodell bleibt; der zweite Tab und die Paritätsregeln entfallen).

Ergänzt [31. Verdrahtungsgraph als Logikschicht über dem Mapping](0031-verdrahtungsgraph-als-logikschicht-ueber-dem-mapping.md)

Related to [29. Kataloggetriebene Konfigurationsoberfläche](0029-kataloggetriebene-konfigurationsoberflaeche.md)

## Kontext und Problemstellung

Seit ADR-0025 bearbeiten Mapping- und Geräte-Tab dasselbe Zuweisungsmodell mit
demselben Dialog. Der Geräte-Tab kann alles Wesentliche (Fläche oder Liste,
Bänke, Mehrfachauswahl, Lernen) und ist besser bedienbar; der Mapping-Tab ist
eine zweite, schwächere Ansicht, die über Paritätsregeln und eigene Tests
mitgepflegt werden muss.

Mit dem Verdrahtungs-Editor sind die Standard-Szenarien als Graph sichtbar.
Deren Parameter (Modus-, Fine- und Nipple-LED) standen verstreut in den
einfachen Abschnitten von Geräte- und Mapping-Tab und trugen nach einer
Übernahme nur noch den Hinweis „durch Graph ersetzt“. Gehört ein Parameter zu
einem Knoten, gehört er dorthin, wo der Knoten zu sehen ist.

## Entscheidungstreiber

* Jedes Einstellungsfeld hat genau einen Ort in der Oberfläche
* Das Zuweisungsmodell (ADR-0025) bleibt die einzige Schreiblogik für Belegungen
* Parameter der Standard-Szenarien liegen am Knoten, nicht in Geräteabschnitten
* Keine Konfigurationsmigration; Laufzeit und TOML-Format unverändert

## Betrachtete Optionen

* Mapping-Tab behalten und weiter an den Geräte-Tab angleichen
* Mapping-Tab entfernen; Geräte-Tab als einzigen Zuweisungsort; Szenario-
  Parameter im Inspektor der Standard-Szenarien
* Eigene Seite für verwaiste Einträge und eine Suche über alle Geräte

## Entscheidung

Gewählt: **ein Zuweisungsort (Geräte-Tab) und Szenario-Parameter am Knoten.**

* Der Mapping-Tab entfällt. `#/mapping` und eine gespeicherte Auswahl „Mapping“
  öffnen den Geräte-Tab.
* Unter der Gerätefläche gibt es kein Modal und keine Einstellungsabschnitte
  mehr: Auswahl öffnet ein Panel mit den Reitern „Control“ und „Feedback“;
  Geräteeinstellungen (Bänke, LED-Ausgabe) liegen hinter „Einstellungen“.
* `GET /api/graph/standard` liefert je Knoten die Katalogpfade seiner Parameter
  (`settings`); der Inspektor der Standard-Szenarien bearbeitet sie.
* Ein Lernmodus ersetzt getrennte Knöpfe für Anlernen und Erkennen
  (`kind: "any"`, optionales Binden einer Note per Klick).
* Paritätsregeln und `ParityMatrix` entfallen; das Zuweisungsmodell bleibt.

### Konsequenzen

* Gut, weil nur noch ein Ort gepflegt wird und Parameter am sichtbaren Knoten
  stehen.
* Gut, weil keine TOML- oder Laufzeitänderung nötig ist.
* Schlecht, weil Benutzer LED-Farben zunächst im Geräte-Tab suchen können;
  Feedback-Reiter und Geräteeinstellungen nennen den neuen Ort.
* Schlecht, weil die Abhängigkeit zu offenen Changes (`software-device-banks`)
  den Bank-Editor und `bank_select`-Felder später nachziehen muss.

### Bestätigung

Die Entscheidung gilt als bestätigt, wenn der Mapping-Tab fehlt, `#/mapping`
den Geräte-Tab öffnet, der Inspektor der Standard-Szenarien LED-Felder speichert
und die Abnahme auf dem Pi (Desktop und Tablet) die Lern- und Panel-Schritte
besteht.

## Vor- und Nachteile der Optionen

### Mapping-Tab behalten

* Gut, weil keine Navigationsänderung.
* Schlecht, weil Parität und doppelte Pflege bleiben.

### Ein Zuweisungsort und Parameter am Knoten (gewählt)

* Gut, weil ein Ort, klarer Bezug Knoten ↔ Wert, weniger Tests.
* Schlecht, weil gewohnte Wege (Mapping-Tab, LED-Abschnitte) entfallen.

### Eigene Orphan-Seite

* Gut, weil verwaiste Einträge hervorgehoben wären.
* Schlecht, weil ein weiterer Ort ohne Bedarf; „Ohne Gerät“ in der Geräteliste
  reicht.

## Weitere Informationen

* OpenSpec-Change `retire-mapping-tab`
* ADR-0025 bleibt für das Zuweisungsmodell maßgeblich; nur der zweite Tab und
  die Paritätsregeln sind teilweise abgelöst
