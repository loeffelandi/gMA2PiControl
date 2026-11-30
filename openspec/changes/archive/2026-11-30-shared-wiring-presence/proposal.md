# Proposal

## Why

Mehrere Browser und MCP schreiben denselben Graphen, aber die Fläche zeigt nur den eigenen Entwurf. Eine fremde Speicherung endet als Toast, und der Nutzer muss die Seite neu laden, um zu sehen, was der andere getan hat. Presence für Geräte sagt nichts darüber, wer gerade an der Verdrahtung sitzt.

## What Changes

- Jeder offene Verdrahtungs-Tab und jeder MCP-Schreibvorgang ist eine Sitzung mit Name und Farbe. Die Fläche zeigt, wer denselben Graphen offen hat und welchen Knoten oder welche Leitung die Sitzung zuletzt angefasst hat.
- Ein sauberer Entwurf übernimmt den gespeicherten Graphen von selbst und rückt die Ansicht darauf. Ein Reload der ganzen Seite ist dafür nicht nötig.
- Ein unsauberer Entwurf bleibt liegen, solange die fremde Änderung andere Knoten und Leitungen trifft; die eigenen Änderungen werden auf den neuen Stand gesetzt. Treffen beide dasselbe Stück, fragt die Fläche: Entwurf behalten oder die Fläche auf den gespeicherten Stand setzen.
- Die Fläche bekommt einen eigenen Reload. Er lädt nur den offenen Graphen neu, nicht die Seite, die Einstellungen oder Entwürfe anderer Graphen. Bei einem unsauberen Entwurf stellt er dieselbe Frage.
- Ein Filter bleibt eine Ansicht. Er wird beim Nachladen nicht neu aufgebaut, und ein Knoten außerhalb des Filters zieht den Ausschnitt nicht mit.
- Eine Sitzung bleibt sichtbar, während der Tab ein anderes Stück anfasst. Ein Herzschlag, der nicht ankommt, zeigt keine Fehlermeldung. Der Wechsel des Graphen lässt die Sitzung danach nur auf dem neuen Graphen stehen.
- Die Frage gilt je Graph. Sie nennt nur die Sitzung, die das betroffene Stück angefasst oder geschrieben hat. Verwerfen schließt die Frage dieses Graphen.
- Ein Speichern, dessen Antwort ausbleibt, gilt nur als gelungen, wenn der nachgelesene Stand den gesendeten Patch enthält.
- Ein Cursor, der einer fremden Ziehbewegung folgt, gehört nicht zu dieser Änderung.

## Capabilities

### New Capabilities

- `wiring-presence`: Sitzungen von Browsern und MCP auf einem Graphen, ihre Anzeige auf der Fläche und das Ablaufen einer Sitzung.

### Modified Capabilities

- `graph-editor`: Fremde Speicherung lädt die Fläche nach. Die Frage erscheint nur bei einem überlappenden unsauberen Entwurf. Ein Reload gilt nur für die Fläche. Ein Filter bleibt stehen.

## Impact

- Ereignisstrom `/api/events` und der Verdrahtungs-Tab (`GraphWorkspace`).
- MCP-Schreibwerkzeuge für Graphen melden eine Sitzung, ohne das Token preiszugeben.
- Bestehende Generationsprüfung und `expected_generation` bleiben. Presence ersetzt sie nicht.
- Keine Konten, keine neue Datenbank. Sitzungen leben im Speicher des Daemons und im Browser.
