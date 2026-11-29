"""``[[mapping.encoders]]`` and ``[mapping.screen_encoders]``."""

from __future__ import annotations

from typing import Any, Mapping

from ..errors import ConfigError
from .. import limits as lim
from ..fields import int_, reject_unknown, require, string, table
from .model import EncoderMapping


def parse_encoder_mapping(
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
        if not lim.ENCODER_SLOT_MIN <= slot <= lim.ENCODER_SLOT_MAX:
            raise ConfigError(
                f"{item_path}.slot",
                f"muss zwischen {lim.ENCODER_SLOT_MIN} und {lim.ENCODER_SLOT_MAX} liegen",
            )
        return EncoderMapping(id=enc_id, slot=slot)
    attribute = string(item["attribute"], f"{item_path}.attribute")
    return EncoderMapping(id=enc_id, attribute=attribute)


def parse_encoders(
    raw: Any, path: str, encoder_ids: set[int]
) -> dict[int, EncoderMapping]:
    """``raw`` is an array of tables at ``path``; the result is keyed by encoder ID."""

    if not isinstance(raw, list):
        raise ConfigError(path, "muss ein Array of Tables sein")
    encoders: dict[int, EncoderMapping] = {}
    for index, raw_encoder in enumerate(raw):
        item_path = f"{path}[{index}]"
        mapping = parse_encoder_mapping(table(raw_encoder, item_path), item_path, encoder_ids)
        if mapping.id in encoders:
            raise ConfigError(f"{item_path}.id", f"doppelte Encoder-ID {mapping.id}")
        encoders[mapping.id] = mapping
    return encoders


def parse_screen_encoders(data: Mapping[str, Any], path: str) -> dict[int, int]:
    screen_raw = table(data.get("screen_encoders", {}), f"{path}.screen_encoders")
    screen_encoders: dict[int, int] = {}
    slot_range = f"muss zwischen {lim.SCREEN_SLOT_MIN} und {lim.SCREEN_SLOT_MAX} liegen"
    for slot_key, name in screen_raw.items():
        slot_path = f"{path}.screen_encoders.{slot_key}"
        try:
            slot = int(slot_key)
        except (TypeError, ValueError) as exc:
            raise ConfigError(slot_path, slot_range) from exc
        if not lim.SCREEN_SLOT_MIN <= slot <= lim.SCREEN_SLOT_MAX:
            raise ConfigError(slot_path, slot_range)
        if isinstance(name, str) and name.strip().isdigit():
            name = int(name)
        number = int_(name, slot_path)
        if not lim.SCREEN_ENCODER_MIN <= number <= lim.SCREEN_ENCODER_MAX:
            raise ConfigError(
                slot_path,
                f"Screen-Encoder muss zwischen {lim.SCREEN_ENCODER_MIN} und "
                f"{lim.SCREEN_ENCODER_MAX} liegen",
            )
        screen_encoders[slot] = number
    return screen_encoders
