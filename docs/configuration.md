# Configuration reference

TOML, `schema_version` 1 or 2. Unknown keys are rejected. Loading an old file
that still has `graph.standard_scenarios` or `graphs.<id>.enabled` rewrites it
to schema version 2 (with a backup first).

Complete example: [`config.toml`](../config.toml). Device profiles: [`profiles.d/`](../profiles.d).
JSON API: [api.md](api.md). See [Device profile files](#device-profile-files-profiles_dir).

### `[ma2]`

| Key | Type | Default | Meaning |
| --- | --- | --- | --- |
| `host` | string | — | onPC IPv4/hostname. |
| `port` | int | `80` | Web Remote port, 1–65535. |
| `path` | string | `"/?ma=1"` | WebSocket path, must start with `/`. |
| `username` | string | — | onPC user. |
| `password_file` | string | — | File containing the password. Exactly one of `password_file`/`password_env` is required. |
| `password_env` | string | — | Environment variable containing the password. |
| `keepalive_interval` | float | `5.0` | Seconds between keepalives, `0 < x < 10`. |
| `login_timeout` | float | `10.0` | Seconds to wait for each handshake message, `> 0`. |
| `page_refresh_interval` | float | `1.0` | Accepted for old files. It has no effect; the daemon no longer polls preset types on this interval. |
| `hardkey_press_value` | float | `1.0` | Press value, must be `> 0.9`. |
| `hardkey_release_value` | float | `0.0` | Release value, must be `< 0.9`. |

The password and its MD5 hash are never logged.

### `[osc]`: OSC receiver to MSC or Web Remote commands

Off by default. When enabled, the daemon listens for OSC 1.0 (including
bundles) on UDP and maps addresses to either grandMA2 Ethernet MSC (UDP
unicast) or a Web Remote command line. Configure it on the OSC tab of the UI;
it is not part of the settings field catalog.

```toml
[osc]
enabled = true
bind = "0.0.0.0"
port = 8000
allow_commands = false

[osc.msc]
enabled = true
# host = "192.168.178.72"  # default: [ma2].host
port = 6004               # 6000–6100 only
protocols = ["qlab"]      # qlab, cue
mode = "exec_page"        # cue | exec_page
send = "all"              # all | device | group
device = 0                # 0–111, used when send = "device"
group = 1                 # 1–15, used when send = "group"

[[osc.routes]]
match = "/cmd"
via = "command"
text = "$1"
```

| Key | Type | Default | Meaning |
| --- | --- | --- | --- |
| `enabled` | bool | `false` | Opens the UDP listener. |
| `bind` | string | `"0.0.0.0"` | Listen address. |
| `port` | int | `8000` | Listen port. |
| `allow_commands` | bool | `false` | Allows `via = "command"` routes to call `Ma2Client.command`. MSC routes ignore this switch. |
| `msc.enabled` | bool | `false` | Sends MSC at all. Off keeps command rows and drops every MSC packet. |
| `msc.host` | string | `[ma2].host` | Unicast destination for Ethernet MSC (never broadcast). |
| `msc.port` | int | `6004` | Must be 6000–6100. |
| `msc.mode` | string | `cue` | `cue` sends the cue alone. `exec_page` reads one address segment `exec.page`, as in `/exec/5.1/cue/12/start`. |
| `msc.protocols` | list | `[]` | `qlab` and/or `cue`. The cue number comes from the OSC message. |
| `msc.send` | string | `all` | Device ID written into MSC toward the console: `all`, `device` or `group`. |
| `msc.device` | int | `0` | Device 0–111. `send = "device"` writes that number, bytes `00`–`6F`. |
| `msc.group` | int | `1` | Group 1–15. `send = "group"` writes `70` for group 1 through `7E` for group 15. |
| `routes` | list | `[]` | Explicit rows, used after the protocols. `{name}` captures a path segment; `*` matches one segment; `$1`… are OSC arguments. |

`via = "msc"` uses `command` ∈ `go`, `stop`, `resume`, `timed_go`, `set`,
`fire`, `go_off` and builds the grandMA2 Ethernet packet (`GMA\0MSC\0` +
little-endian total length + SysEx). Cue numbers are sent with three decimals
(`21.5` → `21.500`). `mode = "cue"` sends the cue alone. `mode = "exec_page"`
appends the `exec.page` segment from the address. An explicit `via = "msc"`
row can still set `page` and `exec` on its own.

`send = "all"` writes Device ID `7F`. `send = "device"` writes the device
number (`00`–`6F`). `send = "group"` writes `70`–`7E`. Command Format stays
`7F`. Set the console MSC In Device, Group and **Send to** to the same
choice. The UDP packet stays unicast to `msc.host`.

On the onPC: Setup → Console → MIDI Show Control → MSC In → Mode **Ethernet**,
same port, Command **All**. Exec **Default Only** matches `mode = "cue"`.
Exec **Exec.Page** matches `mode = "exec_page"`. The station that owns the
session can forward MSC to the connected console; set `msc.host` if that
station is not `[ma2].host`.

The OSC tab selects the protocols and one MSC kind. QLab maps
`start|stop|pause|resume` and `panic`; Cue-Nummer maps `go|stop|off`.
Pause is MSC Stop. With `mode = "cue"` the address is `/cue/12/start` and
the packet has no executor; set the console to MSC In → Exec → **Default Only**.
With `mode = "exec_page"` the address is `/exec/5.1/cue/12/start` (`5.1` is
executor.page, the same token the console expects) and the console is set to
**Exec.Page**. QLab's own OSC dictionary does not include an executor; you
write that address in QLab. The same paths also work under `/workspace/…`.
Command rows stay explicit. There are no built-in Pixera, disguise or
Resolume dictionaries.

### `[osc.out]`: grandMA2 MSC in, OSC out

Off by default, and independent of `[osc].enabled`. When enabled, the daemon
listens for grandMA2 Ethernet MSC (the same `GMA\0MSC\0` packets it already
sends) and emits OSC 1.0 to every target. The listen port is not the OSC
input port and not the MSC port used toward the console. A broadcast host is
allowed here. MSC toward the console stays unicast.

The listener accepts Device ID `7F` (All), the configured device (`00`–`6F`)
and the configured group (`70` for group 1 through `7E` for group 15). Any
other Device ID is dropped before OSC is sent.

On the console: Setup → Console → MIDI Show Control → MSC Out → Mode
**Ethernet**, the listen port below, Exec **Exec.Page**, and **Send to**
matching this device or group. The Pi does not change that.

```toml
[osc.out]
enabled = true
port = 6005            # 6000–6100, default 6005
mode = "cue"           # cue | exec_page | addresses
protocols = ["qlab"]   # qlab, cue
device = 0             # 0–111, this Pi
group = 1              # 1–15, this Pi

[[osc.out.targets]]
host = "255.255.255.255"  # unicast or broadcast
port = 53000

[[osc.out.messages]]
executor = "11.2"      # page.executor, as in Executor 11.2
address = "/panic"
```

| Key | Type | Default | Meaning |
| --- | --- | --- | --- |
| `enabled` | bool | `false` | Opens the MSC listen socket and sends OSC. |
| `port` | int | `6005` | Listen port, 6000–6100. Not `osc.port` and not `osc.msc.port`. |
| `mode` | string | `cue` | `cue` emits `/cue/12/…`. `exec_page` prefixes `/exec/5.1`. `addresses` sends only a stored address. |
| `protocols` | list | `[]` | `qlab` and/or `cue`. Both selected means both messages. |
| `targets` | list | `[]` | `{host, port}`. Port 1–65535. Empty sends nothing. Broadcast hosts are sent. |
| `messages` | list | `[]` | `{executor, address}`. `executor` is `page.executor` (`11.2`). Address starts with `/`. One row per executor. |
| `device` | int | `0` | Device 0–111 this Pi answers as. Bytes `00`–`6F`. |
| `group` | int | `1` | Group 1–15 this Pi answers as. Group 1 is `70`, group 15 is `7E`. |

QLab Go/Stop/Resume become `/cue/{cue}/start`, `/stop` and `/resume`. The cue
dialect becomes `/go`, `/stop` and `/off`. Resume is QLab only. Off is the cue
dialect only. In `cue` and `exec_page`, Set becomes `/exec/{executor}.{page}/fader`
with one float from 0 to 1 (0 is down, 1 is 100 %). Timed Go and Fire are
ignored. There is no `/pause` on this path.

Every Go, Stop and Off is translated in `cue` and `exec_page`. A row in
`messages` replaces that translation only for **Go** on that executor:
`executor = "11.2"` is `Executor 11.2` on the console (page 11, executor 2)
and sends the stored address with no arguments. Stop and Off on the same
executor stay on the dialect. A packet without an executor never consults
the list, so MSC Out has to be **Exec.Page**. `addresses` sends only that
stored Go and drops every other command, including faders.

### `[reconnect]`

| Key | Type | Default | Meaning |
| --- | --- | --- | --- |
| `initial_delay` | float | `1.0` | First retry delay, `> 0`. |
| `max_delay` | float | `30.0` | Upper bound, `>= initial_delay`. |
| `jitter` | float | `0.2` | Random factor, `0…1`. |
| `login_failure_delay` | float | `10.0` | Minimum delay after a rejected login, `> 0`. |

### `[rate_limit]`

| Key | Type | Default | Meaning |
| --- | --- | --- | --- |
| `messages_per_second` | int | `25` | Global frame rate, 5–40. |
| `burst` | int | `10` | Token bucket burst, 1–200. |
| `encoder_base_interval` | float | `0.025` | Minimum spacing between encoder frames, `> 0`. |
| `encoder_stream_penalty` | float | `0.0024` | Additional spacing per active encoder, `>= 0`. |
| `encoder_idle_base` | float | `0.040` | Accumulation/flush interval, `> 0`. |
| `encoder_idle_penalty` | float | `0.0022` | Additional idle spacing per active encoder, `>= 0`. |
| `max_pending_delta` | int | `1000` | Maximum accumulated delta per encoder, `> 0`; excess is dropped and logged. |

### `[logging]`

| Key | Type | Default | Meaning |
| --- | --- | --- | --- |
| `level` | string | `"INFO"` | `DEBUG`, `INFO`, `WARNING`, `ERROR` or `CRITICAL`. |

### `[web]`

| Key | Type | Default | Meaning |
| --- | --- | --- | --- |
| `bind` | string | `"0.0.0.0"` | Listen address; changes need a service restart. |
| `port` | int | `8080` | HTTP/WebSocket port, 1–65535. |
| `pin_enabled` | bool | `false` | PIN gate for the UI and every non-public API path. |
| `pin` | string | `""` | 4–12 digits; empty means no PIN. Set one to protect the UI. |

### `[power]`

Shutting the Pi down cleanly, so it does not have to be unplugged while it is
writing to the SD card. Two ways trigger it: the **Pi herunterfahren** button on
the *Erweitert* page (`POST /api/power/shutdown`) and a key chord on the Cherry.

| Key | Type | Default | Meaning |
| --- | --- | --- | --- |
| `enabled` | bool | `true` | Master switch for the button, the API and the chord. |
| `combo` | bool | `true` | Key chord on the keyboard. |
| `hold_controls` | list of strings | `["ma", "off"]` | 2–4 logical controls that must be held together. |
| `confirm_control` | string | `"please_big"` | Control that confirms; must not be in `hold_controls`. |
| `confirm_presses` | int | `2` | Presses of `confirm_control` needed, 1–5. |
| `console_notice` | bool | `true` | Report each step on the onPC with `Echo "…"` (System Monitor). |

With the defaults: **hold MA + Off and press Please twice** while holding both.
There are no time limits; letting go of MA or Off cancels. The key that
completes the chord is withheld from the onPC and every Please while the chord
is held is swallowed, so neither Off nor Please ever executes a command line. If
you let go before the first Please, the withheld key is passed on to the onPC as
an ordinary press (a quick tap of MA + Off therefore arrives when you release).
After one Please, cancelling drops the withheld key instead. Pressing any other
key while holding cancels as well. Learn mode and a lost device reset the chord.

The daemon runs `systemctl poweroff` as the unprivileged `ma2pi` user.
`deploy/50-ma2pi-power.rules` (installed by `install.sh`) grants exactly
`org.freedesktop.login1.power-off` (plus its multiple-sessions variant) and
nothing else. With `--dry-run` the request is logged but never executed, so it
is safe to try on a development machine. The Pi can only be started again by
cutting and restoring its power.

### Web interface and offline operation

The interface is served by the daemon as a static Svelte bundle from
`web/dist`. It is built on the development machine or in CI:

```bash
cd web
npm ci
npm run build
npm run check:offline
```

`npm run check:offline` checks the build for external `src`/`href` targets,
`url()` references, absolute `fetch`/WebSocket addresses and CDN, font and
telemetry hosts. The build contains only relative asset paths. In addition, the
built interface was loaded in a browser against a plain file server: all
requests went to the same local host (HTML, JavaScript, CSS) and there were no
external network calls. The missing API responses in this setup are expected
and only affect the live data, not loading the interface.

### `[led]`

LED feedback for the ASL mode indicator (protocol verified live on the device).
Changes to `[led]` (`enabled`, `device`, notes, colours, brightness) take effect
at runtime on config reload without restarting the daemon, sharing the single
non-blocking `MidiManager` output handle.
Executor LEDs of other controllers are configured with `[feedback]` (see below).

| Key | Type | Default | Meaning |
| --- | --- | --- | --- |
| `enabled` | bool | `false` | Turn LED output on. |
| `device` | string | auto | Device name of the raw MIDI node. With more than one `midi` device and LED output enabled this key is required; otherwise validation aborts instead of guessing. |
| `note` | int | `9` | LED note of the button (9–11 = buttons 1–3). |
| `attribute_color` | name or index | `"red"` | Colour in attribute mode. |
| `screen_color` | name or index | `"green"` | Colour in screen mode. |
| `brightness` | int | `127` | LED brightness, 0–127. |
| `brightness_channel`/`color_channel` | int | `1`/`2` | MIDI channels for brightness and colour index, must differ. |
| `fine_control` | `auto`, control name or `none` | `auto` | Control whose hold lights the Fine LED (`fine_note`). `auto` follows `[mapping.encoder_resolution.modifiers] cycle`; `none` keeps the LED idle. |
| `nipple_control` | `auto`, control name or `none` | `auto` | Control whose hold lights the Nipple LED (`nipple_note`). `auto` takes every control whose hardkey is `NIPPLE`; `none` keeps the LED idle. |

Each colour update is `9F 7F 7F` (enable MIDI LED mode) followed by two Note On
messages: channel 1 velocity = brightness, channel 2 velocity = colour index.
`9F 7F 7E` releases LED control and is only sent on shutdown — sending it after
a colour update would switch the buttons back to keypress mode. The port stays
open, because opening and closing it per message resets the LEDs.
Verified colour indices: `green` = 8, `red` = 48, `white` = 127; any index
0–127 can be configured directly.

The mode LED on `note` is red in attribute mode and green in screen mode. The
rightmost ASL button (`nipple_note`, 11) glows soft orange while idle
(`nipple_idle_color = 121`, `nipple_idle_brightness = 25`) and brighter while the
`NIPPLE` hardkey is pressed (`nipple_pressed_color = 116`,
`nipple_pressed_brightness = 127`). The middle ASL button (`fine_note`, 10) uses
`fine_color = 123` at `fine_idle_brightness = 25` and `fine_pressed_brightness = 127`
while held. Colours are palette indices (0–127).

The mode LED shows the *effective* encoder mode: green while the screen mode is
active (fixed by the `screen_mode` key **or** while the momentary modifier of
[`[mapping.screen_mode]`](#mappingscreen_mode) is held), red otherwise. A named
`fine_control` / `nipple_control` must exist in some profile; an unknown name is
refused with the field path, so a typo never silently disables the LED. The
bindings that `auto` resolved to are visible in the live status
(`bindings`, see [docs/api.md](api.md)).

Every `[led]` value, the LED feedback of each device profile and the colour
preview are editable in the web UI ([ASL LED and LED feedback](#asl-led-and-led-feedback)).

### `[feedback]`

Mirrors executor state from the grandMA2 onto controller LEDs. `ma2pi` polls
the Web Remote with `requestType = "playbacks"` for every page that has
LED-capable button targets and sends one Note On per changed LED. Off by
default; the shipped `config.toml` enables it.

| Key | Type | Default | Meaning |
| --- | --- | --- | --- |
| `enabled` | bool | `false` | Poll executor state and emit LED frames. |
| `interval_ms` | int | `250` | Poll interval, `100…2000`. |
| `off_state` | `"dark"` or `"off"` | `"dark"` | Stopped executor: dark shade of its colour, or LED off. |
| `fallback_color` | palette name | `"white"` | Used when the console reports no usable appearance colour. |
| `bank_indicator_ms` | int | `2000` | A software bank switch lights the keys of layout column *n* for bank *n* for this long; `0` = off. |
| `bank_indicator_color` | palette name | `"magenta"` | Colour of that indicator. |

Only controls with a button target in `[mapping.playbacks]` are polled. A device
with banks gets the LEDs of the bank it shows, on that bank's MIDI channel and
notes. With [software banks](#mappingdevice_banksdevice) the device shows one
bank, the executors polled and lit are those of the **active** bank, and a bank
switch polls immediately. There is no periodic refresh any more: a device that
switches banks on its own (hardware bank key) is noticed by the first input on
the other bank's channel.

A software bank switch also shows the new bank briefly on the LEDs: the
LED-capable keys of layout column *n* (`[layouts]`, all three button rows of a
MIDICRAFT ENC) light up in `bank_indicator_color` for `bank_indicator_ms`,
the other keys of the shown bank go dark, then every LED returns to its
executor state. Keys driven by `[led]` or a signal graph, and banks beyond the
layout's columns, are left out. A `page =
"current"` target is requested with `pageIndex = -1`, so the LEDs follow page
changes on the console (the console answers with the placeholder `iPage = 0`;
a fixed page `N` is answered with `iPage = N`). The colour is taken from the `bC`/`bdC` fields of the
response and mapped to the closest of the 15 palette colours. `cto` stands for
warm white (`#ffc882`) and `ctb` for cool white (`#c8e1ff`), so pure white
stays white while warm whites light the LED in CTO. Pure black
counts as "no colour" for that field; if `bdC` is unusable too, the fallback
applies.

An LED note listed in `led_notes` whose control has no button target in its
bank is switched off (velocity 0, or brightness 0 for `asl-mk2`) when feedback
starts, after the device is reopened, after a reconnect and after a
configuration change, so an unassigned button never keeps a stale colour.
Notes owned by `[led]` are left alone.

Polling stops while the Web Remote session is down. After a reconnect and after
a MIDI device is replugged, all LED states are re-sent. `--dry-run` logs the
intended frames instead of writing them. A running executor becomes bright, a
stopped one dark (or off); nothing is interpolated, so faders have no feedback.

### `[profiles.<name>.led_feedback]`

Declares that a profile's controls drive LEDs and how the device encodes them.
Each profile picks its own protocol, so a MIDICRAFT controller and an ASL can
run side by side:

| Key | Type | Default | Meaning |
| --- | --- | --- | --- |
| `protocol` | string | `"midicraft-v2"` | `"midicraft-v2"` or `"asl-mk2"`. |
| `led_notes` | array of ints | all profile notes with a button target | Notes of the first bank that actually have an LED. The controls on these notes are LED-capable in every bank, on that bank's own notes; other controls are never lit. |
| `enabled` | bool | `true` | Per-device switch. `false` leaves this device's LEDs untouched while other devices keep their feedback. |
| `frame_interval_ms` | int (1–500) | `20` | Minimum gap between two LED frames sent to this device. The shipped `midicraft-enc` profile uses `5`; the ENC was measured stable down to `2` without refresh polling. |
| `refresh_interval_ms` | int | `0` | **Deprecated, ignored** (warns once per profile). Software banks replace the periodic refresh. |
| `bright_level` | int (0–127) | `127` | `asl-mk2` only: brightness of a running executor. |
| `dark_level` | int (0–127) | `25` | `asl-mk2` only: brightness of a stopped executor with `off_state = "dark"`. |
| `colors` | table | see below | `asl-mk2` only: palette name → ASL colour index (0–127). |

```toml
[profiles.midicraft-enc.led_feedback]
protocol = "midicraft-v2"
led_notes = [65, 66, 67, 68, 69, 75, 76, 77, 78, 79, 80, 81, 82, 83, 84]
enabled = true
frame_interval_ms = 5
```

LED frames are not written in a burst. Each device has its own queue that sends
at most one frame per `frame_interval_ms`; a frame that is still waiting is
replaced when the LED changes again. If the device stops taking bytes from its
output buffer for more than 2 s, output to that device is paused with one
warning and resumes in full once the device has been reopened. Input from the
device is unaffected.

`midicraft-v2` sends note-on on the bank channel with the note of the button
and a velocity that encodes mode and colour. The layout is the one the
official Midicraft plugin uses and was confirmed on the ENC (velocity 15 shows
dark CTB):

| Velocity | Meaning |
| --- | --- |
| `0` | off |
| `1–15` | static dark, palette index added (`1 + index`) |
| `17–31` | static bright, palette index added (`17 + index`) |
| `33–47`, `49–63`, `65–79` | complementary, flashing, device feedback (not used) |

Palette order (index 0–14): white, red, orange, yellow, yellow-green, green,
sea-green, cyan, lavender, blue, violet, magenta, pink, CTO, CTB.
Configuration uses lower-case names without hyphens (`yellowgreen`,
`seagreen`, `cto`, `ctb`) for `fallback_color` and colour tables. The encoder
clicks (notes 55–59) and the faders of the MIDICRAFT.ENC have no LEDs and
therefore stay dark.

`asl-mk2` sends `9F 7F 7F` once after the device was opened, then per LED two
note-ons on the button's note: channel 1 carries the brightness, channel 2 the
ASL colour index. The index is RGB with two bits per channel
(`16·R + 4·G + B`, each 0–3; bit 6 is ignored, so 63 and 127 are both white).
The default table was checked on the device: white 127, red 48, orange 52,
yellow 60, yellowgreen 44, green 12, seagreen 14, cyan 15, lavender 43,
blue 3, violet 35, magenta 51, pink 59, cto 62, ctb 47. `colors` overrides
single entries:

```toml
[profiles.asl-mk2-e4b3.led_feedback]
protocol = "asl-mk2"
led_notes = [9, 10, 11]
colors = { blue = 80 }
```

A button LED belongs to one function. The notes used by `[led]` (`note`,
`fine_note`, `nipple_note` on the `[led]` device) cannot be feedback targets at
the same time; `--check-config` rejects such a configuration and names both
fields. On the ASL MK2-E4B3 only the three buttons (notes 9–11) have LEDs and
`[led]` uses all of them by default, so executor feedback on the ASL needs
`[led] enabled = false` (or the button's playback target removed).

### `[devices.<name>]`

| Key | Type | Meaning |
| --- | --- | --- |
| `backend` | string | `"evdev"` (default) or `"midi"`. |
| `vendor_id` | int | USB vendor ID, `0…0xFFFF`. `0` is only allowed together with `name_contains`. |
| `product_id` | int | USB product ID, `0…0xFFFF`; `0` is a wildcard. |
| `name_contains` | string | Optional case-insensitive substring of the device name. |
| `profile` | string | Required reference to `[profiles.<name>]`. |

For `evdev`, if several interfaces match, the one with the most keyboard key
codes is opened; ties are broken by total input capability and path. For `midi`,
the first matching `/dev/snd/midiC*` node is used.

### `[profiles.<name>]`

`keys` maps raw evdev key names to logical controls:

```toml
[profiles.cherry-g86.keys]
KEY_F1 = "fix"
KEY_ESC = "ma"
```

`encoders` is an array of tables for evdev axes:

| Key | Type | Default | Meaning |
| --- | --- | --- | --- |
| `id` | int | — | Logical encoder ID, `> 0`, unique across all profiles. |
| `control` | string | — | evdev axis name (`ABS_X`, `REL_X`, …), unique per profile. |
| `detents_per_revolution` | int | `24` | Scale for absolute axes, `> 0`. |
| `direction` | int | `1` | `1` or `-1`. |
| `threshold` | float | `0.0` | Ignore smaller raw deltas, `>= 0`. |

A profile that references a control the opened device does not advertise aborts
the daemon with the profile, device and control in the message.

MIDI devices use `notes`, `midi_encoders` and `midi_values` instead:

```toml
[profiles.asl-mk2-e4b3.notes]
5 = "asl_click_1"
9 = "fine"
10 = "ultra"

[[profiles.asl-mk2-e4b3.midi_encoders]]
id = 1
note = 1
cw_velocity = 127   # default
ccw_velocity = 1    # default
direction = 1

[[profiles.midicraft-enc.midi_values]]
control = "mc_fader_1"
note = 70
kind = "fader"
```

`notes` maps a MIDI note number (`0…127`) to a logical control. A note-on with
velocity greater than `1` is a press; velocity `1` or a note-off is a release.
`midi_encoders` maps exactly one note per encoder; the velocity selects the
direction, so every note-on counts as one detent and the note-off is ignored.
`cw_velocity`/`ccw_velocity` must differ and lie between `1` and `127`.
`direction = -1` swaps the two directions without touching the profile.

`midi_values` maps a note to an absolute value (`kind = "fader"` or
`"encoder"`). Every note-on becomes a value between `0.0` (velocity `0`) and
`1.0` (velocity `127`); the note-off is ignored and never produces a key
release. A note may be used in only one of `notes`, `midi_encoders` and
`midi_values`, and encoder IDs are unique across all profiles.

Each configured MIDI device gets its own permanently open raw-MIDI handle.
Opening or closing one device does not affect the others, and the handle is not
reopened per message. A note may not be used as both a button and an encoder.

The verified ASL layout is:

| Note | Meaning |
| --- | --- |
| 1–4 | Encoders 1–4, one note per detent; velocity `127` = right, `1` = left |
| 5–8 | Encoder push buttons 1–4 |
| 9–11 | The three standalone buttons |

So `cw_velocity = 127` and `ccw_velocity = 1` are correct for this hardware;
use `direction = -1` if a clockwise turn should decrement.

The verified MIDICRAFT ENC layout (USB `04d8:e78c`, MIDI channel 1) is:

| Note | Meaning |
| --- | --- |
| 55–59 | Encoder clicks 1–5 (flash) |
| 60–64 | Absolute encoders 1–5 (`midi_values`, `kind = "encoder"`) |
| 65–69 | Button row below the encoders (flash) |
| 70–74 | Faders 1–5 (`midi_values`, `kind = "fader"`) |
| 75–79 | Middle button row (flash) |
| 80–84 | Bottom button row (flash) |

Both faders and encoders send their absolute position, not a relative delta.
The device must be the only reader of `/dev/snd/midiC*`; repeatedly opening and
closing the raw-MIDI node can leave it silent until the next USB enumeration.
`ma2pi` keeps the handle open for the daemon lifetime.

The shipped `config.toml` assigns the ENC to executors like this (all `page =
"current"`):

| Control | Note | Target |
| --- | --- | --- |
| `mc_fader_1…5` | 70–74 | Exec 1–5, `fader` |
| `mc_encoder_1…5` | 60–64 | Exec 6–10, `fader` |
| `mc_click_1…5` | 55–59 | Exec 6–10, `button = 1` |
| `mc_row1_1…5` | 65–69 | Exec 1–5, `button = 2` |
| `mc_row2_1…5` | 75–79 | Exec 1–5, `button = 3` |
| `mc_row3_1…5` | 80–84 | Floating execs 101–105, `button = 1` |

A page change on the MIDICRAFT changes the MIDI channel and the note assignment
together. Page 2 was measured as channel 2 with a different map (encoder click 1
= note 0, fader 1 = note 15). The shipped profile therefore only contains the
measured bank 1 notes; all other banks are empty and are filled by the learn
mode. The bank is selected in the UI; it is not inferred from a device event.

| Model | Controls | Bank default |
| --- | --- | --- |
| `PUSH²` | 30 buttons | channel = bank number |
| `FADE²` | 5 faders, 20 buttons | channel = bank number |
| `TURN²` | 15 buttons, 15 pots | channel = bank number |
| `MIX²` | 5 faders, 15 buttons, 5 pots | channel = bank number |
| `ENC` | 5 faders, 20 buttons, 5 absolute encoders | channel = bank number |
| `SPOT` | 5 faders, 10 buttons, 10 pots | channel = bank number |

#### Control inventory and banks

Devices with freely assignable notes declare their physical controls first and
bind notes per bank later. This keeps the surface and the learn mode usable
before the first note is learned:

```toml
[[profiles.midicraft-enc.controls]]
id = "mc_fader_1"
kind = "fader"          # button | fader | poti | encoder | relative-encoder
label = "Fader 1"       # optional

[[profiles.midicraft-enc.banks]]
number = 1
channel = 1             # optional, defaults to number
[profiles.midicraft-enc.banks.notes]
55 = "mc_click_1"
70 = "mc_fader_1"

[[profiles.midicraft-enc.banks]]
number = 2
channel = 2
[profiles.midicraft-enc.banks.notes]
0 = "mc_click_1"
15 = "mc_fader_1"
```

Up to 16 banks are allowed. Banks and channels are unique per profile; notes
must be unique within a bank and may repeat on another bank channel. A bank
entry requires the control inventory. Flat `notes`/`midi_encoders`/
`midi_values` cannot be combined with `banks`; they are treated as bank 1 on
channel 1. Without an inventory, controls are derived from the legacy
sections.

### `[layouts.<name>]`

A schematic surface for a profile. Cells reference controls from the profile:

```toml
[layouts.cherry-g86]
profile = "cherry-g86"
columns = 18

[[layouts.cherry-g86.rows]]
cells = [
  { label = "Ch Pg+", control = "ch_pg_plus", color = "blue", row_span = 2 },
  { label = "Pause", control = "pause_big", color = "green", col_span = 4, row_span = 2 },
  { label = "", col_span = 1 },
]
```

`color` is one of `green`, `blue`, `red`, `yellow`, `grey`, `black`, `white`.
`col_span`/`row_span` must be at least 1; a control may appear only once per
layout. A layout is optional; without one the table view stays available.

### Device profile files (`profiles_dir`)

Profiles and their layouts can live in one file each instead of `config.toml`.
`config.toml` activates this with one key (no auto-discovery):

```toml
profiles_dir = "profiles.d"   # relative to the directory of config.toml
```

The path must be relative, contain no `..` and stay inside the configuration
directory (symlinks leading out are rejected). The API cannot change it.

Every `*.toml` in that directory defines **one profile**, named after the file
(`midicraft-enc.toml` is the profile `midicraft-enc`, letters, digits, `.`, `_`,
`-`). The file may only contain `[profile]` (what is `[profiles.<name>]` in
`config.toml`) and optionally `[layout]` (what is `[layouts.<name>]`, without the
`profile` key). A profile name must be defined exactly once; mixing profiles in
`config.toml` and in files is fine. A layout keyed differently from its profile
(`[layouts.front]` for `cherry-g86`) stays in `config.toml`.

Errors name the file and the path inside it, for example
`profiles.d/midicraft-push.toml:profile.controls[0].kind: …`; errors in
`config.toml` read as before. `GET /api/config`, the device API and the runtime
see the same merged structure either way.

Changes made in the interface are written where the profile is defined: learning
a bank changes only that profile's file, a mapping change only `config.toml`.
Before every write the complete old set (`config.toml` plus all profile files)
is backed up, then profile files are replaced one by one and `config.toml` last.

**Compact form.** Three constructs shorten repetitive profiles; the written-out
form stays valid and is what the API serves:

* `bank_count = N` declares banks `1..N` (MIDI channel = number, no notes); write
  `[[profile.banks]]` only for banks that have notes or another channel.
* `control_groups` list the control inventory as groups (`mc_fader_1` …
  `mc_fader_5`); it excludes `controls`. Keys: `prefix`, `kind`, `count`,
  `label` (with `{n}`), `label_start`.
* A layout cell with `count` expands to `count` cells; `control` must contain
  `{n}`, `label` may; `start` sets the first number. It cannot be combined with
  `row`, `col`, `col_span` or `row_span`.

`{n}` is the only placeholder; any other brace is an error. When the interface
saves banks of a compact profile it leaves the bank list compact again.

**Recipe: a second device of the same model.** Two physical devices must not
share a profile (the notes per bank are device specific). Copy the profile file,
change the control prefix (control IDs are unique across profiles) and the bank
notes, and point a new `[devices.<name>]` at it:

```toml
# profiles.d/midicraft-enc-2.toml  ->  profile "midicraft-enc-2"
[profile]
bank_count = 16
control_groups = [
  { prefix = "mc2_click",   kind = "button",  count = 5, label = "B{n}" },
  { prefix = "mc2_fader",   kind = "fader",   count = 5, label = "F{n}" },
  { prefix = "mc2_encoder", kind = "encoder", count = 5, label = "E{n}" },
]

[[profile.banks]]          # only banks with notes or a different channel
number = 1
notes = { 55 = "mc2_click_1", 60 = "mc2_encoder_1", 70 = "mc2_fader_1" }

[layout]
columns = 5

[[layout.rows]]
cells = [{ control = "mc2_encoder_{n}", label = "E{n}", color = "blue", count = 5 }]
```

**Splitting an existing configuration.** `python -m ma2pi --config
/var/lib/ma2pi/config.toml --split-config` backs up the old file, moves every
profile (and its layout) into `profiles.d/<profile>.toml`, sets `profiles_dir`,
validates the result and refuses to write unless the merged view is identical.
A second call does nothing. It does not compact anything. Check with
`--check-config` (it reports how many profile files were loaded), then restart
the service. Rollback: restore the backup set or the old single-file backup (see
below).

**Update behaviour.** Deploy is a LAN push of `main`; see [docs/deploy.md](deploy.md).
`deploy/install.sh` copies the shipped `profiles.d/*.toml`
only when `config.toml` uses `profiles_dir` and only for files that do not exist
yet. Existing profile files hold learned notes and are never overwritten, so
changes to shipped profiles do not reach an existing installation automatically;
apply them by hand.

### `[mapping.modifiers.<control>]`

Either `hardkey = "<name-or-id>"` or `local = true`, never both. A local
modifier is not sent to onPC; it only changes the encoder resolution. `fine` and
`ultra` must be local.

A hardkey modifier is held down in the onPC for as long as the physical control
is held. While the **MA** modifier is held, the four slot encoders target the
screen encoders from `[mapping.screen_encoders]`; releasing MA returns them to
the attribute window. The shipped configuration maps the rightmost ASL button
(`asl_button_3`, note 11) to the **`NIPPLE`** hardkey as a normal key, not as a
second MA modifier.

### `[mapping.keys.<control>]`

One of `hardkey = "<name>"`, `command = "<MA2 command>"`, `screen_mode = true`
or `encoder_press = <slot>`, never more than one.

* A command is sent exactly once on key-down and never on key-up; the string is
  passed through unchanged, including semicolons.
* `screen_mode = true` toggles the encoders between attribute and screen mode.
* `encoder_press = <slot>` sends the real hardware encoder press (`gma.canbus.encoder(<index>, 0, true/false)`); the onPC applies its own resolution handling. Holding MA targets the screen encoder of that slot.

### `[mapping.playbacks.<control>]`

Maps a logical control to a grandMA2 executor through the Web Remote:

```toml
[mapping.playbacks."mc_fader_1"]
page = "current"  # or a 1-based page number
executor = 1      # 1-based, like the MA UI
kind = "fader"

[mapping.playbacks."mc_click_1"]
page = 1
executor = 1
kind = "button"
button = 1        # 1..3

[mapping.playbacks."mc_encoder_1"]
page = "current"
executor = 2
kind = "fader"
accelerated = true  # optional, only for absolute encoders
```

`executor` is 1-based in the configuration and is converted to the 0-based
`execIndex` of `playbacks_userInput` in the frame builder. A numeric `page` is
converted to `pageIndex = page - 1`; `page = "current"` is sent as
`pageIndex = -1`, which addresses the executor on the currently active master
page (like the MA remote-input setting *Current Page on Master*). For input,
`ma2pi` does not need to know the page, so a page change on the MA takes effect
immediately; the optional executor feedback requests the current page the same
way. Button events send `pressed`/`released` and preserve their order.
Absolute values send `faderValue` between `0.0` and `1.0`; while several updates
are still queued for the same executor, only the last value is sent. A control
with a playback target is not additionally processed as a hardkey or command.

`accelerated = true` is optional and only allowed on a fader target whose
control is an absolute encoder in the profile. It keeps slow turns at 1:1 and
amplifies fast turns; see `[mapping.value_acceleration]`. Physical faders and
relative encoders are never accelerated.

Executor feedback for LED-capable button targets is described in
`[feedback]`; a fader target still has no feedback and no PickUp.

`transport = "midi"` or `"web"` is optional. Without it, a button target goes
over MIDI remotes when `[midi_remote].enabled = true` and over the Web Remote
otherwise; fader targets always use the Web Remote. See `[midi_remote]`.

### `[midi_remote]`: executor buttons over MA MIDI remotes

The Web Remote always fires an executor. A console key, and a MIDI remote of the
MA, react to the command line instead: after `Store` (or Assign, Edit, Copy …)
from the Cherry, an ENC button stores into its executor. With `[midi_remote]`
enabled, `ma2pi` sends executor **buttons** as MIDI notes over RTP-MIDI to MIDI
remotes of the MA and keeps that remote table in sync over Telnet. Faders,
encoders, colours and executor states stay on the Web Remote (ADR-0024).

```toml
[midi_remote]
enabled = true
# host = "192.168.178.72"  # rtpMIDI computer, default: [ma2].host
port = 5004                # rtpMIDI session port (data port = port + 1)
channels = [15, 16]        # reserved for ma2pi, 128 targets per channel
sync = "auto"              # "auto" writes, "check" only compares, "off" trusts the show
telnet_port = 30000
```

| Key | Type | Default | Meaning |
| --- | --- | --- | --- |
| `enabled` | bool | `false` | Turns the MIDI path on; button targets without `transport` then use it. |
| `host` | string | `[ma2].host` | Computer running rtpMIDI. |
| `port` | int | `5004` | rtpMIDI session port; `port + 1` must be free too. |
| `channels` | list of 1–16 | `[16]` | MIDI channels owned by `ma2pi`. Entries on these channels are created, changed and **deleted** by the sync; entries on other channels are never touched. |
| `sync` | `"auto"`, `"check"`, `"off"` | `"auto"` | `auto` writes the difference and reads it back; `check` only reports deviations and sends nothing for missing remotes; `off` opens no Telnet and sends to every target. |
| `telnet_port` | int | `30000` | Telnet port of the MA. |

Every button target `(page, executor, button)` that any device and bank can
reach gets one note on the reserved channels, in sorted order, so the same
configuration always yields the same table. Banks with an executor offset
multiply the targets: the current MIDICRAFT configuration has 245 button
targets and needs two channels (`channels = [15, 16]`); `--check-config`
rejects a configuration that does not fit.

Setup on the onPC computer:

1. Install rtpMIDI (Tobias Erichsen), create a session (port 5004) and allow
   *Anyone* to connect. UDP 5004 and 5005 must be free; the screen helper
   therefore listens on UDP 5010.
2. In the onPC, set the MIDI input to the rtpMIDI session. The onPC has a
   single MIDI input: a directly connected MIDI device stops working unless it
   is routed into the session with rtpMIDI *Live routings*. This setting is
   local to the onPC and not stored in the show.
3. Enable Telnet: `Setup → Console → Global Settings → Telnet = Login Enabled`.
   `ma2pi` logs in with `[ma2].username` and its password. In
   `Setup → Console → Remote Inputs`, tab *MIDI Remotes*, `Enabled` and *CLI*
   must be on (Telnet: `cd 36`, `cd 2` shows `MidiRemotes 2 Enabled=On CLI=On`).
4. Save the show after the first sync; otherwise a show reload drops the
   remotes. `ma2pi` recreates them on the next sync, which runs once per Web
   Remote connect, once after a config apply, or on demand via **Remotes
   ausrollen** on the Status page. It never repeats on a timer.

The Status page shows the RTP-MIDI session (state, latency) and the last sync
(synced/targets, created, changed, removed, failed, time, error). **Remotes
ausrollen** calls `POST /api/midi-remote/sync` and is hidden when `sync = "off"`
or the session is a dry-run. A sync reads the table once; `auto` writes missing
remotes, `check` only reports them. Only a Telnet error (console not reachable
yet) is retried with a 1–10 s backoff; an incomplete `auto` run is logged and
waits for the next connect or the button. Confirmed remotes keep sending until
that read-back. A button is only sent
while the session is up and its remote is confirmed; otherwise it is dropped
and logged once per outage and target. `ma2pi` does not fall back to the Web
Remote, because that would fire the executor instead of feeding the command
line. Every Note-Off is repeated once after 20 ms, as RTP-MIDI runs without
recovery journal. A MIDI target on a covered slot of a wide executor is not
redirected: the MA treats it like the console key of that column.

### `[mapping]`: wide executors

A wide (combined) executor covers several slots; the console then has no
separate executor for the covered slots. On the Floating tile (executors from
101) the covered slot has no button either: the Web Remote sends the leading
`execIndex` with `buttonId 0` when you click the right half. `ma2pi` reads this
from the console and does the same: a button target with `transport = "web"` on
a covered Floating slot (for example Exec 115 behind the 2-wide Exec 114) presses the leading executor,
button 1. In the fader view (executors up to 100) every slot of a wide executor
keeps its own executor, buttons and fader, so nothing is redirected there.

| Key | Type | Default | Meaning |
| --- | --- | --- | --- |
| `combined_executors` | `"auto"` or `"off"` | `"auto"` | `auto` polls the executors of all playback targets and resolves covered Floating slots; `off` sends every target unchanged and polls nothing. |
| `topology_interval_ms` | int | `2000` | Poll interval, `500…10000`, while `[feedback]` is off. With feedback on, `[feedback] interval_ms` applies and the same answers serve LEDs and topology. |

Until the first answer has arrived, targets are sent unchanged. The LED of a
covered slot mirrors the leading executor. A playback target whose executor does
not exist on the polled page is logged once as a warning (control, page,
executor).

### `[mapping.device_banks.<device>]`

Bank layers override the global mapping for one device bank. With
`software_banks = true` the daemon switches the bank itself and the device stays
on one hardware bank (see [Software banks](#software-banks)):

```toml
[mapping.device_banks.midicraft]
bank_size = 5          # default: number of fader controls, else buttons
software_banks = false # true: the daemon switches banks (see [mapping.bank_select])
hardware_bank = 1      # software banks only: bank the device itself starts on

[mapping.device_banks.midicraft.2]
ma_page = 2            # optional; disables the bank offset for this bank

[mapping.device_banks.midicraft.2.playbacks."mc_fader_1"]
page = "current"
executor = 20          # explicit, no offset
kind = "fader"

[mapping.device_banks.midicraft.2.keys."mc_row1_1"]
hardkey = "Goto"
```

Resolution per event: explicit bank entry, then the global target shifted by
`(bank - 1) * bank_size`, then nothing. Only executor targets are shifted;
button numbers and the MA page stay unchanged. A bank with `ma_page` sends
`Page <n>` once when the first event of a different bank arrives and applies no
offset. Playback overrides may be partial and inherit missing fields from the
global target. `accelerated` follows the same rules as in
`[mapping.playbacks]`.
Without PickUp, a page change can make an executor jump to the physical fader
position on the next movement. Park the faders before changing pages; button
LEDs follow the executor state through `[feedback]`, the faders themselves have
no feedback.

#### Software banks

The MIDICRAFT ENC only accepts LED notes of the bank it is switched to. With
`software_banks = true` you leave the device on one bank and switch the
*mapping* in the daemon instead: the profile's bank number becomes an executor
offset (`bank_size`), the MA page binding of the bank (`ma_page`) is sent
immediately, and the LEDs follow the active bank. Every input is tagged with the
active bank before the mapping sees it. An input that arrives on another bank's
channel with a note that bank knows is a switch at the device itself; the
daemon follows it (both banks move). The web UI shows the active bank as
"Bank n" on the status page and the devices tab.

A bank switch is a node of the signal graph (`bank.select`); `[mapping.bank_select]`
compiles the usual case into the standard graph. The shipped configuration uses
the Nipple key (`asl_button_3`, a modifier with `hardkey = "NIPPLE"`) and selects
at the device itself: hold Nipple, then press a key of rows 1–3 in column *n* to
choose bank *n*; U1–U4 on the Cherry keyboard work the same way:

```toml
[mapping.bank_select]
modifier = "asl_button_3"   # held while the key is pressed; "" = no modifier
assign = [
  { control = "u1", device = "midicraft-enc", bank = 1 },     # key (any device) -> bank of a device
  { control = "u2", device = "midicraft-enc", bank = 2 },
  { control = "mc_row3_2", device = "midicraft-enc", bank = 2 },  # a key of the ENC itself
]
```

A bank number must exist in the device's profile, the device must use software
banks, a control may be assigned once per device, and the modifier cannot be an
assigned control. Selecting the active bank again does nothing.

While the modifier is held, the device shows the active bank: the keys of layout
column *n* light in `feedback.bank_indicator_color`, and the column follows each
switch until the modifier is released (the standard graph adds one
`bank.indicator` node per device for this). A switch without the modifier (web
UI, a switch at the device itself) lights the column for
`feedback.bank_indicator_ms` instead; `0` turns both indications off. An assigned
control only switches banks while the modifier is held; otherwise it keeps its
normal mapping.

### `[[mapping.encoders]]`

| Key | Type | Meaning |
| --- | --- | --- |
| `id` | int | Must exist in a profile and be unique. |
| `slot` | int | Attribute slot 1–4 on the encoder page, exclusive with `attribute`. |
| `attribute` | string | Fixed attribute name, exclusive with `slot`. |

A `slot` encoder drives hardware encoder 1–4 of the onPC (`gma.canbus.encoder(0..3, …)`);
the onPC itself routes it to the current feature, so no page polling is needed.

In the web UI the Encoder table has a **Screen-Encoder** column per physical
encoder. Choose `Screen-Encoder 5`…`10` there to define what that encoder turns in
screen mode; `— keiner —` removes the target for its slot.

### `[mapping.screen_mode]`

| Key | Type | Default | Meaning |
| --- | --- | --- | --- |
| `momentary` | `auto`, control name or `none` | `auto` | Control that selects the screen mode only **while it is held**. |

`auto` takes every control whose hardkey resolves to `MA` (Cherry logo key; the
display's own key first), so existing configurations keep working. A named
control replaces that choice, `none` turns the momentary mode off. The control
must exist in some profile; an unknown name is refused with the field path.
Removing the key (web UI: **Default**, *Standard*) restores `auto`.

The fixed mode is still toggled by a key with `screen_mode = true`
(`[mapping.keys.<control>]`). The momentary hold never changes the fixed mode:
after release the previous mode applies again, and the mode LED follows the
effective mode.

### `[mapping.screen_encoders]`

Numbers (5–10) of the onPC screen encoders, mapped onto the physical slots
1–4. They are sent as `gma.canbus.encoder(<number − 1>, …)`, exactly like
ShowCockpit. The shipped configuration maps them in reverse order to match the
wiring:

| Slot | onPC encoder |
| --- | --- |
| 1 | `8` |
| 2 | `7` |
| 3 | `6` |
| 4 | `5` |

While the section is missing, pressing the `screen_mode` key logs a warning and
leaves the encoders in attribute mode. The same targets are edited per physical
encoder in the web UI (Encoder table → *Screen-Encoder*); `— keiner —` removes
that slot from the section.

### `[mapping.encoder_acceleration]`

| Key | Type | Default | Meaning |
| --- | --- | --- | --- |
| `curve` | string | `"none"` | `none`, `linear`, `exponential`/`exponentiell`. |
| `window` | float | `0.10` | Rate measurement window in seconds, `> 0`. |
| `max_multiplier` | float | `4.0` | Maximum acceleration, `>= 1`. |

### `[mapping.value_acceleration]`

Rate-based acceleration for absolute encoders on fader playback targets:

| Key | Type | Default | Meaning |
| --- | --- | --- | --- |
| `curve` | string | `"linear"` | `none`, `linear`, `exponential`/`exponentiell`. |
| `window` | float | `0.12` | Rate measurement window in seconds, `> 0`. |
| `slow_rate` | int | `2` | Up to this many changes per window stay 1:1, `>= 1`. |
| `fast_rate` | int | `10` | At this rate the maximum is reached, `> slow_rate`. |
| `max_multiplier` | float | `8.0` | Maximum acceleration, `>= 1`. |
| `max_speed` | float | `2.0` | Maximum virtual travel per second, `> 0`. A faster knob is never slowed below its own movement. |

Only controls with `accelerated = true` on their fader playback target use this
section; everything else is unaffected. The router keeps a virtual value per
control and bank. The first event of a bank adopts the raw value; later events
add the raw change multiplied by the rate factor, then limit that step to `max_speed` per second, and clamp to `0.0`–`1.0`. Amplification above the limit is dropped. The step is never smaller than the raw change, so a sweep across the whole knob still reaches the end.
A bank change adopts that executor's `fader.v` from the Web Remote and sends
nothing. The next turn adds only the movement since the change, with the same
curve, window and multiplier. Slow turns stay fine, while a fast turn covers
more of the executor range. The knob and the executor can still diverge after
a fast turn.

### `[mapping.encoder_resolution.attribute]`

`normal`, `fine`, `ultra` floats `> 0` (defaults `1.0`, `0.1`, `0.01`). Used by
encoders with a fixed `attribute` and by slot encoders. For slot encoders the
level is switched in the onPC: while the local modifier named in
`[mapping.encoder_resolution.modifiers] cycle` (shipped: `asl_button_2`) is held,
an encoder click cycles the attribute behind that slot Normal → Fine → Ultra →
Normal (native `encoder` frame with `resolution`) instead of sending the encoder
press. The daemon reads the attribute model once on connect and shortly after
each change; screen encoders have no resolution and only log a warning.

## MCP server

The daemon serves an MCP endpoint at `POST /mcp` (see [mcp.md](mcp.md)). Reading and
checking always work; saving is off by default.

```toml
[mcp]
write = false            # allow agents to save graphs and assignments
allow_commands = false   # allow free grandMA2 command lines (key action Command, node ma.command)
token = ""               # empty, or at least 16 characters; sent as "Authorization: Bearer <token>"
```

`allow_commands` only matters together with `write`. The token is never returned by
`GET /api/config` (only `mcp.token_set`). With the web PIN enabled and no token set,
`/mcp` answers `401`.

## Wiring with TOML (signal graphs)

Simple assignments stay in the mapping. Everything that needs a second
assignment, a layer key, a feedback loop or a timer is wired as a *signal graph*:
nodes (inputs, logic, state, outputs) joined by wires, written as plain TOML.
A graph reads the same events as the mapping; a control it owns
(`consume = true`) no longer reaches the mapping. The node types, ports and
limits are listed in [api.md](api.md#signal-graphen) and served by
`GET /api/graph/nodes`.

This graph gives `asl_click_1` a second assignment: it sends `FIX`, and `SET`
while `asl_click_2` is held. The switch binds the key to its output from press
to release, so changing the layer while the key is down never leaves `FIX`
stuck.

Exactly one graph runs. Other stored graphs stay in the file and do nothing
until they are activated.

### `[graph]`

| Key | Type | Default | Meaning |
| --- | --- | --- | --- |
| `active` | string | `"standard"` | The one graph that runs: `"standard"` or a stored graph id. Unknown ids are a field error on `graph.active`. |

`standard` is a reserved id: without `[graphs.standard]` the built-in standard
graph runs; saving under that id replaces the built-in logic. A graph has no
`enabled` switch.

Old files that still have `graphs.<id>.enabled` or `graph.standard_scenarios`
are rewritten on load (backup first, then `schema_version = 2`).
`standard_scenarios = "on"` (or missing) becomes `active = "standard"`;
`"off"` with one switched-on graph becomes that graph; several switched-on
graphs pick the first in file order and log the rest; `"off"` with none
switched on becomes `active = "standard"` and is logged.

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

While `graph.active = "standard"` and no `[graphs.standard]` exists, the
built-in implementation does the screen mode and the ASL LEDs (mode, fine,
nipple). `GET /api/graph/standard` returns that graph; saving it as
`graphs.standard` replaces the built-in logic. `POST /api/graph/standard/reset`
removes the stored copy so the built-in graph applies again.

## Wiring in the editor

The **Wiring** page (*Verdrahtung*) builds the same graphs without writing TOML.
It reads and writes `[graphs.*]` through the normal configuration save, so a
graph made in the editor and one written by hand are the same thing. Saving
does not restart the service.

To build the second-assignment example above:

1. Open **Wiring**, type a title and press **New graph** (*Neuer Graph*). The
   new graph opens at once; it exists in the configuration only after step 4.
2. Open **Templates** (*Vorlagen*) in the palette on the left and choose
   **Zweitbelegung per Ebenen-Taste**. Fill in the slots: *Ebenen-Taste*
   `asl_click_2`, *Taste* `asl_click_1`, *Hardkey ohne Ebene* `FIX`, *Hardkey mit
   Ebene* `SET`. **Einfügen** places ordinary nodes and wires on the canvas; the
   template is only a shortcut and leaves nothing behind.
3. Check the wires. A wire is drawn from an output marker to an input marker of
   the same signal type; matching targets light up while you drag. Without a
   pointer, select a node and pick the source of each input in the inspector
   (*Eingänge*), which only lists outputs of the right type.
4. **Speichern** writes the graph. The inspector lists open points (an empty
   input, a loop without a state node) and the button stays disabled while a
   field is invalid. **Verwerfen** drops the unsaved changes, **Rückgängig** and
   **Wiederholen** step through them.
5. While the daemon runs, a saved graph shows its live values: active wires and
   markers are filled, pulses flash once per event, numbers are written at their
   output. A status line says when the values are stale.

**Liste** switches from the canvas to a list of nodes with the same editing
options (narrow windows and screen readers). The graph list shows **Standard**
first, then the other graphs; the active one is marked, the others have
**Aktivieren**. The built-in standard graph can be edited directly: changing
only LED or similar field values still writes those configuration fields;
changing the structure saves `[graphs.standard]` and from then on that stored
graph replaces the built-in logic. **Auf Standard zurücksetzen** removes
`[graphs.standard]` (with confirmation) so the built-in graph applies again.

To change the built-in LED values while the standard graph is not overwritten:

1. Open **Standard** in the graph list and select an LED node on the
   canvas (or in the list): `led_mode` (mode LED), `led_fine` or `led_nipple`.
2. Change the fields the inspector shows for it (note, colours, brightness);
   they are the `[led]` values of the configuration, with the same checks as
   before. Changes of several nodes pile up; selecting another node keeps them,
   and the **Wiring** tab shows a dot while they are unsaved.
3. **Speichern** writes them with the normal configuration save and the view
   reads the graph again, so the node shows the new value. **Verwerfen** drops
   them.

While a stored graph `standard` has replaced the built-in logic, the inspector
says *Durch Graph ersetzt* for the device-tab fields that no longer apply;
change the values on the stored graph. While the LED output is off
(`led.enabled`, in the devices tab under *LED-Ausgabe*) the LED nodes do not
exist, and the inspector points to that setting. Nodes that read a key
(screen-mode toggle key, modifier, bank key) have no value of their own: the
inspector names the control they come from and **Im Geräte-Tab öffnen** opens
the devices tab on its device and bank.

## Web interface

The web interface is currently in German. This README names its pages and
buttons in English and gives the German label on first use.

### LAN access

The daemon serves the interface and the JSON API from the same process. The
default is `0.0.0.0:8080`; both values are set in the `[web]` section:

```toml
[web]
bind = "0.0.0.0"
port = 8080
pin_enabled = false
```

After startup the interface is available at `http://<pi-address>:8080/`.
Changes to `bind` or `port` only take effect after a service restart; the
interface points this out. The installer does not change the Pi's firewall. The
port must be reachable in the LAN but should not be forwarded to the internet.

### Network

The **Network** page (*Netzwerk*) manages the wired IPv4 interface through
NetworkManager. It shows the interface, connection state, mode, current address,
subnet mask, gateway and DNS. You can switch between **DHCP** and **Static**
(*Statisch*); in static mode you edit address, subnet mask, gateway and DNS. The
subnet mask is entered in dotted notation (for example `255.255.255.0`). Gateway
and DNS may stay empty; the interface then warns that no default route or DNS
server is set.

Before applying, the daemon checks address, mask, gateway, DNS and local
address conflicts. The new configuration is then activated **immediately**; no
service or Pi restart is needed. The connection may drop in the process. The
interface shows the target URL and requires you to open it and log in again with
the PIN; only this new session confirms the change. If it is not confirmed
within 180 seconds, the daemon automatically restores the previous
configuration. Short connection drops or a WebSocket reconnect do not trigger an
immediate rollback. The pending state is stored in
`/var/lib/ma2pi/network-pending.json` and survives a service restart.

If restoring the previous configuration fails as well, the daemon sets the
**emergency address `192.168.178.254/24`** without gateway and DNS. It is valid
in the network `192.168.178.0/24` as long as it is not already in use. A client
needs an address from this subnet to reach it; in any other network the
emergency address is unreachable without reconfiguring the client. There is no
manual emergency button.

Exactly one wired IPv4 interface is supported. WiFi, IPv6, VLAN, bonding and
several simultaneously managed interfaces are not part of the network page. The
network settings live exclusively in NetworkManager and not in `config.toml`.

#### Recovery WiFi

If the wired network fails, the Pi opens its own WiFi hotspot. The settings are
on the network page under **Recovery WiFi** (*Rettungs-WLAN*):

* SSID (default `ma2pi-recovery`) and password (default `ma2pi-recovery`, 8–63
  characters) can be changed. Change the default password in production.
* The hotspot is off by default. It runs with WPA2 on `wlan0`, hands out
  addresses from `192.168.50.0/24` and is reachable at
  `http://192.168.50.1:8080/`. The PIN lock applies there as well.
* **Automatic mode**: if the wired network has had no usable address for more
  than 60 seconds, or the interface is on the emergency address, the Pi turns
  the hotspot on. After 60 seconds of stable wired network it turns it off
  again. A manually enabled hotspot stays on until you turn it off.
* The hotspot disconnects an existing WiFi connection on `wlan0`. This is
  intentional.

Permissions are defined in `/etc/polkit-1/rules.d/50-ma2pi-network.rules`. The
user `ma2pi` may change system profiles, activate connections and share WiFi as
a protected access point (`wifi.share.protected`, required for the recovery
hotspot). Unencrypted `wifi.share.open` is deliberately not granted. WiFi scans
and other NetworkManager actions remain
blocked. The service still runs unprivileged; `ProtectSystem=strict` and
`NoNewPrivileges` stay active.

### Security model (v1)

* A simple PIN lock can protect the interface and the API. It is **off** by
  default and must be set in the configuration or on the **Advanced** page
  (*Erweitert*). As long as no PIN is set, the interface shows a warning banner
  at the top. The PIN is a LAN protection, not a replacement for TLS or user
  management.
* Writing API calls must carry `Content-Type: application/json` and the header
  `X-Ma2pi-Request: 1`. Plain form POSTs are rejected; this is CSRF protection,
  not a replacement for authentication.
* The MA2 password is write-only. Responses, logs and error messages contain
  neither the password nor its hash; the interface only shows whether a
  password is set. The PIN is never returned either.
* No CORS release: the interface is served same-origin.
* No external assets, fonts, CDNs or telemetry. The build is checked with
  `npm run check:offline` (see above).
* The PIN is held as an HTTP cookie session. After a service restart you have
  to log in again.
* Without a PIN, anyone in the LAN can power the Pi off (`POST /api/power/shutdown`
  needs `{"confirm": true}` and the request header, nothing more). Set a PIN or
  `[power] enabled = false` if that matters.

### Devices and assignments

The **Devices** (*Geräte*) tab is the one place where controls are assigned.
There is no separate Mapping tab any more
([ADR-0033](adr/0033-ein-zuweisungsort-szenario-parameter-am-knoten.md)); an old
bookmark `#/mapping` opens the Devices tab. Values of the standard graph
(screen mode, the mode, Fine and Nipple LEDs) are edited at their node in the
**Wiring** tab (*Verdrahtung*, *Standard*), not here.

Configuration and device list live in one shared state: a change saved in the
tab is immediately visible on the surface and in the list, device and bank are
kept when the tab is left and opened again, and only currently detected devices
are offered. The same action on the same control and the same scope always
produces the same configuration.

**Controls.** The control list is built from one source: inventory, notes,
absolute values, encoders and the notes of all banks. A control that is known
only to the inventory or to a single bank can therefore be selected.

* The tab shows the schematic surface from `[layouts.*]` (**Fläche**) or the
  controls as a table with the effective assignment and its origin (**Liste**;
  the only view for a device without a layout). Surface and list select alike:
  one click selects a control; the checkbox at each control (row or corner of
  the cell) adds it to the selection or takes it out, in click order, so the
  selection also works on a tablet. Shift/Ctrl-click is a shortcut for the
  same. The selection bar above the panel shows the count and the order and
  empties the selection; the list's header checkbox picks all rows.
* The panel below the surface shows the selection: **Control** with the
  assignment form and **Feedback** with the origin of the LED. With several
  controls selected the form distributes executor numbers consecutively (start
  value and step, with a preview). Changing the selection with unsaved changes
  asks first.
* **Einstellungen** in the head of the surface opens the settings of the device:
  bank size, channel and MA page of the selected bank and, for the LED device,
  the LED output (`led.output`, `led.channels`). The mode, Fine and Nipple LED
  values are edited in the Wiring tab.
* **Ohne Gerät** in the device list collects entries no connected device offers
  (see Removing).

**Actions in the form.** Hardkey, command, screen mode, select screen, encoder
click, playback target (page, kind `Button`/`Fader`, executor, button 1–3,
transport and, for absolute encoders, **Accelerated** (*Beschleunigt*)),
attribute encoder (slot or attribute name; for slots 1–4 additionally a screen
encoder 5–10 or "none") and modifier (hardkey or local). Unused fields of an
action are removed on save, so switching from hardkey to command leaves no
hardkey field behind. Page and executor are 1-based as in the MA, and `current`
is also allowed as a page. The transport `MIDI-Remote` only applies to buttons
and requires `[midi_remote] enabled = true`; a fader target does not store a
transport.

**Scope and origin.** Every assignment has a scope: **Global (all banks)**
(*Global (alle Bänke)*) or **Only this bank** (*Nur diese Bank*, an override in
`[mapping.device_banks]`). The interface shows the origin of the effective
assignment: *bank entry*, *global*, *inherited (global)* or *inherited with bank
offset* (for example, global executor 1 appears on bank 2 with bank size 5 as
executor 6). The form starts where the entry lives: an inherited target is
never silently saved as an explicit bank entry, "Only this bank" is a
deliberate decision and no longer follows the bank offset afterwards. The same
rule applies to bank 1: if a layer entry exists, it is changed, otherwise the
global level. When saving in the global scope, the form shows the raw value
that is stored without an offset.

**Removing.** **Remove assignment** (*Belegung entfernen*) deletes the entry in
the selected scope. A removed bank entry makes the inherited global assignment
visible again; a removed global entry disappears in all banks without an
override. Entries whose control no connected device offers are listed under **Ohne
Gerät** in the Devices tab and can be removed there.

**Precedence.** A **Precedence** badge (*Vorrang*) with an explanation marks
controls whose assignments hide each other, as the daemon resolves them: for
keys a layer key (`device_banks[...].keys`) wins over the playback target, a
playback target over a global key and modifier, a modifier over any key. Value
and encoder controls have no layer-key precedence and show no badge. Everything
is still saved; the badge only prevents an ineffective assignment from being
mistaken for an active one.

**Errors and conflicts.** A value rejected by the daemon (page, executor,
transport, screen encoder …) appears at the affected input field, and the
previous configuration stays active. If the configuration was changed elsewhere
in the meantime, saving reports a conflict and overwrites nothing; **Reload**
(*Neu laden*) adopts the new state, **Discard** (*Verwerfen*) closes the draft.

A control with a playback target does not trigger an additional hardkey or
command. Executor feedback exists for button targets with an LED-capable note
via `[feedback]`; faders have no feedback and no PickUp: after a page change an
executor jumps to the physical position on the next fader value.

**One learn mode.** The **Lernen** switch in the head of the surface starts
detection for the selected device; the first input decides whether it is a key
or an encoder. Only one session runs at a time, and the status of a running
session is shown in the tab.

* A known control is selected on the surface and its panel opens. Nothing is
  saved by detecting it.
* An unknown MIDI note (no binding in the selected bank) is reported as "Note n
  on channel c"; clicking a field on the surface binds it, written atomically
  into the profile of the bank.
* **Alle ungebundenen der Reihe nach** walks through the still unbound controls
  of the selected bank. Operating the control physically supplies the note;
  events on a different channel are reported and not adopted. **Fertig** writes
  the learned notes atomically into the profile; **Abbrechen** discards them.

Timeout and cancellation reset the status; the switch is usable again
afterwards. The status arrives over the WebSocket (`learn` and
`device_learn` events), not by polling.

### Settings sections and the field catalog

Settings that are not assignments are rendered from one **field catalog**
instead of per-page forms. The daemon publishes it at `GET /api/config/schema`
(see [docs/api.md](api.md) and
[ADR-0029](adr/0029-kataloggetriebene-konfigurationsoberflaeche.md)): each
field has path, group, scope, type, default, label, help and its limits. A field
that the backend adds to a known group therefore shows up in the page without a
UI change, with the same bounds the daemon enforces.

* **Placement.** Fields with scope `device` appear in the **Devices** tab,
  `mapping` fields next to the control they apply to (resolution, acceleration and
value acceleration in the panel of an encoder; the standard-graph values at their node
in the **Wiring** tab), `global` fields (web bind address and
  port) in the **General** (*Allgemein*) section of the **Advanced** page. The PIN
  switch stays in the PIN form there, because it is only valid together with a
  PIN.
* **Search and advanced fields.** The settings have a search field (*Einstellung suchen*) that
  matches title, label, help or config path. Rarely needed fields (MIDI channels, palette overrides, bind
  address …) are folded under **Extended fields** (*Erweiterte Felder*) until
  the switch is set, the search matches one, or the field holds a change.
* **Defaults.** The **Default** button (*Standard*) next to a field resets it: the key is removed from
  `config.toml` and the default (or `auto` for bindings) applies again.
* **Validation.** A value outside the catalog range is marked at the field and is
  not sent. A value the daemon refuses (unknown colour index, unknown control …)
  is shown at the same field, the previous configuration stays active and the
  draft keeps what you typed.
* **Draft.** Only changed values are sent, as a merge patch with the generation
  the page was read at. Unsaved changes survive switching tabs; the tab shows a
  dot, and **Save** (*Speichern*) or **Discard** (*Verwerfen*) is offered in the
  section. If the configuration changed elsewhere, saving reports a conflict
  and overwrites nothing (**Reload** / **Discard** as for assignments).
* **Restart.** Fields that only apply after a service restart carry a
  *Neustart* badge, and saving them says so. None of the mapping or LED fields
  needs one: they are applied by the write itself.
* **Unknown field types** (a newer daemon than UI) are shown read-only instead of
  being hidden or saved wrongly.

#### ASL LED and LED feedback

In the **Devices** tab, below the device surface:

* **ASL LED**: every `[led]` value in groups for the mode LED (device, note,
  attribute and screen colour, brightness), the Fine and Nipple LED (note,
  colours, brightnesses, control) and the extended MIDI channels. With
  `enabled = false` the fields stay editable, are marked *without effect* and
  the section explains it.
* **LED feedback per profile**: for the profile of the selected device, protocol,
  list of LED notes (with the notes the profile has) and frame interval; the
  ASL-only levels and palette appear for `asl-mk2`. A profile without
  `led_feedback` shows *not declared*: **Enable LED feedback** (*LED-Feedback aktivieren*) declares it,
  **Remove LED feedback** (*LED-Feedback entfernen*) deletes the table again.
* **Colour preview**: a colour field shows the index, the palette name where one
  exists and a swatch. The preview is computed in the browser; nothing is sent to
  a device before saving.
* **Note ownership**: a note that two LED functions (mode, Fine, Nipple, profile
  LED notes) claim is flagged at both fields, naming both functions.

#### Screen mode and encoders

The toggle keys (keys with `screen_mode = true`) are set in the assignment form
of the key in the **Devices** tab. The screen-encoder target is set per encoder
in the form of that encoder (slots 1–4 can additionally point to a screen
encoder 5–10). Wheel and attribute resolution and encoder acceleration, and the
value acceleration of accelerated value encoders, are edited in the panel of the
selected encoder as a block "applies to all …". The built-in screen mode
appears in the **Wiring** tab under *Standard*. Saved values are
active immediately, without a restart.

### Applying changes

The **MA2**, **Devices**, **Backups** and **Advanced** pages write
through the API. The **Network** page writes through NetworkManager and not to
`config.toml`; its change only becomes permanent after confirmation. Every
configuration change is validated on the server with the same rules as the
daemon start. On success the daemon writes the configuration atomically to
`/var/lib/ma2pi/config.toml`, releases held keys in reverse order, discards
pending encoder deltas and swaps the mapping without a service restart. If
credentials change, the daemon tests them first; an existing session stays
connected for pure mapping changes.

### Backups and restore

Backups are stored in `/var/lib/ma2pi/backups/`:

* `config-<timestamp>.toml` – created automatically before every write and on
  demand in the interface, rotated to the last 20 backups.
* `last-good.toml` – the previously active configuration before the current
  one.
* With `profiles_dir` a backup is a **set**: a directory `config-<timestamp>/`
  holding `config.toml` and `profiles.d/*.toml` (and `last-good/` instead of
  `last-good.toml`). A set counts as one backup for the rotation. Restoring a
  set replaces `config.toml` and the profile directory (files not in the backup
  are removed) after backing up the current set; restoring an old single file
  activates a configuration without `profiles_dir`, existing profile files stay
  on disk but are ignored.

The **Backups** page lists the backups, creates new ones and restores them after a
confirmation step. A restore is validated first; a damaged or schema-invalid
backup leaves the active configuration unchanged. After a restore with
different credentials the daemon tries to reconnect with the restored
credentials.

The full endpoint, payload and error reference is in
[`docs/api.md`](api.md).

### Migration and rollback

On installation an existing `/etc/ma2pi/config.toml` is adopted once into
`/var/lib/ma2pi/config.toml` and backed up beforehand. The file in `/etc/ma2pi`
is left in place but is no longer written. The systemd unit uses
`StateDirectory=ma2pi` and `ReadWritePaths=/var/lib/ma2pi`; only this path is
writable under `ProtectSystem=strict`.

Rollback to the old version:

```bash
sudo systemctl stop ma2pi.service
sudo install -m 0640 -o root -g ma2pi /etc/ma2pi/config.toml /var/lib/ma2pi/config.toml
sudo systemctl start ma2pi.service
```

The backups in `/var/lib/ma2pi/backups` are kept. Alternatively, the previous
version of the unit and the code can be restored; the configuration in
`/etc/ma2pi` remains available as a starting point.

## Command line

```bash
python -m ma2pi --help
python -m ma2pi --config /etc/ma2pi/config.toml --check-config
python -m ma2pi --config /var/lib/ma2pi/config.toml --split-config
python -m ma2pi --config /etc/ma2pi/config.toml --list-devices
python -m ma2pi --config /etc/ma2pi/config.toml --dump-input
python -m ma2pi --config /etc/ma2pi/config.toml --dry-run
python -m ma2pi --config /etc/ma2pi/config.toml --log-level DEBUG
```

* `--check-config` validates and exits 0, or prints `file:key: cause`
  and exits 2. With `profiles_dir` it also reports the number of profile files.
* `--split-config` moves profiles and layouts into `profiles.d/` (with backup,
  see [Device profile files](#device-profile-files-profiles_dir)).
* `--list-devices` prints path, name, vendor/product and capabilities for every
  `/dev/input/event*`. It needs Linux and `evdev`.
* `--dump-input` prints normalised events live as `kind control value=… device=… bank=… note=…`; the note is shown for MIDI inputs so a bank binding can be verified directly.
* `--dry-run` opens no socket and logs every frame it would send.

## Dry-run: expected frame sequence

`tests/test_dry_run.py` feeds this gesture through the example configuration and
asserts the exact frames below (session `0`, `maxRequests` omitted here):

| Gesture | Frame |
| --- | --- |
| MA down | `{"requestType":"hardkey","hardkey":68,"value":1.0}` |
| Fix down | `{"requestType":"hardkey","hardkey":41,"value":1.0}` |
| Fix up | `{"requestType":"hardkey","hardkey":41,"value":0.0}` |
| MA up | `{"requestType":"hardkey","hardkey":68,"value":0.0}` |
| Store down/up | `{"requestType":"hardkey","hardkey":59,"value":1.0}` / `0.0` |
| Clear down/up | `{"requestType":"hardkey","hardkey":105,"value":1.0}` / `0.0` |
| Go+ down/up | `{"requestType":"hardkey","hardkey":52,"value":1.0}` / `0.0` |
| Number 1 down/up | `{"requestType":"hardkey","hardkey":87,"value":1.0}` / `0.0` |
| Encoder 1, one detent | `{"command":"Feature $feature.1 At +1"}` |
| Encoder 2, one detent | `{"command":"Attribute \"Dimmer\" At +1 Please"}` |

MA + Fix is **Desk Lock**: MA is pressed first and held until its release, so
onPC sees the chord.

## Identifying the devices

```bash
lsusb
sudo -u ma2pi /opt/ma2pi/.venv/bin/python -m ma2pi \
    --config /etc/ma2pi/config.toml --list-devices
```

For the Cherry, keep the entry with vendor `0x046a` and the `name_contains`
filter. If several interfaces appear, the one with the most key codes is used.

The ASL MK2 E4B3 identifies as vendor `0x04d8`, product `0xe817`, and appears
as a raw MIDI node (for example `/dev/snd/midiC3D0`), not as `/dev/input/event*`.
The example config already uses `backend = "midi"` with these IDs and the note
profile. Verify the device with:

```bash
ma2pi --config /etc/ma2pi/config.toml --list-devices
sudo -u ma2pi ma2pi --config /etc/ma2pi/config.toml --dump-input
```

Each ASL button and each encoder detent must produce exactly one event
(`key … 1` / `key … 0` or `encoder encoder.N ±1`). On the verified unit a
clockwise detent yields `+1` and a counter-clockwise detent `-1`.

Reload the rules after editing:

```bash
sudo udevadm control --reload-rules
sudo udevadm trigger --subsystem-match=input --subsystem-match=sound
```

The supplied udev rules set both devices to group `ma2pi`. As a fallback the
service also joins the `audio` group, because ALSA creates MIDI nodes with
group `audio` and mode `0660`.

## Encoder protocol notes

Like ShowCockpit, slot encoders address the hardware encoders of the onPC
(verified by capture):

```json
{"requestType": "command", "command": "LUA 'gma.canbus.encoder(0,1,nil)'"}
{"requestType": "command", "command": "LUA 'gma.canbus.encoder(0,0,true)'"}
```

* Index = encoder number − 1: attribute encoders 1–4 → 0–3, screen encoders
  5–10 → 4–9.
* The second number is whole steps; remainders below one step are carried over
  per slot. `(n,0,true)`/`(n,0,false)` is the encoder press.
* The onPC routes encoders 0–3 to the current feature/window itself; there is
  no continuous `presetTypes` polling and no local bank counter; the page is
  only read on connect and shortly after a resolution change.
* A click sends the encoder press to the onPC. While `asl_button_2` is held,
  the click instead cycles the attribute's resolution in the onPC (`encoder`
  frame with `resolution`); screen encoders have no resolution.
* Fixed attribute encoders (`attribute`) keep using the native
  `{"requestType": "encoder", "name": "PAN", "value": …}` request.
* The `screen_mode` key switches to the screen encoders from
  `[mapping.screen_encoders]` (default: slot 1 → 8 … slot 4 → 5).
* Holding the momentary modifier (`[mapping.screen_mode] momentary`, by default
  MA, the Cherry logo key) while turning or pressing an encoder temporarily
  addresses the same screen encoders.

The ASL LEDs are already driven through the verified MIDI protocol (see
[`[led]`](#led)).

Capture procedure: open DevTools, filter for `?ma=1`, clear the messages,
perform the action, copy the complete JSON objects and store them as a fixture.
Record the result in a follow-up ADR to ADR-0002/0015.

