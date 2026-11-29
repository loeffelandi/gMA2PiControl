# Design

## Context

Siehe proposal.md – Why. Ist-Stand: Das Terminal-Log in `StatusPage.svelte`
zeigt `snapshot.activity.entries` ungefiltert; der Ring im Browser (`LOG_RING`)
spiegelt den des Daemons (`MAX_LOG`).

Die frühere Entscheidung zu zwei LED-Warteschlangen und Auffrisch-Vorrang ist
mit dem Change `software-device-banks` (Entfernen des Auffrischens) hinfällig und
gehört nicht mehr zu diesem Change.

## Goals / Non-Goals

**Goals:**

- Der Bediener kann das Terminal-Log nach Gerät und Richtung eingrenzen.

**Non-Goals:**

- Serverseitige Filter oder neue API-Parameter für das Log.
- Änderungen am LED-Feedback oder an `refresh_interval_ms`.

## Decisions

### D1: Filter nur in der Anzeige, ohne Persistenz

`StatusPage.svelte` hält `deviceFilter` (`''` = Alle) und `directionFilter`
(`'' | 'rx' | 'tx'`) als lokalen Zustand und leitet die angezeigte Liste per
`$derived` aus `snapshot.activity.entries` ab und zeigt davon nach dem Filtern
höchstens die letzten `LOG_LIMIT = 100` Einträge. Der Ring (Daemon `MAX_LOG`,
Browser `LOG_RING`) ist dafür auf 1000 Einträge vergrößert, damit ein Filter
auch ältere Einträge erreicht. Gerätefilter: `<select>` mit „Alle“ plus der
sortierten Menge aus Gerätekennungen im Log und `detectedDevices`.
Richtungsfilter: drei Knöpfe (Alle, RX, TX) im Kopf des Terminals, im Stil der
bestehenden Legende. Das Auto-Scrollen hängt an der letzten *angezeigten*
Sequenznummer. Ein gewähltes Gerät bleibt in der Auswahl, auch wenn es aus dem
Ring fällt, damit der Filter nicht von selbst umspringt. Die Auswahl wird nicht
gespeichert und steht nach einem Neuladen wieder auf „Alle“.

*Alternativen:* Filter serverseitig im Snapshot/Event (mehr API, bringt bei
100 Einträgen nichts); Speichern in `localStorage` (bei einem Diagnose-Log
eher verwirrend, wenn nach Tagen ein Filter aktiv ist). Verworfen.

## Risks / Trade-offs

- [Trade-off] Der Ring hält 1000 Einträge, angezeigt werden nach dem Filter die
  letzten 100. Seltene Geräte können bei aktivem Filter dennoch weniger als 100
  Zeilen zeigen, wenn sie im Ring seltener vorkommen.

## Migration Plan

1. Web-Build erzeugen und auf den Pi deployen.
2. Live-Test: Terminal-Log filtert nach Gerät und Richtung.
3. Rollback: vorherige Web-Assets aus dem Backup unter `/opt/ma2pi` zurückkopieren.
