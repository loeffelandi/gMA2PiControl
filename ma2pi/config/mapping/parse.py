from __future__ import annotations

from typing import Any, Mapping

from ... import hardkeys
from ..devices import DeviceConfig
from ..errors import ConfigError
from ..fields import bool_, choice, float_, int_, reject_unknown, require, string, table
from ..mapping.model import AccelerationSettings, DeviceBankMapping, DeviceBankSettings, EncoderMapping, KeyMapping, MappingSettings, ModifierMapping, PlaybackMapping, PlaybackOverride, ResolutionSet, ResolutionSettings, ValueAccelerationSettings
from ..mapping.playbacks import parse_transport
from ..profiles.model import ProfileConfig


def _parse_key_mapping(
    item: Mapping[str, Any],
    item_path: str,
    control: str,
    controls: set[str],
) -> KeyMapping:
    reject_unknown(
        item, {"hardkey", "command", "screen_mode", "encoder_press", "screen"}, item_path
    )
    if control not in controls:
        raise ConfigError(item_path, f"Control {control!r} kommt in keinem Profil vor")
    kinds = [
        name
        for name in ("hardkey", "command", "screen_mode", "encoder_press", "screen")
        if name in item
    ]
    if len(kinds) != 1:
        raise ConfigError(
            item_path,
            "genau eines von hardkey, command, screen_mode, encoder_press oder screen angeben",
        )
    kind = kinds[0]
    if kind == "hardkey":
        _validate_hardkey(item["hardkey"], f"{item_path}.hardkey")
        return KeyMapping(hardkey=item["hardkey"])
    if kind == "command":
        return KeyMapping(command=string(item["command"], f"{item_path}.command"))
    if kind == "screen_mode":
        return KeyMapping(
            screen_mode=bool_(item["screen_mode"], f"{item_path}.screen_mode")
        )
    if kind == "screen":
        screen = int_(item["screen"], f"{item_path}.screen")
        if not 1 <= screen <= 6:
            raise ConfigError(f"{item_path}.screen", "muss zwischen 1 und 6 liegen")
        return KeyMapping(screen=screen)
    slot = int_(item["encoder_press"], f"{item_path}.encoder_press")
    if not 1 <= slot <= 8:
        raise ConfigError(f"{item_path}.encoder_press", "muss zwischen 1 und 8 liegen")
    return KeyMapping(encoder_press=slot)


def _parse_encoder_mapping(
    item: Mapping[str, Any], item_path: str, encoder_ids: set[int]
) -> EncoderMapping:
    reject_unknown(item, {"id", "slot", "attribute"}, item_path)
    enc_id = int_(require(item, "id", item_path), f"{item_path}.id")
    if enc_id <= 0:
        raise ConfigError(f"{item_path}.id", "muss größer 0 sein")
    if enc_id not in encoder_ids:
        raise ConfigError(
            f"{item_path}.id", f"Encoder-ID {enc_id} kommt in keinem Profil vor"
        )
    has_slot = "slot" in item
    has_attribute = "attribute" in item
    if has_slot == has_attribute:
        raise ConfigError(item_path, "genau eines von slot oder attribute angeben")
    if has_slot:
        slot = int_(item["slot"], f"{item_path}.slot")
        if not 1 <= slot <= 8:
            raise ConfigError(f"{item_path}.slot", "muss zwischen 1 und 8 liegen")
        return EncoderMapping(id=enc_id, slot=slot)
    attribute = string(item["attribute"], f"{item_path}.attribute")
    return EncoderMapping(id=enc_id, attribute=attribute)


def parse_mapping(
    raw: Any,
    profiles: Mapping[str, ProfileConfig],
    devices: Mapping[str, DeviceConfig] | None = None,
) -> MappingSettings:
    path = "mapping"
    data = table(raw, path)
    reject_unknown(
        data,
        {
            "modifiers",
            "keys",
            "encoders",
            "screen_encoders",
            "playbacks",
            "device_banks",
            "encoder_acceleration",
            "value_acceleration",
            "encoder_resolution",
            "combined_executors",
            "topology_interval_ms",
        },
        path,
    )
    controls: set[str] = set()
    value_kinds: dict[str, str] = {}
    encoder_ids: set[int] = set()
    for profile in profiles.values():
        controls.update(profile.control_names)
        value_kinds.update(profile.control_kinds)
        encoder_ids.update(profile.relative_encoder_ids.values())

    modifiers_raw = table(data.get("modifiers", {}), f"{path}.modifiers")
    modifiers: dict[str, ModifierMapping] = {}
    for control, entry in modifiers_raw.items():
        item_path = f"{path}.modifiers.{control}"
        item = table(entry, item_path)
        reject_unknown(item, {"hardkey", "local"}, item_path)
        if control not in controls:
            raise ConfigError(item_path, f"Control {control!r} kommt in keinem Profil vor")
        if "hardkey" in item and "local" in item:
            raise ConfigError(item_path, "hardkey und local schließen sich aus")
        if "local" in item:
            modifiers[control] = ModifierMapping(local=bool_(item["local"], f"{item_path}.local"))
            continue
        hardkey = require(item, "hardkey", item_path)
        _validate_hardkey(hardkey, f"{item_path}.hardkey")
        modifiers[control] = ModifierMapping(hardkey=hardkey)

    keys_raw = table(data.get("keys", {}), f"{path}.keys")
    keys: dict[str, KeyMapping] = {}
    for control, entry in keys_raw.items():
        item_path = f"{path}.keys.{control}"
        keys[control] = _parse_key_mapping(
            table(entry, item_path), item_path, control, controls
        )

    encoders_raw = data.get("encoders", [])
    if not isinstance(encoders_raw, list):
        raise ConfigError(f"{path}.encoders", "muss ein Array of Tables sein")
    encoders: list[EncoderMapping] = []
    seen_ids: set[int] = set()
    for index, raw_encoder in enumerate(encoders_raw):
        item_path = f"{path}.encoders[{index}]"
        mapping = _parse_encoder_mapping(
            table(raw_encoder, item_path), item_path, encoder_ids
        )
        if mapping.id in seen_ids:
            raise ConfigError(f"{item_path}.id", f"doppelte Encoder-ID {mapping.id}")
        seen_ids.add(mapping.id)
        encoders.append(mapping)

    screen_raw = table(data.get("screen_encoders", {}), f"{path}.screen_encoders")
    screen_encoders: dict[int, int] = {}
    for slot_key, name in screen_raw.items():
        slot_path = f"{path}.screen_encoders.{slot_key}"
        try:
            slot = int(slot_key)
        except (TypeError, ValueError) as exc:
            raise ConfigError(slot_path, "muss zwischen 1 und 4 liegen") from exc
        if not 1 <= slot <= 4:
            raise ConfigError(slot_path, "muss zwischen 1 und 4 liegen")
        if isinstance(name, str) and name.strip().isdigit():
            name = int(name)
        number = int_(name, slot_path)
        if not 5 <= number <= 10:
            raise ConfigError(slot_path, "Screen-Encoder muss zwischen 5 und 10 liegen")
        screen_encoders[slot] = number

    acceleration = _parse_acceleration(data.get("encoder_acceleration"))
    value_acceleration = _parse_value_acceleration(data.get("value_acceleration"))
    resolution = _parse_resolution(data.get("encoder_resolution"), modifiers)
    combined_executors = choice(
        data.get("combined_executors", "auto"),
        f"{path}.combined_executors",
        {"auto", "off"},
    )
    topology_interval_ms = int_(
        data.get("topology_interval_ms", 2000), f"{path}.topology_interval_ms"
    )
    if not 500 <= topology_interval_ms <= 10000:
        raise ConfigError(
            f"{path}.topology_interval_ms", "muss zwischen 500 und 10000 liegen"
        )

    playbacks_raw = table(data.get("playbacks", {}), f"{path}.playbacks")
    playbacks: dict[str, PlaybackMapping] = {}
    for control, entry in playbacks_raw.items():
        item_path = f"{path}.playbacks.{control}"
        item = table(entry, item_path)
        reject_unknown(
            item, {"page", "executor", "kind", "button", "accelerated", "transport"}, item_path
        )
        if control not in controls:
            raise ConfigError(item_path, f"Control {control!r} kommt in keinem Profil vor")
        page_raw = require(item, "page", item_path)
        if page_raw == "current":
            page: int | str = "current"
        else:
            page = int_(page_raw, f"{item_path}.page")
            if page < 1:
                raise ConfigError(f"{item_path}.page", "muss mindestens 1 sein oder \"current\"")
        executor = int_(require(item, "executor", item_path), f"{item_path}.executor")
        if executor < 1:
            raise ConfigError(f"{item_path}.executor", "muss mindestens 1 sein")
        kind = choice(item.get("kind", "button"), f"{item_path}.kind", {"button", "fader"})
        if kind == "fader":
            if "button" in item:
                raise ConfigError(
                    f"{item_path}.button", "button ist nur bei kind = \"button\" erlaubt"
                )
            button = 1
        else:
            button = int_(item.get("button", 1), f"{item_path}.button")
            if not 1 <= button <= 3:
                raise ConfigError(f"{item_path}.button", "muss zwischen 1 und 3 liegen")
        accelerated = bool_(
            item.get("accelerated", False), f"{item_path}.accelerated"
        )
        if accelerated:
            if kind != "fader":
                raise ConfigError(
                    f"{item_path}.accelerated",
                    'nur bei kind = "fader" erlaubt',
                )
            if value_kinds.get(control) != "encoder":
                raise ConfigError(
                    f"{item_path}.accelerated",
                    "nur für absolute Encoder erlaubt",
                )
        transport = parse_transport(item, item_path)
        playbacks[control] = PlaybackMapping(
            page, executor, kind, button, accelerated, transport
        )

    device_banks: dict[str, DeviceBankSettings] = {}
    banks_raw = table(data.get("device_banks", {}), f"{path}.device_banks")
    for device_name, raw_device in banks_raw.items():
        device_path = f"{path}.device_banks.{device_name}"
        device_item = table(raw_device, device_path)
        if not devices or device_name not in devices:
            raise ConfigError(device_path, f"unbekanntes Gerät {device_name!r}")
        profile = profiles[devices[device_name].profile]
        valid_banks = {bank.number for bank in profile.banks} or {1}
        for key in device_item:
            if key != "bank_size":
                try:
                    int(key)
                except (TypeError, ValueError) as exc:
                    raise ConfigError(
                        device_path, f"unbekannter Schlüssel: {key}"
                    ) from exc
        bank_size: int | None = None
        if "bank_size" in device_item:
            bank_size = int_(device_item["bank_size"], f"{device_path}.bank_size")
            if bank_size < 1:
                raise ConfigError(f"{device_path}.bank_size", "muss mindestens 1 sein")
        layers: dict[int, DeviceBankMapping] = {}
        for key, raw_layer in device_item.items():
            if key == "bank_size":
                continue
            number = int(key)
            layer_path = f"{device_path}.{key}"
            if not 1 <= number <= 16:
                raise ConfigError(layer_path, "Bank muss zwischen 1 und 16 liegen")
            if number not in valid_banks:
                raise ConfigError(
                    layer_path, f"Bank {number} ist im Profil nicht definiert"
                )
            layer_item = table(raw_layer, layer_path)
            reject_unknown(
                layer_item, {"ma_page", "keys", "encoders", "playbacks"}, layer_path
            )
            ma_page: int | None = None
            if "ma_page" in layer_item:
                ma_page = int_(layer_item["ma_page"], f"{layer_path}.ma_page")
                if ma_page < 1:
                    raise ConfigError(f"{layer_path}.ma_page", "muss mindestens 1 sein")
            layer_keys: dict[str, KeyMapping] = {}
            layer_controls = profile.control_names
            layer_keys_raw = table(
                layer_item.get("keys", {}), f"{layer_path}.keys"
            )
            for control, entry in layer_keys_raw.items():
                item_path = f"{layer_path}.keys.{control}"
                layer_keys[control] = _parse_key_mapping(
                    table(entry, item_path), item_path, control, layer_controls
                )
            layer_encoders: dict[int, EncoderMapping] = {}
            profile_encoder_ids = set(profile.relative_encoder_ids.values())
            layer_encoders_raw = layer_item.get("encoders", [])
            if not isinstance(layer_encoders_raw, list):
                raise ConfigError(
                    f"{layer_path}.encoders", "muss ein Array of Tables sein"
                )
            for index, raw_encoder in enumerate(layer_encoders_raw):
                item_path = f"{layer_path}.encoders[{index}]"
                mapping = _parse_encoder_mapping(
                    table(raw_encoder, item_path),
                    item_path,
                    profile_encoder_ids,
                )
                if mapping.id in layer_encoders:
                    raise ConfigError(
                        f"{item_path}.id", f"doppelte Encoder-ID {mapping.id}"
                    )
                layer_encoders[mapping.id] = mapping
            layer_playbacks: dict[str, PlaybackOverride] = {}
            layer_playbacks_raw = table(
                layer_item.get("playbacks", {}), f"{layer_path}.playbacks"
            )
            for control, entry in layer_playbacks_raw.items():
                item_path = f"{layer_path}.playbacks.{control}"
                item = table(entry, item_path)
                reject_unknown(
                    item,
                    {"page", "executor", "kind", "button", "accelerated", "transport"},
                    item_path,
                )
                if control not in layer_controls:
                    raise ConfigError(
                        item_path,
                        f"Control {control!r} kommt im Profil {device_name!r} nicht vor",
                    )
                if not item:
                    raise ConfigError(item_path, "mindestens ein Feld angeben")
                page: int | str | None = None
                if "page" in item:
                    if item["page"] == "current":
                        page = "current"
                    else:
                        page = int_(item["page"], f"{item_path}.page")
                        if page < 1:
                            raise ConfigError(
                                f"{item_path}.page",
                                'muss mindestens 1 sein oder "current"',
                            )
                executor: int | None = None
                if "executor" in item:
                    executor = int_(item["executor"], f"{item_path}.executor")
                    if executor < 1:
                        raise ConfigError(
                            f"{item_path}.executor", "muss mindestens 1 sein"
                        )
                kind: str | None = None
                if "kind" in item:
                    kind = choice(
                        item["kind"], f"{item_path}.kind", {"button", "fader"}
                    )
                button: int | None = None
                if "button" in item:
                    button = int_(item["button"], f"{item_path}.button")
                    if not 1 <= button <= 3:
                        raise ConfigError(
                            f"{item_path}.button", "muss zwischen 1 und 3 liegen"
                        )
                    if kind == "fader":
                        raise ConfigError(
                            f"{item_path}.button",
                            'button ist nur bei kind = "button" erlaubt',
                        )
                base = playbacks.get(control)
                effective_kind = kind or (base.kind if base is not None else "button")
                if button is not None and effective_kind == "fader":
                    raise ConfigError(
                        f"{item_path}.button",
                        'button ist nur bei kind = "button" erlaubt',
                    )
                accelerated: bool | None = None
                if "accelerated" in item:
                    accelerated = bool_(
                        item["accelerated"], f"{item_path}.accelerated"
                    )
                    if accelerated:
                        if effective_kind != "fader":
                            raise ConfigError(
                                f"{item_path}.accelerated",
                                'nur bei kind = "fader" erlaubt',
                            )
                        if value_kinds.get(control) != "encoder":
                            raise ConfigError(
                                f"{item_path}.accelerated",
                                "nur für absolute Encoder erlaubt",
                            )
                if executor is None and base is None:
                    raise ConfigError(item_path, "Executor fehlt und es gibt kein globales Ziel")
                if page is None and base is None:
                    raise ConfigError(item_path, "Page fehlt und es gibt kein globales Ziel")
                layer_playbacks[control] = PlaybackOverride(
                    page, executor, kind, button, accelerated, parse_transport(item, item_path)
                )
            layers[number] = DeviceBankMapping(
                ma_page, layer_keys, layer_encoders, layer_playbacks
            )
        device_banks[device_name] = DeviceBankSettings(bank_size, layers)

    return MappingSettings(
        modifiers=modifiers,
        keys=keys,
        encoders=tuple(encoders),
        screen_encoders=screen_encoders,
        playbacks=playbacks,
        device_banks=device_banks,
        acceleration=acceleration,
        value_acceleration=value_acceleration,
        resolution=resolution,
        combined_executors=combined_executors,
        topology_interval_ms=topology_interval_ms,
    )


def _validate_hardkey(value: Any, path: str) -> None:
    if not isinstance(value, str):
        raise ConfigError(path, "muss ein Hardkey-Name sein")
    try:
        hardkeys.resolve(value)
    except hardkeys.UnknownHardkey as exc:
        raise ConfigError(path, f"unbekannter Hardkey {value!r}") from exc


def _parse_acceleration(raw: Any) -> AccelerationSettings:
    if raw is None:
        return AccelerationSettings()
    path = "mapping.encoder_acceleration"
    data = table(raw, path)
    reject_unknown(data, {"curve", "window", "max_multiplier"}, path)
    curve = choice(
        data.get("curve", "none"),
        f"{path}.curve",
        {"none", "linear", "exponential", "exponentiell"},
    )
    window = float_(data.get("window", 0.10), f"{path}.window")
    if window <= 0:
        raise ConfigError(f"{path}.window", "muss größer 0 sein")
    maximum = float_(data.get("max_multiplier", 4.0), f"{path}.max_multiplier")
    if maximum < 1:
        raise ConfigError(f"{path}.max_multiplier", "muss mindestens 1 sein")
    return AccelerationSettings(curve, window, maximum)


def _parse_value_acceleration(raw: Any) -> ValueAccelerationSettings:
    defaults = ValueAccelerationSettings()
    if raw is None:
        return defaults
    path = "mapping.value_acceleration"
    data = table(raw, path)
    reject_unknown(
        data, {"curve", "window", "slow_rate", "fast_rate", "max_multiplier"}, path
    )
    curve = choice(
        data.get("curve", defaults.curve),
        f"{path}.curve",
        {"none", "linear", "exponential", "exponentiell"},
    )
    if curve == "exponentiell":
        curve = "exponential"
    window = float_(data.get("window", defaults.window), f"{path}.window")
    if window <= 0:
        raise ConfigError(f"{path}.window", "muss größer 0 sein")
    slow_rate = int_(data.get("slow_rate", defaults.slow_rate), f"{path}.slow_rate")
    if slow_rate < 1:
        raise ConfigError(f"{path}.slow_rate", "muss mindestens 1 sein")
    fast_rate = int_(data.get("fast_rate", defaults.fast_rate), f"{path}.fast_rate")
    if fast_rate <= slow_rate:
        raise ConfigError(f"{path}.fast_rate", "muss größer als slow_rate sein")
    maximum = float_(
        data.get("max_multiplier", defaults.max_multiplier), f"{path}.max_multiplier"
    )
    if maximum < 1:
        raise ConfigError(f"{path}.max_multiplier", "muss mindestens 1 sein")
    return ValueAccelerationSettings(curve, window, slow_rate, fast_rate, maximum)


def _parse_resolution(raw: Any, modifiers: Mapping[str, ModifierMapping]) -> ResolutionSettings:
    if raw is None:
        return ResolutionSettings()
    path = "mapping.encoder_resolution"
    data = table(raw, path)
    reject_unknown(data, {"wheel", "attribute", "modifiers"}, path)

    def parse_set(value: Any, sub_path: str, default: ResolutionSet) -> ResolutionSet:
        if value is None:
            return default
        item = table(value, sub_path)
        reject_unknown(item, {"normal", "fine", "ultra"}, sub_path)
        values = {}
        for key, fallback in (
            ("normal", default.normal),
            ("fine", default.fine),
            ("ultra", default.ultra),
        ):
            number = float_(item.get(key, fallback), f"{sub_path}.{key}")
            if number <= 0:
                raise ConfigError(f"{sub_path}.{key}", "muss größer 0 sein")
            values[key] = number
        return ResolutionSet(**values)

    wheel = parse_set(data.get("wheel"), f"{path}.wheel", ResolutionSet(1.0, 0.25, 0.1))
    attribute = parse_set(data.get("attribute"), f"{path}.attribute", ResolutionSet(1.0, 0.1, 0.01))
    mods = table(data.get("modifiers", {}), f"{path}.modifiers")
    reject_unknown(mods, {"fine", "ultra", "cycle"}, f"{path}.modifiers")
    fine = string(mods["fine"], f"{path}.modifiers.fine") if "fine" in mods else ""
    ultra = string(mods["ultra"], f"{path}.modifiers.ultra") if "ultra" in mods else ""
    cycle = string(mods["cycle"], f"{path}.modifiers.cycle") if "cycle" in mods else ""
    for key, name in (("fine", fine), ("ultra", ultra), ("cycle", cycle)):
        if not name:
            continue
        if name not in modifiers:
            raise ConfigError(f"{path}.modifiers.{key}", f"Modifier {name!r} ist nicht definiert")
        if not modifiers[name].local:
            raise ConfigError(f"{path}.modifiers.{key}", f"Modifier {name!r} muss local sein")
    return ResolutionSettings(
        wheel=wheel,
        attribute=attribute,
        fine_modifier=fine,
        ultra_modifier=ultra,
        cycle_modifier=cycle,
    )
