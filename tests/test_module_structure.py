"""Structure guard for the backend packages (change ``modularize-backend-packages``).

Three promises are checked here:

* the facades ``ma2pi.config``, ``ma2pi.network``, ``ma2pi.ma2_client`` and
  ``ma2pi.web`` keep exporting every name existing code and tests rely on,
* ``ma2pi.config`` stays a leaf in the import graph (module level imports
  only stdlib, ``ma2pi.hardkeys``, ``ma2pi.palette`` and itself),
* no module grows past the line limit unless it is listed, with a reason, in
  ``ALLOWED_LARGE``.
"""

from __future__ import annotations

import ast
import importlib
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "ma2pi"

#: Taken from the code base before the split: names defined by each facade plus
#: every name that code or tests import from it.
EXPECTED_EXPORTS: dict[str, tuple[str, ...]] = {
    "ma2pi.config": (
    "AccelerationSettings", "AppConfig", "BankProfile", "ConfigError", "ControlProfile",
    "DEFAULT_CONFIG_PATHS", "DeviceBankMapping", "DeviceBankSettings", "DeviceConfig",
    "DeviceLayout", "EncoderMapping", "EncoderProfile", "FeedbackSettings",
    "HardkeyCode", "KeyMapping", "LayoutCell", "LayoutRow", "LedFeedbackProfile",
    "LedSettings", "LoggingSettings", "Ma2Settings", "MappingSettings", "McpSettings",
    "MidiEncoderProfile", "MidiRemoteSettings", "MidiValueProfile", "ModifierMapping",
    "PALETTE", "PlaybackMapping", "PlaybackOverride", "PowerSettings", "ProfileConfig",
    "RateLimitSettings", "ReconnectSettings", "ResolutionSet", "ResolutionSettings",
    "ScreenHelperSettings", "ValueAccelerationSettings", "WebSettings",
    "effective_transport", "find_config", "hardkeys", "load_config", "parse_color",
    "parse_config",
),
    "ma2pi.network": (
    "ACTIVATION_DELAY", "ACTIVATION_TIMEOUT", "ApplyBusy", "CONFIRM_TIMEOUT",
    "Candidate", "CurrentIPv4", "FALLBACK_ADDRESS", "FALLBACK_SUBNET_MASK",
    "InterfaceInfo", "LastResult", "LinkDown", "NMCLI", "NetworkError",
    "NetworkManagerBackend", "NetworkService", "NetworkUnavailable",
    "NetworkValidationError", "NoPending", "PENDING_VERSION", "PHASES", "POLL_INTERVAL",
    "PendingChange", "PendingCorrupt", "PendingExists", "PendingStore", "ProfileInfo",
    "RawIPv4", "Runner", "SubprocessRunner", "ValidationResult", "fallback_candidate",
    "mask_to_prefix", "prefix_to_mask", "split_terse", "target_url",
),
    "ma2pi.feedback": (
    "ASL_DEFAULT_COLORS", "AslEncoder", "DarkLed", "ExecutorFeedback", "ExecutorState",
    "LedEncoder", "LedTarget", "MODE_BASE", "MidicraftEncoder", "NOTE_ON",
    "OUTPUT_STALL_SECONDS", "PALETTE", "PALETTE_RGB", "PlaybackSnapshot", "RequestBlock",
    "_belongs_to_block", "_block_key", "blocks_from_ranges", "build_dark_leds",
    "build_feedback_targets", "encoder_for", "led_notes_by_bank", "led_owned_notes",
    "led_velocity", "nearest_color", "palette_index", "parse_playbacks",
    "resolve_playback_target", "response_page",
),
    "ma2pi.ma2_client": (
    "BackpressureGuard", "ConnectionCheck", "ConnectionClosed", "DryRunTransport",
    "HandshakeError", "LoginError", "Ma2Client", "SendQueue", "TokenBucket",
    "Transport", "WebSocketTransport", "authenticate", "check_connection",
    "encode_frame", "ma2_uri",
),
    "ma2pi.web": (
    "API_VERSION", "BUS_KEY", "CONFIG_KEY", "CONFIG_STORE_KEY", "DEVICE_LEARN_KEY",
    "DIST_KEY", "INITIAL_LOCKOUT", "LEARN_KEY", "MAX_FREE_FAILURES", "MAX_LOCKOUT",
    "MIDI_REMOTE_KEY", "NETWORK_KEY", "PIN_COOKIE", "PIN_SESSIONS_KEY", "POWER_KEY",
    "PUBLIC_API_PATHS", "PinSessions", "RECOVERY_KEY", "REQUEST_HEADER", "SESSION_TTL",
    "WRITE_METHODS", "create_app", "host_origin_guard", "learn_event", "no_cors",
    "pin_guard", "redacted_config", "request_guard",
),
}

MAX_MODULE_LINES = 600

#: Modules allowed above ``MAX_MODULE_LINES``.  A new entry needs a reason.
ALLOWED_LARGE: dict[str, str] = {
    "ma2_client/client.py": (
        "Ma2Client is one session state machine (connect, keepalive, send loop, "
        "dispatch); its tests poke the private state, so splitting it would only "
        "add indirection"
    ),
    "midi_input.py": "rawmidi ioctl, parser and manager; cohesive, on the watch list",
    "mapping.py": "mapping engine; cohesive, on the watch list",
    "hid_input.py": "evdev backend; cohesive, on the watch list",
}

#: Tighter limits for the config package (parsers read as a list of rules).
CONFIG_MAX_MODULE_LINES = 400
CONFIG_MAX_FUNCTION_LINES = 80
CONFIG_ALLOWED_PREFIXES = ("ma2pi.config", "ma2pi.hardkeys", "ma2pi.palette")
#: Function level imports of the runtime-bound cross checks (design D4).
CONFIG_LAZY_IMPORTS = {
    "ma2pi/config/checks.py": {"ma2pi.feedback.targets", "ma2pi.graph", "ma2pi.midi_remote", "ma2pi.playback_targets"},
}


@pytest.mark.parametrize("module", sorted(EXPECTED_EXPORTS))
def test_facade_exports_every_expected_name(module: str) -> None:
    mod = importlib.import_module(module)
    missing = [name for name in EXPECTED_EXPORTS[module] if not hasattr(mod, name)]
    assert not missing, f"{module} lost public names: {missing}"


def _source_files() -> list[Path]:
    return sorted(p for p in PACKAGE.rglob("*.py") if "__pycache__" not in p.parts)


def test_module_size_limit() -> None:
    oversized = {}
    for path in _source_files():
        lines = len(path.read_text().splitlines())
        rel = path.relative_to(PACKAGE).as_posix()
        if lines > MAX_MODULE_LINES and rel not in ALLOWED_LARGE:
            oversized[rel] = lines
    assert not oversized, (
        f"modules above {MAX_MODULE_LINES} lines (split them or justify them in "
        f"ALLOWED_LARGE): {oversized}"
    )


def test_allowed_large_has_no_stale_entries() -> None:
    stale = []
    for rel in ALLOWED_LARGE:
        path = PACKAGE / rel
        if not path.exists() or len(path.read_text().splitlines()) <= MAX_MODULE_LINES:
            stale.append(rel)
    assert not stale, f"drop from ALLOWED_LARGE, they are small enough now: {stale}"


def _absolute(module: str | None, level: int, path: Path) -> str:
    if level == 0:
        return module or ""
    parts = list(path.relative_to(ROOT).with_suffix("").parts)
    package = parts[:-1]
    base = package[: len(package) - (level - 1)] if level > 1 else package
    return ".".join([*base, *([module] if module else [])])


def _imports(tree: ast.AST, path: Path, *, module_level: bool) -> set[str]:
    found: set[str] = set()
    nodes = tree.body if module_level and isinstance(tree, ast.Module) else ast.walk(tree)
    stack = list(nodes)
    while stack:
        node = stack.pop()
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = _absolute(node.module, node.level, path)
            found.add(base)
            found.update(f"{base}.{alias.name}" for alias in node.names)
        elif module_level and isinstance(node, (ast.If, ast.Try)):
            stack.extend(node.body)
            stack.extend(getattr(node, "orelse", []))
            for handler in getattr(node, "handlers", []):
                stack.extend(handler.body)
    return found


def _config_files() -> list[Path]:
    return sorted(p for p in (PACKAGE / "config").rglob("*.py") if "__pycache__" not in p.parts)


def _is_internal(name: str) -> bool:
    return name == "ma2pi" or name.startswith("ma2pi.")


def test_config_modules_and_functions_stay_small() -> None:
    too_long_modules = {}
    too_long_functions = {}
    for path in _config_files():
        rel = path.relative_to(ROOT).as_posix()
        text = path.read_text()
        if len(text.splitlines()) > CONFIG_MAX_MODULE_LINES:
            too_long_modules[rel] = len(text.splitlines())
        for node in ast.walk(ast.parse(text)):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                length = node.end_lineno - node.lineno + 1
                if length > CONFIG_MAX_FUNCTION_LINES:
                    too_long_functions[f"{rel}:{node.name}"] = length
    assert not too_long_modules, f"config modules above {CONFIG_MAX_MODULE_LINES} lines: {too_long_modules}"
    assert not too_long_functions, (
        f"config functions above {CONFIG_MAX_FUNCTION_LINES} lines: {too_long_functions}"
    )


def test_config_is_a_leaf_in_the_import_graph() -> None:
    violations: dict[str, list[str]] = {}
    for path in _config_files():
        tree = ast.parse(path.read_text())
        rel = path.relative_to(ROOT).as_posix()
        offending = sorted(
            name
            for name in _imports(tree, path, module_level=True)
            if _is_internal(name)
            and name != "ma2pi"
            and not name.startswith(CONFIG_ALLOWED_PREFIXES)
        )
        if offending:
            violations[rel] = offending
    assert not violations, f"config must not import runtime modules at module level: {violations}"


def test_config_lazy_imports_are_whitelisted() -> None:
    violations: dict[str, list[str]] = {}
    for path in _config_files():
        rel = path.relative_to(ROOT).as_posix()
        tree = ast.parse(path.read_text())
        function_level = set()
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                function_level |= _imports(node, path, module_level=False)
        allowed = CONFIG_LAZY_IMPORTS.get(rel, set())
        offending = sorted(
            name
            for name in function_level
            if _is_internal(name)
            and not name.startswith(CONFIG_ALLOWED_PREFIXES)
            and not any(name == a or name.startswith(a + ".") for a in allowed)
        )
        if offending:
            violations[rel] = offending
    assert not violations, f"unlisted function level imports in config: {violations}"


GRAPH_FORBIDDEN = (
    "ma2pi.mapping", "ma2pi.playback", "ma2pi.ma2_client", "ma2pi.feedback", "ma2pi.pipeline",
    "ma2pi.daemon", "ma2pi.runtime", "ma2pi.web", "ma2pi.led", "ma2pi.led_service",
    "ma2pi.graph_bridge", "ma2pi.midi",
)
#: Pure helper modules (no I/O, no state) the validation may reuse.
GRAPH_PURE_ALLOWED = ("ma2pi.feedback.targets",)


def test_graph_package_never_imports_engine_or_client() -> None:
    """The graph only describes effects; ``graph_bridge`` is the one place that sends."""

    violations: dict[str, list[str]] = {}
    for path in (PACKAGE / "graph").rglob("*.py"):
        tree = ast.parse(path.read_text())
        offending = sorted(
            name
            for name in _imports(tree, path, module_level=False)
            if name.startswith(GRAPH_FORBIDDEN) and not name.startswith(GRAPH_PURE_ALLOWED)
        )
        if offending:
            violations[path.relative_to(ROOT).as_posix()] = offending
    assert not violations, f"graph must not import engine/client modules: {violations}"


def test_pyproject_packages_match_the_directories() -> None:
    setuptools = tomllib.loads((ROOT / "pyproject.toml").read_text())["tool"]["setuptools"]
    on_disk = {
        ".".join(p.parent.relative_to(ROOT).parts)
        for p in PACKAGE.rglob("__init__.py")
        if "__pycache__" not in p.parts
    }
    if "packages" in setuptools and isinstance(setuptools["packages"], list):
        declared = set(setuptools["packages"])
        assert declared == on_disk, (
            f"pyproject lists {sorted(declared)}, directories are {sorted(on_disk)}"
        )
    else:
        include = setuptools["packages"]["find"]["include"]
        assert include == ["ma2pi*"], f"unexpected package discovery: {include}"


def test_create_app_only_wires() -> None:
    tree = ast.parse((PACKAGE / "web" / "__init__.py").read_text())
    create_app = next(
        node for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef) and node.name == "create_app"
    )
    length = create_app.end_lineno - create_app.lineno + 1
    assert length <= 80, f"create_app has {length} lines; move handlers into web/routes/"
