"""``/api/auth/*``: PIN login, logout and status."""

from __future__ import annotations

import asyncio

from aiohttp import web

from ..deps import current_config, json_body
from ..errors import json_error
from ...i18n import localize_detail, request_language
from ..keys import BUS_KEY, PIN_COOKIE, PIN_SESSIONS_KEY
from ..sessions import SESSION_TTL


async def auth_status(request: web.Request) -> web.Response:
    current = current_config(request.app)
    token = request.cookies.get(PIN_COOKIE)
    authenticated = (
        not current.web.pin_enabled or request.app[PIN_SESSIONS_KEY].valid(token)
    )
    return web.json_response(
        {
            "pin_enabled": current.web.pin_enabled,
            "pin_set": bool(current.web.pin),
            "authenticated": authenticated,
        }
    )


async def auth_login(request: web.Request) -> web.Response:
    body = await json_body(request)
    if body is None:
        return json_error(400, "invalid_json", "JSON-Objekt erwartet")
    current = current_config(request.app)
    if not current.web.pin_enabled:
        return web.json_response({"ok": True})
    raw_pin = body.get("pin", "")
    if not isinstance(raw_pin, (str, int)) or isinstance(raw_pin, bool):
        return json_error(400, "invalid_json", "PIN muss eine Zeichenkette sein")
    supplied = str(raw_pin)
    token, retry_after = await request.app[PIN_SESSIONS_KEY].authenticate(
        supplied, current.web.pin
    )
    if retry_after is not None:
        return web.json_response(
            {
                "error": "pin_locked",
                "detail": localize_detail(
                    f"Zu viele Fehlversuche – bitte {retry_after} s warten",
                    request_language.get(),
                    "pin_locked",
                ),
                "retry_after": retry_after,
            },
            status=429,
            headers={"Retry-After": str(retry_after)},
        )
    if token is None:
        await asyncio.sleep(0.05)
        return json_error(401, "pin_invalid", "PIN falsch")
    response = web.json_response({"ok": True})
    set_pin_cookie(response, token)
    return response


def set_pin_cookie(response: web.Response, token: str) -> None:
    response.set_cookie(
        PIN_COOKIE,
        token,
        httponly=True,
        samesite="Strict",
        path="/",
        max_age=int(SESSION_TTL),
    )


async def auth_logout(request: web.Request) -> web.Response:
    token = request.cookies.get(PIN_COOKIE)
    request.app[PIN_SESSIONS_KEY].revoke(token)
    if current_config(request.app).web.pin_enabled:
        request.app[BUS_KEY].close_all()
    response = web.json_response({"ok": True})
    response.del_cookie(PIN_COOKIE, path="/")
    return response


def register(app: web.Application) -> None:
    app.router.add_get("/api/auth/status", auth_status)
    app.router.add_post("/api/auth/login", auth_login)
    app.router.add_post("/api/auth/logout", auth_logout)
