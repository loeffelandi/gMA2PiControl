# Design

## Context

Siehe `proposal.md` für den Anlass. Heute stehen die Texte an drei Stellen:
fest in den Svelte-Komponenten und in `web/src/lib/settings/` (unter anderem
`layout.ts` und `leds.ts`), als `label`/`help` der `FieldSpec`- und
`NodeType`-Kataloge, und als `detail` der JSON-Fehler. `label` und `help` sind
Zeichenketten; Clients ohne Sprach-Header, die Tests und der MCP-Server lesen
sie so. `web/index.html` setzt `lang="de"`. jsdom meldet als Browser-Sprache
`en-US`, die bestehende Testsuite erwartet Deutsch.

## Goals / Non-Goals

**Goals:**

- Eine Auflösung, die gespeicherte Wahl, Browser-Liste und Deutsch-Fallback
  in dieser Reihenfolge anwendet und für sich testbar ist.
- Dieselben Katalog- und Fehlerverträge wie heute, nur mit gewählter Sprache.
- Vollständigkeit: jede veröffentlichte Bezeichnung hat einen englischen Text,
  und jeder Wörterbuch-Schlüssel existiert in beiden Sprachen.

**Non-Goals:**

- Keine dritte Sprache, keine Übersetzung von Logs, MCP-Werkzeugtexten,
  Dokumentation oder vom Benutzer geschriebenen Namen.
- `label` bleibt eine Zeichenkette. Die Antwort trägt nicht beide Sprachen.

## Decisions

### Wörterbücher ohne neue Bibliothek

Die Oberfläche bekommt ein kleines Modul mit zwei Wörterbüchern und einer
Funktion, die den Schlüssel in der aktiven Sprache nachschlägt. Der Daemon
behält die deutschen Katalogtexte als Quelle und legt Englisch daneben, Schlüssel
ist der Feldpfad bzw. Knotentyp plus Anschluss- oder Parametername.

Eine i18n-Bibliothek würde nur die Oberfläche abdecken. Die Kataloge und
Fehlertexte lägen weiter im Daemon, und die Vitest-Suite müsste ein
Compiler-Plugin mitziehen. Zwei explizite Wörterbücher bleiben im bestehenden
Build und machen fehlende Schlüssel zu einem Testfehler.

Fehlt zur Laufzeit ein englischer Eintrag, gilt der deutsche Text. Der
Vollständigkeitstest lässt diesen Fall im Katalog und in den Wörterbüchern
nicht zu.

### Sprache nur am Rand

Die Auflösung liest zuerst den gespeicherten Wert `ui.language` (`de` oder
`en`), dann die Browser-Liste, dann Deutsch. Regionale Varianten zählen über
den Hauptteil. Der Wähler ist ein natives `select` mit den Optionen „Deutsch“
und „English“, beschriftet in der aktiven Sprache („Sprache“ / „Language“). Er
steht in der Kopfzeile, auf der PIN-Sperre und auf der Seite bei fehlender
Verbindung. Eine Wahl schreibt `ui.language`, setzt `document.documentElement.lang`
und schaltet die Wörterbücher sofort um.

`ApiClient` sendet bei jedem Aufruf `Accept-Language` mit der aktiven Sprache.
Der Daemon nimmt die erste Sprachangabe im Header, deren Hauptteil `de` oder `en`
ist, in der geschriebenen Reihenfolge, und ignoriert Qualitätswerte. Ohne Treffer
bleibt Deutsch. Nach einem Wechsel lädt die Oberfläche Schema und Knotenkatalog
neu. Feldwerte und Entwürfe bleiben, weil sie keine Texte sind.

Fehler-`detail` werden an der HTTP-Grenze übersetzt. Die Ausnahme behält ihren
deutschen Satz für Logs und bestehende Prüfungen; die Antwort wählt den Satz
über den Fehlercode und, wo der Wortlaut vom Fall abhängt, über eine
Nachrichtenkennung. Platzhalter wie die Wartezeit oder ein Feldpfad werden
eingesetzt, der `error`-Code bleibt.

### Bestehende Tests bleiben deutsch

`web/src/test-setup.ts` setzt vor jedem Test `ui.language` auf `de` und entfernt
den Schlüssel danach. jsdom würde sonst über `en-US` die ganze Suite auf
Englisch drehen. Prüfungen der Auflösung rufen die reine Funktion mit einer
übergebenen Sprachliste auf. Englische Komponententests setzen den Schlüssel
im Test selbst auf `en`.

Daemon-Tests ohne Header bleiben deutsch. Neue Fälle senden `Accept-Language: en`.

### Farbnamen und Helligkeitsstufen

`leds.ts` wählt die Palettennamen und die Ableitung (Dunkel/Hell bzw. Dark/Light)
nach der aktiven Sprache. Die in `config-ui` festgelegten Paare gelten wörtlich,
unter anderem Grün/Green, Dunkelgrün/Dark green, Rosa/Pink, Hellorange/Light orange,
eigene Farbe/custom color, und aus/gedimmt/hell gegen off/dimmed/bright.
Gespeichert wird weiter der Index bzw. 0–127.

## Risks / Trade-offs

- [Ein neuer Katalogtext vergisst Englisch] → Vollständigkeitstest über alle
  veröffentlichten `label`/`help` und Anschlussbezeichnungen. Laufzeit fällt
  auf Deutsch zurück, statt die Antwort zu verweigern.
- [Ein `detail` aus `str(exc)` bleibt deutsch] → Die HTTP-Grenze übersetzt über
  den Fehlercode. Ein Test stellt je Fehlercode mindestens einen englischen
  Wortlaut fest; die beiden PIN-Fälle aus der Spec sind die Vorlage.
- [Schema-Wechsel verwirft einen offenen Entwurf] → Neu geladen werden nur
  Bezeichnung und Hilfe. Werte und Generationszähler bleiben.
- [Kurzes Deutsch, bevor das Modul die Sprache setzt] → `index.html` enthält
  keinen sichtbaren Text. Die erste gerenderte Oberfläche setzt `lang` in
  demselben Durchlauf wie die Wörterbücher.

## Migration Plan

Kein Datenumzug. Ein Browser ohne `ui.language` folgt ab dem nächsten Laden
der Browser-Sprache; wer bisher Deutsch gesehen hat und Englisch im Browser
führt, sieht Englisch, bis er Deutsch wählt. Zurücknehmen heißt, die Wörterbücher
und den Header zu entfernen: die API antwortet dann wieder immer deutsch.

## Open Questions

Keine. Die festgelegten englischen Wortlaute stehen in den Specs; weitere
Formulierungen dürfen beim Umsetzen gewählt werden, solange beide Sprachen
denselben Schlüssel haben und die genannten Sätze wörtlich gelten.
