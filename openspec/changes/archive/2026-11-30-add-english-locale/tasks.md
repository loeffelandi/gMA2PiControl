# Tasks

## 1. Sprachauflösung

- [x] 1.1 Reine Auflösung bauen: gespeichertes `ui.language` (`de` oder `en`) vor der Browser-Liste, Hauptteil von regionalen Varianten, sonst Deutsch, ungültiger Speicherwert wird übergangen. Prüfung: `web` Vitest für die Fälle `en-GB`, `de-AT` vor `en-US`, nur `fr`/`it`, gespeichertes `en` gegen deutschen Browser, gespeichertes `fr` bei Browser `en`.
- [x] 1.2 `web/src/test-setup.ts` setzt vor jedem Test `ui.language` auf `de` und entfernt den Schlüssel danach. Prüfung: die bestehende `web`-Suite bleibt grün, ein Test mit gesetztem `en` und Browser-Sprache `en-US` sieht trotzdem die deutsche Vorgabe, sobald der Schlüssel fehlt nur im gezielten Auflösungstest.

## 2. Oberfläche

- [x] 2.1 Wörterbuch mit denselben Schlüsseln für `de` und `en` und ein `select` mit den Optionen „Deutsch“ und „English“, beschriftet „Sprache“ bzw. „Language“. Eine Wahl schreibt `ui.language` und setzt `document.documentElement.lang`. Der Wähler steht in der Kopfzeile, auf der PIN-Sperre und auf der Seite bei fehlender Verbindung. Prüfung: Vitest, dass beide Wörterbücher dieselben Schlüssel haben, der Wähler auf diesen drei Flächen bedienbar ist, die Optionsnamen bei Englisch gleich bleiben und `lang` sofort `en` wird.
- [x] 2.2 Fest eingebaute Produkttexte der Shell und der Seiten auf das Wörterbuch umstellen, einschließlich Navigation, Abmelden, Hinweise, Leerzustände, Toasts und Oberflächen-Validierung. Benutzertexte wie ein Graphtitel bleiben Rohtext. Prüfung: bei `en` heißen die Reiter „Network“, „Devices“, „Wiring“ und „Settings“, die Schaltfläche „Sign out“ und die Gruppe `led.output` „LED output“; ein Graph „Foyer“ bleibt „Foyer“; bei `de` gelten die bisherigen deutschen Wörter. Die bestehende `web`-Suite bleibt grün.
- [x] 2.3 Paletten- und abgeleitete Farbnamen sowie die Midicraft-Stufen nach der aktiven Sprache wählen. Prüfung: `leds.test.ts` deckt Grün/Green, Index 8 als Dunkelgrün/Dark green, Indizes 116, 123 und 121 als Orange/Rosa/Hellorange bzw. Orange/Pink/Light orange, „eigene Farbe“/„custom color“ und gedimmt/dimmed ab; der gespeicherte Index bzw. Wert 0–127 ändert sich beim Sprachwechsel nicht.
- [x] 2.4 Signalarten und die Pflichtmarkierung im Inspektor übersetzen. Prüfung: bei Deutsch „Ein/Aus“, „Impuls“, „Drehschritte“, „Zahl“ und „Ein/Aus · Pflicht“; bei Englisch „On/Off“, „Pulse“, „Encoder steps“, „Number“ und „On/Off · required“. Der Zusatz „optional“ bleibt.

## 3. Kataloge

- [x] 3.1 `Accept-Language` auswerten: erste Angabe mit Hauptteil `de` oder `en` in Header-Reihenfolge, sonst Deutsch. `label` bleibt eine Zeichenkette. Prüfung: Pytest für fehlenden Header, `en`, `en-GB` und `fr, en;q=0.5`.
- [x] 3.2 Englische Labels und Hilfen für `GET /api/config/schema` neben den deutschen Katalogtexten. Fehlender englischer Eintrag fällt zur Laufzeit auf Deutsch zurück. Prüfung: ohne Header lautet `led.enabled` „LEDs am ASL schalten“, mit `Accept-Language: en` „Enable the ASL LEDs“ und die Hilfe ist nicht der deutsche Satz; ein Test scheitert, wenn ein veröffentlichtes Label oder eine Hilfe keinen englischen Eintrag hat. Bestehende Schema-Tests ohne Header bleiben grün.
- [x] 3.3 Dieselbe Schicht für `GET /api/graph/nodes`, einschließlich Anschlussbezeichnungen und Hilfen. Prüfung: der Eingang `in` von `ma.command` heißt ohne Header „Bank wählen“ und mit `en` „Select bank“; jeder Anschluss hat in beiden Sprachen eine Bezeichnung ohne offenen Platzhalter und ungleich seiner Kennung. `tests/test_graph_nodes.py` ohne Header bleibt grün.
- [x] 3.4 `ApiClient` sendet die aktive Sprache als `Accept-Language`. Ein Wechsel lädt Schema und Knotenkatalog neu und lässt Entwurfswerte stehen. Prüfung: Vitest mit nachgebauter API, dass nach dem Umschalten das Label von `led.enabled` wechselt und ein bereits eingetragener Feldwert unverändert bleibt.

## 4. Fehlertexte

- [x] 4.1 JSON-`detail` an der HTTP-Grenze übersetzen, über Fehlercode und Nachrichtenkennung. Der deutsche Satz der Ausnahme und der `error`-Code bleiben. Prüfung: `tests/test_web_auth.py` — falsche PIN ohne Header ergibt `pin_invalid` und „PIN falsch“, mit `en` „Wrong PIN“; Sperre für 30 s ergibt `pin_locked` und „Zu viele Fehlversuche – bitte 30 s warten“ bzw. „Too many failed attempts – please wait 30 s“. Je weiterem Fehlercode, den die HTTP-Schicht als `detail` ausliefert, mindestens ein englischer Wortlaut, der nicht der deutsche Satz ist, sofern die beiden Sprachen sich unterscheiden.

## 5. Zusammenspiel

- [x] 5.1 Die Oberfläche einmal auf Englisch durch die drei Wähler-Flächen und einen Katalogwechsel führen. Prüfung: `npm test` in `web` und die in den Gruppen 3 und 4 genannten Pytest-Dateien sind grün; ein englischer Browser ohne gespeicherte Wahl zeigt die englische Navigation und `lang="en"`.
