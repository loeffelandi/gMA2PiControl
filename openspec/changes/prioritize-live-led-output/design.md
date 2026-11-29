# Design

## Context

Siehe proposal.md – Why. Ist-Stand in `ma2pi/feedback/service.py`:

- `_outbox[device]` ist ein einziges Dict `Note/Kanal → Zustand`. `pump()`
  nimmt immer den ältesten Eintrag (`next(iter(...))`) und hält pro Gerät den
  Abstand `frame_interval_ms` (ENC: 20 ms) ein.
- `_queue_refresh` reiht eine ganze Bank per `setdefault` ein, aber nur, wenn
  `_outbox[device]` leer ist. `_apply` und `_queue_dark` schreiben echte
  Änderungen in dasselbe Dict. Ist der Schlüssel schon drin, behält er seine
  Position; sonst landet er hinter allen Auffrisch-Frames (bis zu
  14 × 20 ms ≈ 280 ms Verzug).
- Das Terminal-Log in `StatusPage.svelte` zeigt `snapshot.activity.entries`
  ungefiltert; der Ring im Browser (`LOG_RING`) spiegelt den des Daemons (`MAX_LOG`).

## Goals / Non-Goals

**Goals:**

- Echte LED-Änderungen warten höchstens einen Frame-Abstand, egal wie viele
  Auffrisch-Frames anstehen.
- Auffrischen bleibt generisch über `refresh_interval_ms` je Profil, ohne
  Sonderfall für den ENC.
- Der Bediener kann das Terminal-Log nach Gerät und Richtung eingrenzen.

**Non-Goals:**

- Kürzere Latenz durch das Polling (`[feedback] interval_ms`) selbst.
- Erkennen der angezeigten Bank aus Eingaben am Gerät.
- Serverseitige Filter oder neue API-Parameter für das Log.

## Decisions

### D1: Zwei Warteschlangen je Gerät statt Prioritätsfeld

`ExecutorFeedback` bekommt neben `_outbox` ein `_refresh_out: dict[str,
dict[key, LedState]]`. `pump()` wählt pro Gerät:

1. den ältesten Eintrag aus `_outbox[device]`, sonst
2. den ältesten aus `_refresh_out[device]`.

Abstand, Stau-Erkennung, Präambel und `_last`-Pflege bleiben für beide gleich.
`_queue_refresh` füllt nur noch `_refresh_out` und reiht eine neue Runde ein,
sobald `_refresh_out[device]` leer und das Intervall fällig ist. `_apply` und
`_queue_dark` entfernen beim Einreihen einer echten Änderung den Eintrag
derselben LED aus `_refresh_out`. Die bisherige Regel in `_apply` (ein
wartender Frame mit veraltetem Zustand wird bei unveränderter Antwort
verworfen) gilt nur noch für `_outbox`; die Auffrisch-Warteschlange bleibt
davon unberührt. `_reset_device` und `_clear_output` leeren beide.

*Alternativen:* Ein Dict mit Prioritätsflag pro Eintrag (Pumpe müsste suchen,
Reihenfolge schwerer zu testen); `move_to_end` bzw. Einfügen am Anfang des
bestehenden Dicts (Python-Dicts können nicht vorn einfügen, Umbauen pro
Änderung ist O(n) und unübersichtlich). Verworfen.

*Folge:* Bei Dauerlast an echten Änderungen verhungert die Auffrischung. Das
ist gewollt: Solange echte Änderungen fließen, ist das LED-Bild ohnehin aktuell.

### D2: Filter nur in der Anzeige, ohne Persistenz

`StatusPage.svelte` hält `deviceFilter` (`''` = Alle) und `directionFilter`
(`'' | 'rx' | 'tx'`) als lokalen Zustand und leitet die angezeigte Liste per
`$derived` aus `snapshot.activity.entries` ab und zeigt davon nach dem Filtern
höchstens die letzten `LOG_LIMIT = 100` Einträge. Der Ring (Daemon `MAX_LOG`,
Browser `LOG_RING`) ist dafür auf 1000 Einträge vergrößert, damit ein Filter
auch ältere Einträge erreicht. Gerätefilter: `<select>` mit „Alle“ plus der sortierten Menge aus
Gerätekennungen im Log und `detectedDevices`. Richtungsfilter: drei Knöpfe
(Alle, RX, TX) im Kopf des Terminals, im Stil der bestehenden Legende. Das
Auto-Scrollen hängt an der letzten *angezeigten* Sequenznummer. Ein
gewähltes Gerät bleibt in der Auswahl, auch wenn es aus dem Ring fällt, damit
der Filter nicht von selbst umspringt. Die Auswahl wird nicht gespeichert und
steht nach einem Neuladen wieder auf „Alle“.

*Alternativen:* Filter serverseitig im Snapshot/Event (mehr API, bringt bei
100 Einträgen nichts); Speichern in `localStorage` (bei einem Diagnose-Log
eher verwirrend, wenn nach Tagen ein Filter aktiv ist). Verworfen.

## Risks / Trade-offs

- [Risiko] Auffrischung kommt bei sehr viel Bewegung in der MA (z. B. Chaser
  über viele Executoren) kaum zum Zug → Bankwechsel wird später sichtbar.
  *Mitigation:* akzeptiert, siehe D1; Live-Test mit laufendem Chaser.
- [Trade-off] Der Ring hält 1000 Einträge, angezeigt werden nach dem Filter die
  letzten 100. Seltene Geräte können bei aktivem Filter dennoch weniger als 100
  Zeilen zeigen, wenn sie im Ring seltener vorkommen.

## Migration Plan

1. Code und Tests umsetzen, Web-Build erzeugen, wie bisher auf den Pi deployen.
   `refresh_interval_ms` bleibt dabei zunächst `0`.
2. Live-Test am ENC mit `refresh_interval_ms = 1500` in der Pi-Konfiguration:
   Executor-Wechsel folgen ohne spürbaren Verzug, Bankwechsel am Gerät zeigen
   nach spätestens rund 1,5 s die richtigen Farben, keine Stau-Warnung, Log
   filtert nach Gerät und Richtung.
3. Danach `refresh_interval_ms = 1500` in `config.toml` und der Golden-Datei
   übernehmen.
4. Rollback: `refresh_interval_ms = 0` in der Pi-Konfiguration genügt, um die
   Auffrischung abzuschalten; sonst vorherige Python-Dateien aus dem Backup
   unter `/opt/ma2pi` zurückkopieren.
