# Proposal

## Why

Die Weboberfläche ist fest auf Deutsch: Texte stehen in den Svelte-Komponenten,
im Konfigurationskatalog und im Knotenkatalog. Wer den Browser auf Englisch
eingestellt hat, bekommt dieselbe deutsche Oberfläche. Eine zweite Sprache mit
einer Wahl, die ohne gespeicherte Entscheidung der Browser-Sprache folgt, macht
die Oberfläche für gemischte Setups nutzbar, ohne die deutsche Bedienung zu ändern.

## What Changes

- Die Oberfläche spricht Deutsch und Englisch. Ein Sprachwähler schaltet sofort
  um und merkt sich die Wahl in diesem Browser.
- Ohne gespeicherte Wahl gilt die erste Browser-Sprache, deren Hauptteil `de`
  oder `en` ist (`en-GB` zählt als Englisch, `de-AT` als Deutsch). Trifft keine
  zu, bleibt Deutsch.
- Produkttexte der Oberfläche, Katalog-Labels und -Hilfen, Anschlussbezeichnungen,
  abgeleitete Farbnamen und die `detail`-Texte der HTTP-Fehler folgen der
  gewählten Sprache. Gespeicherte Werte, Kennungen und vom Benutzer geschriebene
  Namen bleiben unverändert.
- Fehlt eine Sprachangabe oder ist sie nicht `de` oder `en`, antwortet die API
  weiter auf Deutsch.

## Capabilities

### New Capabilities

- `ui-locale`: Sprachauflösung, Sprachwähler und welche sichtbaren Texte der
  gewählten Sprache folgen.

### Modified Capabilities

- `signal-graph`: Anschlussbezeichnungen und Hilfesätze sind nicht mehr fest
  deutsch, sondern in der angefragten Sprache; ohne Sprachangabe bleiben sie
  deutsch. Kennungen bleiben die Grundlage von Leitungen und TOML.
- `config-ui`: Paletten- und abgeleitete Farbnamen sowie die Helligkeitsstufen
  folgen der aktiven Sprache. Gespeichert bleibt der Index bzw. der Wert 0–127.

## Impact

- Frontend: alle fest eingebauten Oberflächentexte, `web/index.html` (`lang`),
  Kopfzeile, PIN-Sperre und die Seite bei fehlender Verbindung. Farbnamen in
  `web/src/lib/settings/leds.ts`.
- Daemon: `GET /api/config/schema`, `GET /api/graph/nodes` und die `detail`-Felder
  der JSON-Fehler. Bestehende Clients ohne Sprach-Header sehen Deutsch.
- Nicht betroffen: vom Benutzer vergebene Titel und Gerätenamen, TOML-Schlüssel,
  Logs, MCP-Werkzeugtexte, Dokumentation und weitere Sprachen außer Deutsch und
  Englisch.
