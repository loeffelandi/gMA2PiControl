# Deploy

The Pi is updated from the LAN. It does not clone or pull from GitHub, so a
show network without internet can still take an update. The committing
machine pushes `main` over SSH to whichever Pi `./deploy/push.sh` was pointed
at. A hook on that Pi checks the commit out and runs `deploy/install.sh`.

Runtime config stays on the Pi. `install.sh` never overwrites
`/var/lib/ma2pi/config.toml`, the password file, or an existing
`profiles.d/*.toml` (learned notes live there).

## Layout on the Pi

| Path | Role |
| --- | --- |
| `~/gMA2PiControl.git` | Bare repo in the SSH user's home. `receive.denyCurrentBranch=ignore`, because `main` stays checked out in the work tree; the hook resets that tree after the push. |
| `~/gMA2PiControl` | Work tree of that repo, created by the hook. Do not edit it on the Pi; the next deploy runs `git reset --hard`. |
| `/opt/ma2pi/app` | What `ma2pi.service` runs. `install.sh` copies the work tree here. |
| `/var/lib/ma2pi` | Config, password, learned profiles, backups. Not part of the deploy. |

## SSH target

`./deploy/push.sh` is not tied to one machine. When `MA2PI_HOST` or
`MA2PI_SSH_KEY` is unset, a terminal asks:

- SSH target, as `user@host`
- path of the private key (`~` is expanded)

A run without a terminal stops and names the missing variable. A gitignored
`.env` in the repo root is loaded first; variables already set in the
environment win. Set both to skip the questions:

```bash
export MA2PI_HOST=user@192.0.2.10
export MA2PI_SSH_KEY=~/.ssh/id_ed25519
./deploy/push.sh
```

The bare repo and the work tree sit in that SSH user's home
(`~/gMA2PiControl.git` and `~/gMA2PiControl`). Override the paths with
`MA2PI_BARE` and `MA2PI_WORKTREE`. The script points the local `pi` remote at
the chosen target on every run.

The hook runs `sudo --non-interactive`, then `sudo --stdin` when a password
is available. `./deploy/push.sh` loads that password from the macOS login
keychain (service `gMA2PiControl-deploy`, account `sudo`) into
`MA2PI_SUDO_PASSWORD` for the one process, then unsets it. A value already
set in the environment wins. Passwordless sudo does not need the item.

## Update from the dev machine

The web build is committed (`web/dist`). The Pi does not run Node, and
`install.sh` does not contact PyPI. It reinstalls the local package into the
existing virtualenv (`--no-index --no-deps`) when that venv can import
setuptools. Without setuptools the copied tree under `/opt/ma2pi/app` is what
the service runs, and the installer leaves the package metadata in
site-packages unchanged. A brand-new venv without `aiohttp`, `tomlkit` and
`websockets` stops and prints the one-time command
`pip install "<app>" "setuptools>=68"`, which needs a network.

```bash
cd web && npm run build && npm run check:offline
# commit the source and web/dist on main
./deploy/push.sh
```

On a terminal the script asks for `user@host` and the private key unless
`MA2PI_HOST` and `MA2PI_SSH_KEY` are already set. It refuses a dirty tree and a `HEAD` that is not `main` or that
lacks `web/dist/index.html`. It creates the bare repo on first use, moves a
pre-git `~/gMA2PiControl` aside (name ends in `.pre-git-<time>`), copies
`deploy/post-receive` into the bare repo, and pushes `HEAD:main`.

If `sudo` on the Pi asks for a password, the hook reads
`MA2PI_SUDO_PASSWORD` from the environment of that one run, feeds it to
`sudo` on standard input, and drops it afterwards. `./deploy/push.sh` fills
the variable from the login keychain when it is empty. The password is not
written into the repo, the Pi checkout, or a config file. Passwordless
`sudo` keeps working without the keychain item.

The hook then:

1. Checks out `main` into `~/gMA2PiControl`.
2. Runs `sudo deploy/install.sh` from that checkout.
3. Restarts `ma2pi.service`.
4. Waits until `http://127.0.0.1:8080/api/health` returns, then writes that commit to `~/gMA2PiControl/.deployed-rev`.

`git push` itself stays successful even when the hook fails, because the ref is already updated. `deploy/push.sh` checks the stamp and exits non-zero when it is missing or differs.

## Rollback

The Pi remote is a deploy target, not GitHub. To put an older commit back:

```bash
git push --force-with-lease pi <commit>:main
```

Do not force-push `origin`. Confirm health in the hook output.

## Agents

Follow this and nothing else.

- Do not `tar` or `scp` the tree onto the Pi. macOS adds `._*` sidecar files;
  those landed in `profiles.d` before and the service crashed on them
  (`UnicodeDecodeError` while reading TOML).
- Do not `git pull` GitHub on the Pi.
- Do not edit `~/gMA2PiControl` on the Pi or `/opt/ma2pi/app` by hand.
- Do not overwrite `/var/lib/ma2pi`.
- A UI change is not deployed until `web/dist` is rebuilt, committed, and
  `./deploy/push.sh` prints that `/api/health` answered.
- Push only `main`. Merge first if the work is on another branch.
