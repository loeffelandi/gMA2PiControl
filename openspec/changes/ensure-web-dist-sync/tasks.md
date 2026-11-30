# Tasks

## 1. CI-Guard

- [x] 1.1 `ci.yml` web-Job: nach dem Build ein Schritt „Dist sync" mit
  `git diff --exit-code web/dist`. Prüfen: lokal simulierter Drift schlägt fehl,
  synchroner Stand ist grün.

## 2. Dist aktualisieren

- [x] 2.1 `web/dist` aus committed HEAD bauen (`npm ci && npm run build &&
  npm run check:offline`), dirty-tree-sicher (Worktree falls nötig). Prüfen:
  `git diff web/dist` zeigt nur die erwartete Build-Änderung; das Bundle enthält
  die aktuellen Einstellungen.
- [ ] 2.2 Dist committen (AGENTS.md-Regel „dist with source"). Prüfen:
  `git status` sauber, `HEAD:web/dist/index.html` existiert (push.sh-Guard).

## 3. Integration

- [x] 3.1 Volle Web-Suite grün. Prüfen: `npm run check`, `npm test`,
  `npm run check:offline`.

## Workflow follow-up

- Change archivieren und die Haupt-Spec `config-ui` prüfen.