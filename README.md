# GrannyPI

Raspberry Pi daemon that maps a **Cherry G86-63400**, **ASL MK2 E4B3** and
**MIDICRAFT** controllers (ENC, PUSH², FADE², TURN², MIX², SPOT) to
**grandMA2 onPC** over the Web Remote WebSocket. Assignments live in a web UI;
executor state is mirrored back to controller LEDs. Optional RTP-MIDI remotes
make Store/Assign work like console keys. OSC runs both ways: incoming
messages become MSC or a command line, and the console's MSC goes back out
as OSC.

![Status page](docs/screenshots/status.png)

## How it works

```
Cherry ── evdev ─┐
ASL ─────┐       ├─→ InputEvent → MappingEngine → Ma2Client → onPC (WebSocket)
MIDICRAFT┴ MIDI ─┘                 (+ graphs)      (queue, rate limit)
         ▲                                              │
         └──── LED frames ← executor poll ──────────────┘
```

Python 3.13 asyncio; package name `ma2pi`. OSC is optional; see [OSC](#osc).

```
QLab / OSC ── UDP 8000 ─→ MSC or command line ──→ onPC
onPC MSC out ── UDP 6005 ─→ OSC ──→ targets
```

## Wiring engine

A direct assignment stays on the Devices page: one control, one hardkey or
executor. The wiring engine is the layer for everything else. It is a signal
graph of typed nodes and wires. The graph on the Wiring page is the graph that
runs. Exactly one graph is active. The others stay in the file until you
activate them.

The engine sits in front of the mapping and reads the same events. A control
node can consume a control, so the mapping no longer sees it, or a
default-assignment node can hand that event back. Effects leave through the
same guarded paths as a normal assignment: hardkeys, playback, encoders, LEDs.
Keys do not stick, and each output is rate-limited.

Signals are on/off, pulse, encoder steps, and number. A wire only connects two
ports of the same type. A loop is allowed only through a state node, which
reads the value from the previous pass.

From those pieces you build, without changing Python:

* a second hardkey on a button while a layer key is held
* a mode that toggles, lights an LED, and publishes a named signal for the rest of the graph
* an executor's running state mirrored to a controller LED
* a bank change from a modifier plus a key, while the key keeps its normal assignment the rest of the time
* timers, compares, scales, value tables, command lines, and encoder targets

The editor has a canvas and a list with the same edits. The palette is the node
catalog. Templates insert a finished fragment (layer key, mode with LED,
executor LED, bank via modifier) as ordinary nodes and wires. The inspector
edits parameters and lists open points. Undo and redo stay local until Save,
and saving does not restart the service. On the graph that is running, live
values fill active wires and flash each pulse.

The built-in standard graph already wires screen mode, the ASL mode, fine and
nipple LEDs, and bank selection. Changing a value in the inspector writes the
matching setting. Changing nodes or wires saves the graph as `standard`, and
that stored graph replaces the built-in logic. Resetting it brings the built-in
graph back.

![Wiring editor, standard graph filtered to screen mode](docs/screenshots/wiring.png)

The TOML for a layer key is in [Configuration](#configuration). Node types,
ports, and limits: [docs/configuration.md](docs/configuration.md#wiring-with-toml-signal-graphs)
and `GET /api/graph/nodes`.

## MCP server

The same process serves an MCP endpoint at `POST /mcp`, so an agent can help
with both jobs: the assignment of a control, and the wiring of a graph. It
reads devices, controls and hardkey names, shows what a control does on a
bank, and checks an assignment or a graph before anything is written. Reading
and checking are always on. Saving stays off until you allow it.

With saving on, the agent may set or clear a control's assignment, and may
save, activate or delete a graph. It cannot replace the built-in standard
graph, and it cannot change devices, profiles, banks or credentials through
MCP. A free grandMA2 command line stays off until `mcp.allow_commands` is on
as well.

**Settings → AI access (MCP)** shows the URL and a Cursor snippet. A token of
at least 16 characters is sent as `Authorization: Bearer …`. With the web PIN
on and no token, `/mcp` answers 401. Tool list and the two workflows:
[docs/mcp.md](docs/mcp.md).

## OSC

OSC 1.0, both directions, off until you enable them on the OSC page. Saving
does not restart the service. Keys and console setup:
[docs/configuration.md](docs/configuration.md).

**In.** The Pi listens on UDP port 8000. QLab and cue-number messages become
grandMA2 Ethernet MSC, sent to the console (port 6004 by default). With MSC
In set to Ethernet, a Go from QLab runs the cue. Exec.Page reads the executor
from the address (`/exec/5.1/cue/12/start`). Cue mode expects `/cue/12/start`
and the console's default executor. Extra rows can run a Web Remote command
line; they do nothing until command lines are allowed.

**Out.** The Pi listens for the console's Ethernet MSC (port 6005 by default)
and sends OSC to every listed target, including a broadcast address. Every
Go, Stop and Off is translated into the QLab or cue dialect. A row can
replace Go on one executor with a single address, for example Executor 11.2
sends `/panic`.

![OSC page: input becomes MSC or a command line, console MSC becomes OSC](docs/screenshots/osc.png)

## Hardware

| Device | Backend | Notes |
| --- | --- | --- |
| Cherry POS G86-63400EUADAA | `evdev` | Full MA hardkey surface |
| ASL MK2 E4B3 | `midi` | 4 encoders + buttons, mode/Fine/Nipple LEDs |
| MIDICRAFT ENC / PUSH² / FADE² / TURN² / MIX² / SPOT | `midi` | Banks, learn mode, RGB executor LEDs (`midicraft-v2`) |

![Cherry G86 layout](docs/screenshots/cherry-g86.jpg)

## Requirements

* Raspberry Pi OS Trixie / Debian 13 (systemd + udev)
* Python **3.13** + `python3-venv`
* grandMA2 onPC with Web Remote enabled
* System user `ma2pi` (created by the installer)
* NetworkManager + Polkit for the Network page

```bash
sudo apt update
sudo apt install python3 python3-venv udev systemd network-manager polkitd
```

## Install

```bash
git clone <repository> ~/GrannyPI
cd ~/GrannyPI
sudo deploy/install.sh
```

On the console itself the checkout is not cloned from GitHub. The dev machine
pushes `main` over SSH; see [docs/deploy.md](docs/deploy.md).

Idempotent. Installs to `/opt/ma2pi`, enables `ma2pi.service`, never overwrites
`/etc/ma2pi/config.toml` or `/etc/ma2pi/ma2pi.password`.

1. Edit `/etc/ma2pi/config.toml` (host, user, devices).
2. Put the onPC password in `/etc/ma2pi/ma2pi.password`.
3. Check and dry-run:

   ```bash
   sudo -u ma2pi /opt/ma2pi/.venv/bin/python -m ma2pi \
       --config /etc/ma2pi/config.toml --check-config
   sudo -u ma2pi /opt/ma2pi/.venv/bin/python -m ma2pi \
       --config /etc/ma2pi/config.toml --dry-run
   ```

4. Start: `sudo systemctl restart ma2pi.service` · `journalctl -u ma2pi -f`
5. Open `http://<pi>:8080/`

Shutdown cleanly via **Settings → Shut down Pi** or the Cherry chord
(MA + Off held, Please twice). Do not yank power while writing.

## Configuration

Full reference: **[docs/configuration.md](docs/configuration.md)**.  
Shipped example: [`config.toml`](config.toml) + [`profiles.d/`](profiles.d).

Profiles can live as one file each:

<!-- check-config: main -->
```toml
profiles_dir = "profiles.d"   # relative to the directory of config.toml
```

Second device of the same MIDICRAFT model (own profile, own note map):

<!-- check-config: profile-file midicraft-enc-2.toml -->
```toml
# profiles.d/midicraft-enc-2.toml  ->  profile "midicraft-enc-2"
[profile]
bank_count = 16
control_groups = [
  { prefix = "mc2_click",   kind = "button",  count = 5, label = "B{n}" },
  { prefix = "mc2_fader",   kind = "fader",   count = 5, label = "F{n}" },
  { prefix = "mc2_encoder", kind = "encoder", count = 5, label = "E{n}" },
]

[[profile.banks]]
number = 1
notes = { 55 = "mc2_click_1", 60 = "mc2_encoder_1", 70 = "mc2_fader_1" }

[layout]
columns = 5

[[layout.rows]]
cells = [{ control = "mc2_encoder_{n}", label = "E{n}", color = "blue", count = 5 }]
```

Layered second assignment via signal graph (also editable under **Wiring**):

<!-- check-config: graph -->
```toml
[graph]
active = "layers"

[graphs.layers]
title = "Second assignment by layer key"

[graphs.layers.nodes.key]
type = "input.control"
control = "asl_click_1"
consume = true

[graphs.layers.nodes.layer]
type = "input.control"
control = "asl_click_2"

[graphs.layers.nodes.switch]
type = "route.switch"
signal = "bool"
outputs = 2

[graphs.layers.nodes.first]
type = "ma.hardkey"
hardkey = "FIX"

[graphs.layers.nodes.second]
type = "ma.hardkey"
hardkey = "SET"

[graphs.layers.wires]
"switch.in" = "key.held"
"switch.select" = "layer.held"
"first.in" = "switch.out0"
"second.in" = "switch.out1"
```

## Web UI

English or German at `http://<pi>:8080/` (language menu, top right). PIN
optional (`[web]`). Same-origin, offline build, no CDN.

![Devices page, Cherry G86 surface](docs/screenshots/devices.png)

| Page | Role |
| --- | --- |
| Status | Connection, devices, activity |
| MA2 | Host / credentials |
| OSC | OSC in (MSC or command line) and OSC out (console MSC) |
| Network | Wired IPv4 + recovery WiFi hotspot |
| Devices | Surface/list, assign controls, learn, device settings |
| Wiring | Signal-graph editor, standard graph (screen mode, LEDs, banks) |
| Settings / Backups | Advanced settings, restore |

Config writes apply without restart (bind/port need one). Details:
[docs/configuration.md](docs/configuration.md#web-interface), API:
[docs/api.md](docs/api.md).

## CLI

```bash
python -m ma2pi --config /etc/ma2pi/config.toml --check-config
python -m ma2pi --config /var/lib/ma2pi/config.toml --split-config
python -m ma2pi --config /etc/ma2pi/config.toml --list-devices
python -m ma2pi --config /etc/ma2pi/config.toml --dump-input
python -m ma2pi --config /etc/ma2pi/config.toml --dry-run
```

## Update

From the dev machine, on `main`, with `web/dist` committed. The Pi does not
need internet and does not pull from GitHub. Full rules: **[docs/deploy.md](docs/deploy.md)**.

```bash
./deploy/push.sh
```

The script asks for `user@host` and the private key unless `MA2PI_HOST` and
`MA2PI_SSH_KEY` are set. A gitignored `.env` in the repo root supplies them
for this checkout. The bare repo and the checkout land in that user's
home. The push then checks `main` out on the Pi, runs `deploy/install.sh`, and restarts
the service. Existing config, the password file, and learned profile files
stay in `/var/lib/ma2pi`.

## Tests

```bash
python3.13 -m venv .venv
.venv/bin/pip install -e '.[dev]'
.venv/bin/pytest -q
```

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Permission denied on input/MIDI | udev rules, groups `ma2pi` + `audio`, replug |
| Device not found | `--list-devices`, vendor/product/`name_contains` |
| Login fails | password file, Web Remote, username |
| Network page unavailable | `nmcli`, Polkit rule, `journalctl -u ma2pi` |
| IP change stuck | open new URL + PIN within 180 s; else emergency `192.168.178.254/24` |

## Docs

* [Deploy](docs/deploy.md)
* [Configuration reference](docs/configuration.md)
* [JSON API](docs/api.md)
* [MCP server for AI agents](docs/mcp.md)
* [Architecture decisions](docs/adr/README.md)

## Acknowledgements

Thanks to the projects this is built on.

* [Lucide](https://lucide.dev) — icons in the web UI ([@lucide/svelte](https://github.com/lucide-icons/lucide))
* [Svelte](https://svelte.dev) and [Vite](https://vite.dev) — the interface
* [aiohttp](https://docs.aiohttp.org/), [websockets](https://websockets.readthedocs.io/), [evdev](https://python-evdev.readthedocs.io/) and [tomlkit](https://github.com/python-poetry/tomlkit) — the daemon

## License

[MIT](LICENSE)

<a href="https://sustain-vt.de"><img src="web/public/sustain-logo.webp" alt="Sustain – Andreas Schäfer" width="220"></a>
