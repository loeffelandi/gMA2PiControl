# Tasks

## 1. Sitzungen im Daemon

- [x] 1.1 Sitzungsspeicher anlegen: Herzschlag mit Kennung, Name, Graph und zuletzt angefasstem Stück, Farbvergabe ohne Doppelbelegung, Abmeldung und Frist. Prüfung: zwei gleichzeitige Sitzungen haben verschiedene Farben, eine stille Sitzung fällt weg, die Liste enthält kein Token.
- [x] 1.2 `POST /api/wiring/presence` an den bestehenden Schreibschutz hängen und höchstens ein `presence`-Ereignis pro Sekunde auf den vorhandenen Bus legen. Prüfung: ein Tab sieht die fremde Sitzung über `/api/events`, ohne die Seite neu zu laden.
- [x] 1.3 Den Ereignistyp und den Pfad in der bestehenden Schnittstellenbeschreibung festhalten. Prüfung: die Beschreibung nennt Felder, Frist und dass Geheimnisse fehlen.

## 2. MCP-Sitzung

- [x] 2.1 `wiring_save_graph`, `wiring_activate` und `wiring_delete_graph` melden eine Sitzung „MCP“ mit Werkzeugnamen. Die Markierung ist das letzte Stück, `written` enthält alle Knoten und Leitungen des Vorgangs. Die Sitzung verschwindet nach kurzer Frist ohne weiteren Schreibvorgang. Prüfung: ein Speichern zweier Knoten führt beide in `written` und markiert den letzten, ein zweites Lesen nach der Frist ist leer, die Antwort enthält kein Token.
- [x] 2.2 Den Sitzungsnamen in `docs/mcp.md` an die drei Werkzeuge schreiben. Prüfung: die Seite nennt „MCP“ und den Werkzeugnamen.

## 3. Anzeige im Tab

- [x] 3.1 Der Verdrahtungs-Tab sendet den Herzschlag, merkt sich Kennung und Name im Browser und lässt den Namen ändern. Auswahl und Name halten dieselbe Sitzung, die Aufrufe eines Tabs laufen nacheinander, und ein Fehlschlag bleibt still. Prüfung: zwei Tabs desselben Graphen erscheinen gegenseitig, die Auswahl eines Knotens lässt die Sitzung im anderen Tab sichtbar, ein Graphwechsel endet nur auf dem neuen Graphen, ein fehlgeschlagener Aufruf zeigt keinen Toast, ein geschlossener Tab verschwindet, ein neu geöffneter Tab behält den Namen.
- [x] 3.2 Die Fläche zeigt fremde Sitzungen desselben Graphen und kennzeichnet den zuletzt angefassten Knoten oder die Leitung. Die eigene Sitzung und Sitzungen anderer Graphen fehlen. Ein ausgefilterter Knoten wird nicht eingeblendet. Prüfung: ein zweiter Graph blendet die Sitzung des ersten aus.

## 4. Nachladen und Frage

- [x] 4.1 Ein sauberer Entwurf übernimmt den gespeicherten Graphen und rückt die Ansicht darauf. Ein unsauberer Entwurf ohne Überlappung bleibt und übernimmt den neuen Stand daneben, ohne Frage. Ein Einstellungsentwurf löst die Verdrahtungswarnung nicht aus. Ein aktiver Filter bleibt samt Blockanordnung und Ausschnitt. Prüfung: die Fälle sind als Test am Entwurfsstand festgehalten.
- [x] 4.2 Überlappung ist der Schnitt der geänderten Knoten und Leitungen, Position zählt. Nur dann erscheint je Graph eine Frage mit „Entwurf behalten“ und „Fläche übernehmen“; bis zur Antwort bleibt dieser Entwurf. Die Frage nennt eine Sitzung nur, wenn deren angefasstes oder geschriebenes Stück zur Überlappung gehört, und sie nennt das Stück. Die Antwort gilt nur für diesen Graphen. Verwerfen schließt die Frage. Prüfung: überlappend fragt, daneben nicht, ein Zuschauer ohne dieses Stück wird nicht genannt, die Antwort für einen Graphen lässt den zweiten Entwurf liegen, Verwerfen schließt die Meldung.
- [x] 4.3 Der Reload der Fläche liest nur den offenen Graphen neu. Sauber übernimmt und rückt die Ansicht, unsauber stellt dieselbe Frage, ein Entwurf eines anderen Graphen bleibt, ein Lesefehler lässt die Fläche nach den vorhandenen Wiederholungen stehen und meldet „Laden fehlgeschlagen“. Bei aktivem Filter rückt die Ansicht auf die sichtbaren Blöcke. Prüfung: der Button löst keinen Seiten-Reload aus und die Ausgänge sind am Entwurfsstand nachvollziehbar.
- [x] 4.4 Ein Speichern ohne Antwort gilt nur als gelungen, wenn der nachgelesene Stand den gesendeten Patch enthält. Eine höhere Generation allein reicht nicht. Schlägt das Nachlesen fehl, bleibt „Speichern fehlgeschlagen“. Prüfung: ein fremder Stand ohne den Patch lässt die Meldung stehen, ein Stand mit dem Patch gilt als gespeichert, ein fehlgeschlagenes Nachlesen ebenfalls die Meldung.

## 5. Zusammenspiel

- [x] 5.1 Ein MCP-Speichern auf einem sauberen offenen Graphen zeigt die MCP-Sitzung, den neuen Stand und die eingerückte Ansicht ohne „Entwurf veraltet“. Ein überlappender Entwurf fragt und nennt „MCP“, ein zweiter Tab, der das Stück nicht angefasst hat, bleibt ungenannt. Prüfung: beide Wege an einem Graphen mit zwei Knoten, einmal ohne und einmal mit lokal geänderter Leitung desselben Knotens, dazu ein Zuschauer auf dem Graphen.

## Workflow follow-up

- Die Änderung archivieren, wenn die Prüfung aus Gruppe 5 abgenommen ist.
