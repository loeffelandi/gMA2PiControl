# Agents

## Notes

Write commit messages, pull request titles and bodies, and GitHub release notes in English. Say why in a sentence or two. Code, specs, and docs stay in the language they already use.

```
Report package version 1.1.0 so the CLI, API, and MCP name the release.
```

## Deploy

The Pi has no reliable path to the internet. Ship from this checkout over SSH.
Read [docs/deploy.md](docs/deploy.md) before deploying. Do not invent another path.

1. If `web/` changed: `cd web && npm run build && npm run check:offline`, then commit `web/dist` with the source.
2. Commit on `main`. The working tree must be clean.
3. Run `./deploy/push.sh`.

That pushes `main` to the bare repo in the SSH user's home (`~/gMA2PiControl.git`). The script asks for `user@host` and the private key unless `MA2PI_HOST` and `MA2PI_SSH_KEY` are set. The hook checks out `~/gMA2PiControl`, runs `sudo deploy/install.sh`, restarts `ma2pi.service`, and waits for `/api/health`. `deploy/push.sh` exits non-zero unless `~/gMA2PiControl/.deployed-rev` is the commit just pushed. A green `git push` alone is not a finished deploy.

Do not tar or scp the tree to the Pi. Do not `git pull` from GitHub on the Pi. Do not edit the Pi checkout or `/opt/ma2pi/app` by hand. Do not touch `/var/lib/ma2pi` (config, password, learned profiles).
