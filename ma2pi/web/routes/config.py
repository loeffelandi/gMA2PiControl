"""``/api/config``, validation and the connection test."""

from __future__ import annotations

import dataclasses
import hashlib
import json
from functools import lru_cache
from typing import Any

from aiohttp import web

from ...config.catalog import catalog_payload
from ...i18n import language_of, localize, localize_detail, request_language
from ...runtime import ApplyBusy, StaleConfig
from ..deps import etag, json_body, parse_etag, require_store
from ..errors import apply_error, json_error
from ..keys import BUS_KEY, PIN_SESSIONS_KEY
from ..serialize import redacted_config
from .auth import set_pin_cookie


def _sanitize_web_config_patch(body: dict[str, Any]) -> dict[str, Any]:
    cleaned = dict(body)
    ma2 = cleaned.get("ma2")
    if isinstance(ma2, dict):
        ma2 = dict(ma2)
        ma2.pop("password_file", None)
        ma2.pop("password_env", None)
        cleaned["ma2"] = ma2
    return cleaned


async def get_config(request: web.Request) -> web.Response:
    store = require_store(request)
    response = web.json_response(redacted_config(store.config))
    response.headers["ETag"] = etag(store.generation)
    return response


@lru_cache(maxsize=4)
def _schema_body(language: str) -> tuple[str, str]:
    """Serialised catalog and its ETag; it only changes with a new release."""

    text = json.dumps(localize(catalog_payload(), language), ensure_ascii=False, sort_keys=True)
    return text, '"' + hashlib.sha256(text.encode()).hexdigest()[:16] + '"'


async def get_config_schema(request: web.Request) -> web.Response:
    """The field catalog: independent of values, devices and secrets."""

    text, tag = _schema_body(language_of(request.headers))
    headers = {
        "ETag": tag,
        "Cache-Control": "private, max-age=300, must-revalidate",
        "Vary": "Accept-Language",
    }
    if request.headers.get("If-None-Match") == tag:
        return web.Response(status=304, headers=headers)
    return web.Response(text=text, content_type="application/json", headers=headers)


async def put_config(request: web.Request) -> web.Response:
    store = require_store(request)
    bus = request.app[BUS_KEY]
    body = await json_body(request)
    if body is None:
        return json_error(400, "invalid_json", "JSON-Objekt erwartet")
    ma2 = body.get("ma2")
    password = ma2.get("password") if isinstance(ma2, dict) else None
    if password is not None and not isinstance(password, str):
        return json_error(422, "invalid_request", "password muss eine Zeichenkette sein")
    prev_pin = (store.config.web.pin_enabled, store.config.web.pin)
    sanitized = _sanitize_web_config_patch(body)
    apply_kwargs: dict[str, Any] = {"password": password}
    if_match = request.headers.get("If-Match")
    if if_match is not None:
        expected = parse_etag(if_match)
        if expected is None:
            return json_error(400, "invalid_if_match", "If-Match muss eine Generation sein")
        apply_kwargs["expected_generation"] = expected
    try:
        config = await store.apply(sanitized, **apply_kwargs)
    except ApplyBusy as exc:
        return json_error(409, "apply_busy", str(exc))
    except StaleConfig as exc:
        return web.json_response(
            {
                "error": "stale_config",
                "detail": localize_detail(str(exc), request_language.get(), "stale_config"),
                "generation": exc.current,
            },
            status=412,
        )
    except Exception as exc:
        return apply_error(exc)
    bus.publish({"type": "config", "data": {"generation": store.generation}})
    response = web.json_response(
        {"generation": store.generation, "config": redacted_config(config)}
    )
    response.headers["ETag"] = etag(store.generation)
    if (config.web.pin_enabled, config.web.pin) != prev_pin:
        sessions = request.app[PIN_SESSIONS_KEY]
        sessions.clear()
        bus.close_all()
        if config.web.pin_enabled:
            set_pin_cookie(response, sessions.issue())
    return response


async def validate_config(request: web.Request) -> web.Response:
    store = require_store(request)
    body = await json_body(request)
    if body is None:
        return json_error(400, "invalid_json", "JSON-Objekt erwartet")
    ma2 = body.get("ma2")
    password = ma2.get("password") if isinstance(ma2, dict) else None
    try:
        store.validate(_sanitize_web_config_patch(body), password=password)
    except Exception as exc:
        return apply_error(exc)
    return web.json_response({"valid": True})


async def test_connection(request: web.Request) -> web.Response:
    store = require_store(request)
    body = await json_body(request)
    if body is None:
        return json_error(400, "invalid_json", "JSON-Objekt erwartet")
    try:
        check = await store.test_connection(body)
    except Exception as exc:
        return apply_error(exc)
    return web.json_response(dataclasses.asdict(check))


def register(app: web.Application) -> None:
    app.router.add_get("/api/config", get_config)
    app.router.add_get("/api/config/schema", get_config_schema)
    app.router.add_put("/api/config", put_config)
    app.router.add_post("/api/config/validate", validate_config)
    app.router.add_post("/api/test-connection", test_connection)
