"""``[ma2]``, ``[reconnect]`` and ``[rate_limit]``: connection to the console."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from .errors import ConfigError
from .fields import choice, float_, int_, reject_unknown, require, string, table


@dataclass(frozen=True, slots=True)
class Ma2Settings:
    host: str
    username: str
    port: int = 80
    path: str = "/?ma=1"
    password_file: str | None = None
    password_env: str | None = None
    keepalive_interval: float = 5.0
    login_timeout: float = 10.0
    hardkey_transport: str = "lua"
    hardkey_hold_threshold: float = 0.5
    hardkey_press_value: float = 1.0
    hardkey_release_value: float = 0.0
    page_refresh_interval: float = 1.0

    def read_password(self) -> str:
        if self.password_file:
            try:
                return Path(self.password_file).read_text(encoding="utf-8").strip()
            except OSError as exc:
                raise ConfigError(
                    "ma2.password_file",
                    f"Passwortdatei {self.password_file!r} ist nicht lesbar: {exc}",
                ) from exc
        if self.password_env:
            value = os.environ.get(self.password_env)
            if not value:
                raise ConfigError(
                    "ma2.password_env",
                    f"Umgebungsvariable {self.password_env!r} ist nicht gesetzt",
                )
            return value
        raise ConfigError("ma2", "keine Passwortquelle konfiguriert")

    def password_or_none(self) -> str | None:
        try:
            return self.read_password()
        except Exception:
            return None


@dataclass(frozen=True, slots=True)
class ReconnectSettings:
    initial_delay: float = 1.0
    max_delay: float = 30.0
    jitter: float = 0.2
    login_failure_delay: float = 10.0


@dataclass(frozen=True, slots=True)
class RateLimitSettings:
    messages_per_second: int = 25
    burst: int = 10
    encoder_base_interval: float = 0.025
    encoder_stream_penalty: float = 0.0024
    encoder_idle_base: float = 0.040
    encoder_idle_penalty: float = 0.0022
    max_pending_delta: int = 1000


_MA2_KEYS = {
    "host",
    "port",
    "path",
    "username",
    "password_file",
    "password_env",
    "keepalive_interval",
    "login_timeout",
    "hardkey_transport",
    "hardkey_hold_threshold",
    "hardkey_press_value",
    "hardkey_release_value",
    "page_refresh_interval",
}


def _parse_ma2_credentials(
    data: Mapping[str, Any], path: str
) -> tuple[str, str, str | None, str | None]:
    host = string(require(data, "host", path), f"{path}.host")
    username = string(require(data, "username", path), f"{path}.username")
    password_file = data.get("password_file")
    password_env = data.get("password_env")
    if password_file is not None:
        password_file = string(password_file, f"{path}.password_file")
    if password_env is not None:
        password_env = string(password_env, f"{path}.password_env")
    if (password_file is None) == (password_env is None):
        raise ConfigError(
            path,
            "genau eine Passwortquelle angeben: password_file oder password_env",
        )
    return host, username, password_file, password_env


def _parse_ma2_endpoint(data: Mapping[str, Any], path: str) -> tuple[int, str]:
    port = int_(data.get("port", 80), f"{path}.port")
    if not 1 <= port <= 65535:
        raise ConfigError(f"{path}.port", "muss zwischen 1 und 65535 liegen")
    ws_path = string(data.get("path", "/?ma=1"), f"{path}.path")
    if not ws_path.startswith("/"):
        raise ConfigError(f"{path}.path", "muss mit / beginnen")
    return port, ws_path


def _parse_ma2_timing(data: Mapping[str, Any], path: str) -> tuple[float, float]:
    keepalive = float_(data.get("keepalive_interval", 5.0), f"{path}.keepalive_interval")
    if not 0 < keepalive < 10:
        raise ConfigError(
            f"{path}.keepalive_interval",
            "muss größer 0 und kleiner 10 Sekunden sein",
        )
    login_timeout = float_(data.get("login_timeout", 10.0), f"{path}.login_timeout")
    if login_timeout <= 0:
        raise ConfigError(f"{path}.login_timeout", "muss größer 0 sein")
    return keepalive, login_timeout


def _parse_ma2_hardkeys(
    data: Mapping[str, Any], path: str
) -> tuple[str, float, float, float]:
    transport = choice(
        data.get("hardkey_transport", "lua"),
        f"{path}.hardkey_transport",
        {"lua", "native"},
    )
    hold_threshold = float_(
        data.get("hardkey_hold_threshold", 0.5), f"{path}.hardkey_hold_threshold"
    )
    if hold_threshold <= 0:
        raise ConfigError(f"{path}.hardkey_hold_threshold", "muss größer 0 sein")
    press = float_(data.get("hardkey_press_value", 1.0), f"{path}.hardkey_press_value")
    release = float_(
        data.get("hardkey_release_value", 0.0), f"{path}.hardkey_release_value"
    )
    if press <= 0.9:
        raise ConfigError(f"{path}.hardkey_press_value", "muss größer als 0.9 sein")
    if release >= 0.9:
        raise ConfigError(f"{path}.hardkey_release_value", "muss kleiner als 0.9 sein")
    return transport, hold_threshold, press, release


def parse_ma2(raw: Any) -> Ma2Settings:
    path = "ma2"
    data = table(raw, path)
    reject_unknown(data, _MA2_KEYS, path)

    host, username, password_file, password_env = _parse_ma2_credentials(data, path)
    port, ws_path = _parse_ma2_endpoint(data, path)
    keepalive, login_timeout = _parse_ma2_timing(data, path)
    transport, hold_threshold, press, release = _parse_ma2_hardkeys(data, path)

    page_refresh = float_(
        data.get("page_refresh_interval", 1.0), f"{path}.page_refresh_interval"
    )
    if page_refresh <= 0:
        raise ConfigError(f"{path}.page_refresh_interval", "muss größer 0 sein")

    return Ma2Settings(
        host=host,
        username=username,
        port=port,
        path=ws_path,
        password_file=password_file,
        password_env=password_env,
        keepalive_interval=keepalive,
        login_timeout=login_timeout,
        hardkey_transport=transport,
        hardkey_hold_threshold=hold_threshold,
        hardkey_press_value=press,
        hardkey_release_value=release,
        page_refresh_interval=page_refresh,
    )


def parse_reconnect(raw: Any) -> ReconnectSettings:
    path = "reconnect"
    data = table(raw, path)
    reject_unknown(data, {"initial_delay", "max_delay", "jitter", "login_failure_delay"}, path)
    initial = float_(data.get("initial_delay", 1.0), f"{path}.initial_delay")
    maximum = float_(data.get("max_delay", 30.0), f"{path}.max_delay")
    jitter = float_(data.get("jitter", 0.2), f"{path}.jitter")
    login_delay = float_(data.get("login_failure_delay", 10.0), f"{path}.login_failure_delay")
    if initial <= 0:
        raise ConfigError(f"{path}.initial_delay", "muss größer 0 sein")
    if maximum < initial:
        raise ConfigError(f"{path}.max_delay", "darf nicht kleiner als initial_delay sein")
    if not 0 <= jitter <= 1:
        raise ConfigError(f"{path}.jitter", "muss zwischen 0 und 1 liegen")
    if login_delay <= 0:
        raise ConfigError(f"{path}.login_failure_delay", "muss größer 0 sein")
    return ReconnectSettings(initial, maximum, jitter, login_delay)


def parse_rate_limit(raw: Any) -> RateLimitSettings:
    path = "rate_limit"
    data = table(raw, path)
    allowed = {
        "messages_per_second",
        "burst",
        "encoder_base_interval",
        "encoder_stream_penalty",
        "encoder_idle_base",
        "encoder_idle_penalty",
        "max_pending_delta",
    }
    reject_unknown(data, allowed, path)
    rate = int_(data.get("messages_per_second", 25), f"{path}.messages_per_second")
    if not 5 <= rate <= 40:
        raise ConfigError(f"{path}.messages_per_second", "muss zwischen 5 und 40 liegen")
    burst = int_(data.get("burst", 10), f"{path}.burst")
    if not 1 <= burst <= 200:
        raise ConfigError(f"{path}.burst", "muss zwischen 1 und 200 liegen")
    values = {
        "encoder_base_interval": float_(data.get("encoder_base_interval", 0.025), f"{path}.encoder_base_interval"),
        "encoder_stream_penalty": float_(data.get("encoder_stream_penalty", 0.0024), f"{path}.encoder_stream_penalty"),
        "encoder_idle_base": float_(data.get("encoder_idle_base", 0.040), f"{path}.encoder_idle_base"),
        "encoder_idle_penalty": float_(data.get("encoder_idle_penalty", 0.0022), f"{path}.encoder_idle_penalty"),
    }
    for key, value in values.items():
        if value < 0:
            raise ConfigError(f"{path}.{key}", "darf nicht negativ sein")
    if values["encoder_base_interval"] <= 0 or values["encoder_idle_base"] <= 0:
        raise ConfigError(path, "encoder_base_interval und encoder_idle_base müssen größer 0 sein")
    pending = int_(data.get("max_pending_delta", 1000), f"{path}.max_pending_delta")
    if pending <= 0:
        raise ConfigError(f"{path}.max_pending_delta", "muss größer 0 sein")
    return RateLimitSettings(rate, burst, values["encoder_base_interval"], values["encoder_stream_penalty"], values["encoder_idle_base"], values["encoder_idle_penalty"], pending)
