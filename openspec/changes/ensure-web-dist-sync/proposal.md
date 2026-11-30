# Proposal

## Why

Das committed `web/dist` driftet gegen `web/src` (HEAD änderte `api.ts` ohne
Dist-Rebuild); der Installer shipt das committed Bundle. AGENTS.md verlangt
„commit web/dist with the source", aber nichts erzwingt es: CI baut frisch und
vergleicht das Ergebnis nie mit dem committed Stand. Eine frische Installation
kann dadurch eine veraltete Oberfläche zeigen.

## What Changes

- CI-Step: nach `npm run build` prüfen, dass das committed `web/dist` dem
  frischen Build entspricht (`git diff --exit-code web/dist`); Drift lässt die
  CI fehlschlagen.
- `web/dist` aus den committed Sources neu bauen (HEAD-Drift bereinigen).

## Capabilities

### New Capabilities

_Keine._

### Modified Capabilities

- `config-ui`: neues Requirement „Konsistentes Web-Bundle" (ADDED) — committed
  Dist muss zum frischen Build der committed Sources passen; die CI prüft das.

## Impact

- `.github/workflows/ci.yml` (web-Job: Build + Diff-Guard).
- `web/dist` (Rebuild).
- Keine API-/Daemon-Änderung; ADR-0011 (Dist committed, Offline-Install) bleibt.