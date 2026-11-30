"""Safe, canonical TOML-shaped JSON representation of the configuration."""

from __future__ import annotations

from typing import Any

from ..config import (
    AppConfig,
    DeviceBankMapping,
    EncoderMapping,
    KeyMapping,
    LayoutCell,
    PlaybackMapping,
    PlaybackOverride,
    ProfileConfig,
)
from ..config.osc import route_as_dict


def _serialize_key(entry: KeyMapping) -> dict[str, Any]:
    if entry.hardkey is not None:
        return {"hardkey": entry.hardkey}
    if entry.command is not None:
        return {"command": entry.command}
    if entry.screen_mode:
        return {"screen_mode": True}
    if entry.encoder_press is not None:
        return {"encoder_press": entry.encoder_press}
    if entry.screen is not None:
        return {"screen": entry.screen}
    return {}


def _serialize_encoder(entry: EncoderMapping) -> dict[str, Any]:
    if entry.slot is not None:
        return {"id": entry.id, "slot": entry.slot}
    return {"id": entry.id, "attribute": entry.attribute}


def _serialize_playback(entry: PlaybackMapping) -> dict[str, Any]:
    out: dict[str, Any] = {
        "page": entry.page,
        "executor": entry.executor,
        "kind": entry.kind,
    }
    if entry.kind == "button":
        out["button"] = entry.button
    elif entry.accelerated:
        out["accelerated"] = True
    if entry.transport is not None:
        out["transport"] = entry.transport
    return out


def _serialize_playback_override(entry: PlaybackOverride) -> dict[str, Any]:
    out: dict[str, Any] = {}
    if entry.page is not None:
        out["page"] = entry.page
    if entry.executor is not None:
        out["executor"] = entry.executor
    if entry.kind is not None:
        out["kind"] = entry.kind
    if entry.button is not None:
        out["button"] = entry.button
    if entry.accelerated is not None:
        out["accelerated"] = entry.accelerated
    if entry.transport is not None:
        out["transport"] = entry.transport
    return out


def _serialize_bank_layer(layer: DeviceBankMapping) -> dict[str, Any]:
    out: dict[str, Any] = {}
    if layer.ma_page is not None:
        out["ma_page"] = layer.ma_page
    if layer.keys:
        out["keys"] = {
            ctrl: _serialize_key(entry) for ctrl, entry in layer.keys.items()
        }
    if layer.encoders:
        out["encoders"] = [
            _serialize_encoder(entry)
            for _, entry in sorted(layer.encoders.items())
        ]
    if layer.playbacks:
        out["playbacks"] = {
            ctrl: _serialize_playback_override(entry)
            for ctrl, entry in layer.playbacks.items()
        }
    return out


def _serialize_cell(cell: LayoutCell) -> dict[str, Any]:
    out: dict[str, Any] = {"label": cell.label}
    if cell.control is not None:
        out["control"] = cell.control
    if cell.col_span != 1:
        out["col_span"] = cell.col_span
    if cell.row_span != 1:
        out["row_span"] = cell.row_span
    if cell.color is not None:
        out["color"] = cell.color
    if cell.row is not None:
        out["row"] = cell.row
    if cell.col is not None:
        out["col"] = cell.col
    return out


def _serialize_profile(profile: ProfileConfig) -> dict[str, Any]:
    out: dict[str, Any] = {}
    if profile.keys:
        out["keys"] = dict(profile.keys)
    if profile.encoders:
        out["encoders"] = [
            {
                "id": enc.id,
                "control": enc.control,
                "detents_per_revolution": enc.detents_per_revolution,
                "direction": enc.direction,
                "threshold": enc.threshold,
            }
            for enc in profile.encoders
        ]
    if profile.controls:
        out["controls"] = [
            {
                "id": ctrl.id,
                "kind": ctrl.kind,
                **({"label": ctrl.label} if ctrl.label is not None else {}),
                **(
                    {"encoder_id": ctrl.encoder_id}
                    if ctrl.encoder_id is not None
                    and ctrl.id != f"encoder.{ctrl.encoder_id}"
                    else {}
                ),
            }
            for ctrl in profile.controls
        ]
    if profile.banks:
        out["banks"] = [
            {
                "number": bank.number,
                "channel": bank.channel,
                "notes": {str(note): ctrl for note, ctrl in bank.notes.items()},
            }
            for bank in profile.banks
        ]
    else:
        if profile.notes:
            out["notes"] = {
                str(note): ctrl for note, ctrl in profile.notes.items()
            }
        if profile.midi_encoders:
            out["midi_encoders"] = [
                {
                    "id": enc.id,
                    "note": enc.note,
                    "cw_velocity": enc.cw_velocity,
                    "ccw_velocity": enc.ccw_velocity,
                    "direction": enc.direction,
                }
                for enc in profile.midi_encoders
            ]
        if profile.midi_values:
            out["midi_values"] = [
                {"control": val.control, "note": val.note, "kind": val.kind}
                for val in profile.midi_values
            ]
    if profile.led_feedback is not None:
        fb = profile.led_feedback
        fb_out: dict[str, Any] = {
            "protocol": fb.protocol,
            "enabled": fb.enabled,
            "frame_interval_ms": fb.frame_interval_ms,
        }
        if fb.notes is not None:
            fb_out["led_notes"] = list(fb.notes)
        if fb.protocol == "asl-mk2":
            fb_out["bright_level"] = fb.bright_level
            fb_out["dark_level"] = fb.dark_level
            if fb.colors:
                fb_out["colors"] = dict(fb.colors)
        out["led_feedback"] = fb_out
    return out


def redacted_config(config: AppConfig) -> dict[str, Any]:
    """Return the configuration in canonical TOML shape without secrets.

    The password value, its file and its environment variable name never leave
    the daemon.  ``password_set``, ``pin_set`` and ``token_set`` tell the UI
    whether secrets are configured, while every other section matches the schema
    accepted by ``PUT /api/config`` and ``POST /api/config/validate``.
    """

    ma2 = config.ma2
    mapping = config.mapping
    res = mapping.resolution
    acc = mapping.acceleration
    vacc = mapping.value_acceleration
    led = config.led
    midi_remote = config.midi_remote
    midi_remote_out: dict[str, Any] = {
        "enabled": midi_remote.enabled,
        "port": midi_remote.port,
        "channels": list(midi_remote.channels),
        "sync": midi_remote.sync,
        "telnet_port": midi_remote.telnet_port,
    }
    if midi_remote.host is not None:
        midi_remote_out["host"] = midi_remote.host

    led_out: dict[str, Any] = {
        "enabled": led.enabled,
        "note": led.note,
        "attribute_color": led.attribute_color,
        "screen_color": led.screen_color,
        "brightness": led.brightness,
        "brightness_channel": led.brightness_channel,
        "color_channel": led.color_channel,
        "nipple_note": led.nipple_note,
        "nipple_idle_color": led.nipple_idle_color,
        "nipple_idle_brightness": led.nipple_idle_brightness,
        "nipple_pressed_color": led.nipple_pressed_color,
        "nipple_pressed_brightness": led.nipple_pressed_brightness,
        "fine_note": led.fine_note,
        "fine_color": led.fine_color,
        "fine_idle_brightness": led.fine_idle_brightness,
        "fine_pressed_brightness": led.fine_pressed_brightness,
        "fine_control": led.fine_control,
        "nipple_control": led.nipple_control,
    }
    if led.device is not None:
        led_out["device"] = led.device

    res_mods = {
        key: value
        for key, value in (
            ("fine", res.fine_modifier),
            ("ultra", res.ultra_modifier),
            ("cycle", res.cycle_modifier),
        )
        if value
    }

    device_banks_out: dict[str, Any] = {}
    for dev_name, settings in mapping.device_banks.items():
        dev_table: dict[str, Any] = {}
        if settings.bank_size is not None:
            dev_table["bank_size"] = settings.bank_size
        if settings.software_banks:
            dev_table["software_banks"] = True
        if settings.hardware_bank is not None:
            dev_table["hardware_bank"] = settings.hardware_bank
        for bank_num, layer in sorted(settings.banks.items()):
            dev_table[str(bank_num)] = _serialize_bank_layer(layer)
        device_banks_out[dev_name] = dev_table

    layouts_out: dict[str, Any] = {}
    for profile_key, layout in config.layouts.items():
        layout_key = layout.name or profile_key
        layouts_out[layout_key] = {
            "profile": layout.profile,
            "columns": layout.columns,
            "rows": [
                {"cells": [_serialize_cell(cell) for cell in row.cells]}
                for row in layout.rows
            ],
        }

    return {
        "schema_version": config.schema_version,
        "ma2": {
            "host": ma2.host,
            "port": ma2.port,
            "path": ma2.path,
            "username": ma2.username,
            "keepalive_interval": ma2.keepalive_interval,
            "login_timeout": ma2.login_timeout,
            "hardkey_transport": ma2.hardkey_transport,
            "hardkey_hold_threshold": ma2.hardkey_hold_threshold,
            "hardkey_press_value": ma2.hardkey_press_value,
            "hardkey_release_value": ma2.hardkey_release_value,
            "page_refresh_interval": ma2.page_refresh_interval,
            "password_set": bool(ma2.password_file or ma2.password_env),
        },
        "devices": {
            name: {
                "vendor_id": dev.vendor_id,
                "product_id": dev.product_id,
                **(
                    {"name_contains": dev.name_contains}
                    if dev.name_contains is not None
                    else {}
                ),
                "profile": dev.profile,
                "backend": dev.backend,
            }
            for name, dev in config.devices.items()
        },
        "profiles": {
            name: _serialize_profile(prof)
            for name, prof in config.profiles.items()
        },
        "mapping": {
            "modifiers": {
                ctrl: ({"local": True} if mod.local else {"hardkey": mod.hardkey})
                for ctrl, mod in mapping.modifiers.items()
            },
            "keys": {
                ctrl: _serialize_key(entry)
                for ctrl, entry in mapping.keys.items()
            },
            "encoders": [_serialize_encoder(enc) for enc in mapping.encoders],
            "screen_encoders": {
                str(slot): num for slot, num in mapping.screen_encoders.items()
            },
            "playbacks": {
                ctrl: _serialize_playback(entry)
                for ctrl, entry in mapping.playbacks.items()
            },
            "device_banks": device_banks_out,
            "bank_select": {
                "modifier": mapping.bank_select.modifier,
                "assign": [
                    {"control": row.control, "device": row.device, "bank": row.bank}
                    for row in mapping.bank_select.assign
                ],
            },
            "combined_executors": mapping.combined_executors,
            "topology_interval_ms": mapping.topology_interval_ms,
            "screen_mode": {"momentary": mapping.screen_mode.momentary},
            "encoder_acceleration": {
                "curve": acc.curve,
                "window": acc.window,
                "max_multiplier": acc.max_multiplier,
            },
            "value_acceleration": {
                "curve": vacc.curve,
                "window": vacc.window,
                "slow_rate": vacc.slow_rate,
                "fast_rate": vacc.fast_rate,
                "max_multiplier": vacc.max_multiplier,
                "max_speed": vacc.max_speed,
            },
            "encoder_resolution": {
                "wheel": {
                    "normal": res.wheel.normal,
                    "fine": res.wheel.fine,
                    "ultra": res.wheel.ultra,
                },
                "attribute": {
                    "normal": res.attribute.normal,
                    "fine": res.attribute.fine,
                    "ultra": res.attribute.ultra,
                },
                "modifiers": res_mods,
            },
        },
        "hardkeys": {
            name: {"code": hc.code, "verified": hc.verified}
            for name, hc in config.hardkeys.items()
        },
        "layouts": layouts_out,
        "reconnect": {
            "initial_delay": config.reconnect.initial_delay,
            "max_delay": config.reconnect.max_delay,
            "jitter": config.reconnect.jitter,
            "login_failure_delay": config.reconnect.login_failure_delay,
        },
        "rate_limit": {
            "messages_per_second": config.rate_limit.messages_per_second,
            "burst": config.rate_limit.burst,
            "encoder_base_interval": config.rate_limit.encoder_base_interval,
            "encoder_stream_penalty": config.rate_limit.encoder_stream_penalty,
            "encoder_idle_base": config.rate_limit.encoder_idle_base,
            "encoder_idle_penalty": config.rate_limit.encoder_idle_penalty,
            "max_pending_delta": config.rate_limit.max_pending_delta,
        },
        "logging": {"level": config.logging.level},
        "web": {
            "bind": config.web.bind,
            "port": config.web.port,
            "pin_enabled": config.web.pin_enabled,
            "pin_set": bool(config.web.pin),
        },
        "led": led_out,
        "feedback": {
            "enabled": config.feedback.enabled,
            "interval_ms": config.feedback.interval_ms,
            "off_state": config.feedback.off_state,
            "fallback_color": config.feedback.fallback_color,
            "bank_indicator_ms": config.feedback.bank_indicator_ms,
            "bank_indicator_color": config.feedback.bank_indicator_color,
        },
        "screen_helper": {
            "enabled": config.screen_helper.enabled,
            "host": config.screen_helper.host,
            "port": config.screen_helper.port,
        },
        "midi_remote": midi_remote_out,
        "power": {
            "enabled": config.power.enabled,
            "combo": config.power.combo,
            "hold_controls": list(config.power.hold_controls),
            "confirm_control": config.power.confirm_control,
            "confirm_presses": config.power.confirm_presses,
            "console_notice": config.power.console_notice,
        },
        "mcp": {
            "write": config.mcp.write,
            "allow_commands": config.mcp.allow_commands,
            "token_set": bool(config.mcp.token),
        },
        "osc": _serialize_osc(config),
        "graph": {"active": config.graph.active},
        "graphs": {
            gid: serialize_graph(graph) for gid, graph in config.graphs.items()
        },
    }


def _serialize_osc(config: AppConfig) -> dict[str, Any]:
    osc = config.osc
    msc: dict[str, Any] = {
        "port": osc.msc.port,
        "page": osc.msc.page,
        "exec": osc.msc.exec,
        "protocols": list(osc.msc.protocols),
        "mode": osc.msc.mode,
        "enabled": osc.msc.enabled,
        "send": osc.msc.send,
        "device": osc.msc.device,
        "group": osc.msc.group,
    }
    if osc.msc.host is not None:
        msc["host"] = osc.msc.host
    return {
        "enabled": osc.enabled,
        "bind": osc.bind,
        "port": osc.port,
        "allow_commands": osc.allow_commands,
        "msc": msc,
        "routes": [route_as_dict(route) for route in osc.routes],
        "out": {
            "enabled": osc.out.enabled,
            "port": osc.out.port,
            "mode": osc.out.mode,
            "protocols": list(osc.out.protocols),
            "targets": [{"host": item.host, "port": item.port} for item in osc.out.targets],
            "messages": [
                {"executor": f"{item.page}.{item.exec}", "address": item.address}
                for item in osc.out.messages
            ],
            "device": osc.out.device,
            "group": osc.out.group,
        },
    }


def serialize_graph(graph) -> dict[str, Any]:
    """One graph in the shape of ``[graphs.<id>]`` (also used for the standard graph)."""

    nodes: dict[str, Any] = {}
    for node_id, node in graph.nodes.items():
        item: dict[str, Any] = {"type": node.type, **node.params}
        if node.x is not None:
            item["x"] = node.x
        if node.y is not None:
            item["y"] = node.y
        nodes[node_id] = item
    return {
        "title": graph.title,
        "nodes": nodes,
        "wires": dict(graph.wires),
    }
