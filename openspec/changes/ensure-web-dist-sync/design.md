# Design

## Context

ADR-0011: `web/dist` wird committed und mit ausgeliefert (Offline-Install, kein
Node auf dem Pi). `install.sh` kopiert das committed Dist. CI baut frisch
(`npm run build`) und prüft offline (`check:offline`), vergleicht aber nicht mit
dem committed Dist. HEAD `742776d` änderte `api.ts` ohne Rebuild.

## Goals / Non-Goals

**Goals:**

- Drift wird in der CI erkannt; das committed Dist ist aktuell.

**Non-Goals:**

- Dist nicht mehr committen (ADR-0011 bleibt); kein Node auf dem Pi.

## Decisions

### D1: CI-Guard per Build + git diff

Nach `npm run build` ein Schritt „Dist sync" mit `git diff --exit-code web/dist`
(bzw. `git status --porcelain web/dist`). Schlägt bei Drift fehl.

*Alternativen:* Pre-commit-Hook — verworfen; die CI ist das Gate
(Branch-Protection-Check „ci").

### D2: Rebuild aus committed Sources, dirty-tree-sicher

Dist aus HEAD bauen (temporärer Worktree, falls der Tree dirty ist), damit
uncommitted Parallel-Arbeit nicht ins Bundle wandert. Aktuell ist der Tree
sauber → direkt bauen; künftig Worktree nutzen.

## Risks / Trade-offs

- [Risk] Build nicht reproduzierbar (Hash-Drift durch Umgebung) → `npm ci` mit
  gepinnter Lockfile; CI nutzt Node 22 wie lokal.

## Migration Plan

CI-Guard ergänzen; Dist neu bauen und committen; ab dann jeder Src-Commit mit
Dist. Rollback: vorherige Assets aus dem Backup unter `/opt/ma2pi`.