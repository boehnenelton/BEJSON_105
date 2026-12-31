"""
Library:        lib_bejson_Browser_browser_core.py
Family:         Browser
Description:    Unified Playwright session driver and 105a row-by-row playbook execution engine.
Version:        1.2.0
Date:           2026-11-21
Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:  6fa0d0bc-2201-48e1-9891-9f7ee8051faa
Release_Version: 350
License:        PolyForm-Noncommercial-1.0.0
Module Purpose: Unified Playwright session driver and 105a row-by-row playbook execution engine.
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Format_Creator: Elton Boehnen
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import ipaddress
import json
import logging
import os
import re
import socket
import time
import sys
from urllib.parse import urlparse
from pathlib import Path
from typing import (
    Any,
    Callable,
    Dict,
    List,
    Optional,
    Union,
)

if sys.version_info < (3, 10):
    raise RuntimeError("Python 3.10+ is required.")

# Sibling family resolution for Core and Browser
_CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
for _family_name in ("Core", "Browser"):
    _family_path = os.path.normpath(os.path.join(_CURRENT_DIR, "..", _family_name))
    if os.path.isdir(_family_path) and _family_path not in sys.path:
        sys.path.insert(0, _family_path)

from lib_bejson_Core_bejson_core import (
    bejson_core_atomic_write,
    bejson_core_get_field_map,
)
from lib_bejson_Browser_browser_errors import (
    ERR_BROWSER_ACTION_TIMEOUT,
    ERR_BROWSER_IO_FAILURE,
    ERR_BROWSER_LAUNCH_FAILED,
    ERR_BROWSER_LOCATOR_NOT_FOUND,
    ERR_BROWSER_SCHEMA_INVALID,
    ERR_BROWSER_SUCCESS,
    ERR_BROWSER_UNKNOWN_VERB,
    BrowserLibraryError,
)
from lib_bejson_Browser_browser_humanize import (
    BrowserHumanizer,
    browser_humanize_profile_from_config,
)
from lib_bejson_Browser_browser_schemas import create_playwright_action_list_105a
from lib_bejson_Browser_browser_validator import validate_browser_playbook

logger: logging.Logger = logging.getLogger("BrowserPlaybookCore")


def resolve_playwright_monitor_root() -> Optional[Path]:
    """Resolve PLAYWRIGHT_MONITOR_ROOT dynamically from env, $DEFINITIONS_FILE, or relative sibling."""
    env_monitor_root = os.environ.get("PLAYWRIGHT_MONITOR_ROOT", "").strip()
    if env_monitor_root and os.path.isdir(env_monitor_root):
        return Path(env_monitor_root).resolve()

    definitions_file_str = os.environ.get("DEFINITIONS_FILE", "").strip()
    if definitions_file_str and os.path.isfile(definitions_file_str):
        try:
            defs_payload = json.loads(Path(definitions_file_str).read_text(encoding="utf-8"))
            defs_field_map = {
                str(field_entry.get("name", "")): col_offset
                for col_offset, field_entry in enumerate(defs_payload.get("Fields") or [])
                if isinstance(field_entry, dict)
            }
            name_col_idx = defs_field_map.get("Name")
            value_col_idx = defs_field_map.get("Value")
            if name_col_idx is not None and value_col_idx is not None:
                for def_row in defs_payload.get("Values") or []:
                    if (
                        isinstance(def_row, list)
                        and max(name_col_idx, value_col_idx) < len(def_row)
                        and def_row[name_col_idx] == "PLAYWRIGHT_MONITOR_ROOT"
                    ):
                        candidate_dir = str(def_row[value_col_idx] or "").strip()
                        if candidate_dir and os.path.isdir(candidate_dir):
                            return Path(candidate_dir).resolve()
        except Exception as exc:
            logger.debug("Could not read PLAYWRIGHT_MONITOR_ROOT from DEFINITIONS_FILE: %s", exc)

    for ancestor_index in (2, 3):
        try:
            sibling_candidate = Path(__file__).resolve().parents[ancestor_index] / "playwright_monitor"
            if sibling_candidate.is_dir() and (sibling_candidate / "feed_helper.py").is_file():
                return sibling_candidate.resolve()
        except IndexError:
            break
    return None


def _is_monitor_port_listening(monitor_host: str, monitor_port: int) -> bool:
    """Return True if Playwright monitor TCP listener responds on monitor_host:monitor_port."""
    import socket

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe_socket:
            probe_socket.settimeout(0.25)
            return probe_socket.connect_ex((monitor_host, monitor_port)) == 0
    except OSError:
        return False


def ensure_playwright_monitor_running(open_browser: bool = False) -> Dict[str, Any]:
    """
    Check whether playwright_monitor is running on loopback and start it via
    server_manager.py if stopped (unless PLAYWRIGHT_MONITOR_AUTOSTART is disabled).
    """
    autostart_flag = os.environ.get("PLAYWRIGHT_MONITOR_AUTOSTART", "true").strip().lower()
    if autostart_flag in ("0", "false", "no", "off"):
        return {"running": False, "started": False, "skipped": True, "reason": "autostart_disabled"}

    monitor_root = resolve_playwright_monitor_root()
    if monitor_root is None:
        return {"running": False, "started": False, "skipped": True, "reason": "monitor_root_not_found"}

    monitor_host = "127.0.0.1"
    try:
        monitor_port = int(os.environ.get("PLAYWRIGHT_MONITOR_PORT", "5075"))
    except ValueError:
        monitor_port = 5075

    if _is_monitor_port_listening(monitor_host, monitor_port):
        return {
            "running": True,
            "started": False,
            "monitor_root": str(monitor_root),
            "port": monitor_port,
        }

    server_manager_script = monitor_root / "server_manager.py"
    if not server_manager_script.is_file():
        return {
            "running": False,
            "started": False,
            "monitor_root": str(monitor_root),
            "reason": "server_manager_missing",
        }

    import subprocess

    cmd_args = [sys.executable, str(server_manager_script), "--start"]
    if not open_browser:
        cmd_args.append("--no-browser")
    child_env = dict(os.environ)
    child_env["PYTHONDONTWRITEBYTECODE"] = "1"
    child_env["PLAYWRIGHT_MONITOR_ROOT"] = str(monitor_root)

    try:
        subprocess.run(
            cmd_args,
            cwd=str(monitor_root),
            env=child_env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=10,
            check=False,
        )
    except Exception as exc:
        logger.debug("Playwright monitor autostart invocation failed: %s", exc)
        return {"running": False, "started": False, "error": str(exc)}

    now_listening = _is_monitor_port_listening(monitor_host, monitor_port)
    return {
        "running": now_listening,
        "started": now_listening,
        "monitor_root": str(monitor_root),
        "port": monitor_port,
    }


def _attach_monitor_live_feed(page: Any, ensure_running: bool = True) -> bool:
    """
    Ensure playwright_monitor is running (when enabled) and attach the live feed
    to the active Playwright page.
    """
    try:
        if ensure_running:
            ensure_playwright_monitor_running(open_browser=False)
        monitor_root = resolve_playwright_monitor_root()
        if monitor_root is None:
            return False
        monitor_root_str = str(monitor_root)
        if monitor_root_str not in sys.path:
            sys.path.insert(0, monitor_root_str)
        from feed_helper import attach_live_feed, set_feed_active  # type: ignore

        try:
            set_feed_active(True, note="auto-attached by BrowserCore")
        except Exception as feed_exc:
            logger.debug("set_feed_active deferred: %s", feed_exc)
        attach_live_feed(page, force=True)
        logger.info("Playwright monitor live feed successfully auto-attached to page.")
        return True
    except Exception as exc:
        logger.debug("Playwright monitor auto-attach deferred: %s", exc)
        return False


# ---------------------------------------------------------------------------
# Unified Termux/Desktop Playwright Driver (BrowserSession)
# ---------------------------------------------------------------------------
class BrowserSession:
    """
    Unified async context manager managing Playwright browser driver lifecycle
    across native Android Termux and desktop environments.
    """

    def __init__(
        self,
        headless: bool = True,
        viewport_width: int = 1280,
        viewport_height: int = 720,
        default_timeout_ms: int = 30000,
        user_agent: Optional[str] = None,
        storage_state_path: Optional[str] = None,
        auto_attach_monitor: bool = True,
    ) -> None:
        self.headless: bool = headless
        self.viewport_width: int = viewport_width
        self.viewport_height: int = viewport_height
        self.default_timeout_ms: int = default_timeout_ms
        self.user_agent: Optional[str] = user_agent
        self.storage_state_path: Optional[str] = storage_state_path
        self.auto_attach_monitor: bool = auto_attach_monitor

        self.pw_cm: Any = None
        self.pw_driver: Any = None
        self.browser: Any = None
        self.context: Any = None
        self.page: Any = None
        self.is_termux: bool = False

    async def __aenter__(self) -> "BrowserSession":
        # Check native Termux Playwright first, then fallback to standard playwright
        try:
            from termux_playwright import async_playwright_termux, launch
            self.pw_cm = async_playwright_termux()
            self.is_termux = True
        except ImportError:
            try:
                from playwright.async_api import async_playwright
                self.pw_cm = async_playwright()
                self.is_termux = False
            except ImportError as import_err:
                raise BrowserLibraryError(
                    ERR_BROWSER_LAUNCH_FAILED,
                    f"Neither termux_playwright nor playwright is installed: {import_err}"
                ) from import_err

        try:
            self.pw_driver = await self.pw_cm.__aenter__()
            if self.is_termux:
                from termux_playwright import launch
                self.browser = await launch(self.pw_driver, headless=self.headless)
            else:
                self.browser = await self.pw_driver.chromium.launch(headless=self.headless)

            context_kwargs: Dict[str, Any] = {
                "viewport": {"width": self.viewport_width, "height": self.viewport_height}
            }
            if self.user_agent:
                context_kwargs["user_agent"] = self.user_agent
            if self.storage_state_path and os.path.isfile(self.storage_state_path):
                context_kwargs["storage_state"] = self.storage_state_path

            self.context = await self.browser.new_context(**context_kwargs)
            self.context.set_default_timeout(self.default_timeout_ms)
            self.page = await self.context.new_page()

            if self.auto_attach_monitor:
                _attach_monitor_live_feed(self.page)

            return self
        except Exception as launch_err:
            await self._cleanup()
            raise BrowserLibraryError(
                ERR_BROWSER_LAUNCH_FAILED,
                f"Failed to initialize Playwright browser session: {launch_err}"
            ) from launch_err

    async def _cleanup(self) -> None:
        if self.page:
            try:
                await self.page.close()
            except Exception as close_exc:
                logger.debug("BrowserSession page.close() failed: %s", close_exc)
            self.page = None
        if self.context:
            try:
                await self.context.close()
            except Exception as close_exc:
                logger.debug("BrowserSession context.close() failed: %s", close_exc)
            self.context = None
        if self.browser:
            try:
                await self.browser.close()
            except Exception as close_exc:
                logger.debug("BrowserSession browser.close() failed: %s", close_exc)
            self.browser = None
        if self.pw_cm:
            try:
                await self.pw_cm.__aexit__(None, None, None)
            except Exception as close_exc:
                logger.debug("BrowserSession pw_cm.__aexit__() failed: %s", close_exc)
            self.pw_cm = None

    async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        await self._cleanup()


def run_with_browser(
    coroutine_func: Callable[[Any], Any],
    **session_kwargs: Any
) -> Any:
    """
    Thin sync helper executing an async function against a fresh BrowserSession page.
    Enables consumers like Lib_PY/Metrics to perform Playwright actions without duplicating setup.
    """
    async def _executor() -> Any:
        async with BrowserSession(**session_kwargs) as session:
            return await coroutine_func(session.page)

    try:
        running_loop = asyncio.get_running_loop()
    except RuntimeError:
        running_loop = None

    if running_loop and running_loop.is_running():
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool_executor:
            future = pool_executor.submit(asyncio.run, _executor())
            return future.result()
    return asyncio.run(_executor())


# ---------------------------------------------------------------------------
# Row-By-Row Dispatcher Helpers
# ---------------------------------------------------------------------------
def _interpolate_string(template_string: str, session_variables: Dict[str, Any]) -> str:
    """
    Interpolates {{var_key}} tokens inside a string using the current in-memory session dict.
    """
    if not template_string or "{{" not in template_string:
        return template_string

    def _replace_token(token_match: re.Match[str]) -> str:
        variable_name = token_match.group(1).strip()
        if variable_name in session_variables:
            return str(session_variables[variable_name])
        return token_match.group(0)

    return re.sub(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}", _replace_token, template_string)


def parse_role_locator(value: str) -> tuple[str, Optional[str]]:
    """
    Parse a role locator expression into (role_name, accessible_name).
    Supports:
      - JSON: '{"role": "button", "name": "Submit"}'
      - Colon: 'button:Submit'
      - Pipe: 'button|Submit'
      - Bare: 'button' -> ('button', None)
    """
    raw = str(value or "").strip()
    if not raw:
        return ("", None)
    if raw.startswith("{"):
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict) and parsed.get("role"):
                role_name = str(parsed["role"]).strip()
                acc_name = parsed.get("name")
                acc_clean = str(acc_name).strip() if acc_name is not None and str(acc_name).strip() else None
                return (role_name, acc_clean)
        except json.JSONDecodeError:
            pass
    for sep in (":", "|"):
        if sep in raw:
            left, right = raw.split(sep, 1)
            role_part = left.strip()
            name_part = right.strip()
            if role_part and name_part:
                return (role_part, name_part)
    return (raw, None)


_SSRF_DNS_CACHE: Dict[str, tuple[float, List[ipaddress.IPv4Address | ipaddress.IPv6Address]]] = {}
_SSRF_DNS_CACHE_TTL_SEC = 60.0
_SSRF_DNS_CACHE_MAX_ENTRIES = 512

_EXTRA_BLOCKED_NETS = (
    ipaddress.ip_network("0.0.0.0/8"),
    ipaddress.ip_network("100.64.0.0/10"),   # RFC 6598 CGNAT
    ipaddress.ip_network("192.0.0.0/24"),    # IETF Protocol Assignments
    ipaddress.ip_network("198.18.0.0/15"),   # Benchmarking
)


def _is_blocked_ip(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    """Return True if IP (or its unwrapped IPv4-mapped form) is private/internal/reserved."""
    targets = [ip_obj]
    if isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj.ipv4_mapped is not None:
        targets.append(ip_obj.ipv4_mapped)
    for candidate in targets:
        if (
            candidate.is_private
            or candidate.is_loopback
            or candidate.is_link_local
            or candidate.is_multicast
            or candidate.is_reserved
            or candidate.is_unspecified
        ):
            return True
        if isinstance(candidate, ipaddress.IPv4Address):
            if any(candidate in net for net in _EXTRA_BLOCKED_NETS):
                return True
    return False


def validate_navigation_url_ssrf(url: str, allow_private_ips: bool = False) -> None:
    """
    Validate a navigation URL against SSRF risks.
    When allow_private_ips is False:
      - Rejects null bytes and ASCII control characters.
      - Permits only http:// and https:// schemes with a non-empty hostname.
      - Normalizes trailing dots on hostnames and blocks localhost / *.localhost.
      - Resolves DNS and blocks loopback, private, link-local, multicast, reserved,
        unspecified, IPv4-mapped IPv6, and RFC 6598 CGNAT addresses.
    """
    raw_url = str(url or "").strip()
    if not raw_url:
        raise BrowserLibraryError(
            ERR_BROWSER_SCHEMA_INVALID,
            "Navigation URL must not be empty",
        )
    if any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in raw_url):
        raise BrowserLibraryError(
            ERR_BROWSER_SCHEMA_INVALID,
            "Navigation URL contains invalid control characters",
        )

    parsed = urlparse(raw_url)
    scheme = (parsed.scheme or "").lower()

    if allow_private_ips:
        if scheme not in ("http", "https", "file", "about"):
            raise BrowserLibraryError(
                ERR_BROWSER_SCHEMA_INVALID,
                f"Blocked unsupported navigation scheme '{scheme}'",
            )
        return

    if scheme not in ("http", "https"):
        raise BrowserLibraryError(
            ERR_BROWSER_SCHEMA_INVALID,
            f"SSRF guard blocked non-http(s) navigation scheme '{scheme}'",
        )
    hostname = (parsed.hostname or "").strip().lower().rstrip(".")
    if not hostname:
        raise BrowserLibraryError(
            ERR_BROWSER_SCHEMA_INVALID,
            f"SSRF guard blocked URL without hostname: {raw_url}",
        )
    if hostname in ("localhost", "localhost.localdomain") or hostname.endswith(".localhost"):
        raise BrowserLibraryError(
            ERR_BROWSER_SCHEMA_INVALID,
            f"SSRF guard blocked loopback hostname '{hostname}'",
        )

    ip_candidates: List[ipaddress.IPv4Address | ipaddress.IPv6Address] = []
    try:
        ip_candidates.append(ipaddress.ip_address(hostname))
    except ValueError:
        now_ts = time.monotonic()
        cached_entry = _SSRF_DNS_CACHE.get(hostname)
        if cached_entry is not None and (now_ts - cached_entry[0]) < _SSRF_DNS_CACHE_TTL_SEC:
            ip_candidates.extend(cached_entry[1])
        else:
            try:
                port = parsed.port or (443 if scheme == "https" else 80)
                addr_infos = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
                resolved_ips: List[ipaddress.IPv4Address | ipaddress.IPv6Address] = []
                for info in addr_infos:
                    sockaddr = info[4]
                    if sockaddr:
                        resolved_ips.append(ipaddress.ip_address(sockaddr[0]))
                if resolved_ips:
                    if len(_SSRF_DNS_CACHE) >= _SSRF_DNS_CACHE_MAX_ENTRIES:
                        _SSRF_DNS_CACHE.clear()
                    _SSRF_DNS_CACHE[hostname] = (now_ts, resolved_ips)
                ip_candidates.extend(resolved_ips)
            except socket.gaierror as dns_err:
                raise BrowserLibraryError(
                    ERR_BROWSER_IO_FAILURE,
                    f"SSRF guard DNS resolution failed for '{hostname}': {dns_err}",
                ) from dns_err

    if not ip_candidates:
        raise BrowserLibraryError(
            ERR_BROWSER_IO_FAILURE,
            f"SSRF guard resolved no IP addresses for '{hostname}'",
        )

    for ip_obj in ip_candidates:
        if _is_blocked_ip(ip_obj):
            raise BrowserLibraryError(
                ERR_BROWSER_SCHEMA_INVALID,
                f"SSRF guard blocked private/internal IP {ip_obj} for '{hostname}'",
            )


def _resolve_page_locator(page: Any, strategy: str, value: str) -> Any:
    """
    Resolves a Playwright locator from strategy and selector value.
    Supports native css, role (with optional accessible name), text, testid,
    xpath, label, and placeholder strategies.
    """
    strategy_clean = strategy.strip().lower()
    val_clean = value.strip()

    if strategy_clean == "css":
        return page.locator(val_clean)
    elif strategy_clean == "role":
        role_name, accessible_name = parse_role_locator(val_clean)
        if accessible_name is not None:
            return page.get_by_role(role_name, name=accessible_name)
        return page.get_by_role(role_name)
    elif strategy_clean == "text":
        return page.get_by_text(val_clean)
    elif strategy_clean == "testid":
        return page.get_by_test_id(val_clean)
    elif strategy_clean == "label":
        return page.get_by_label(val_clean)
    elif strategy_clean == "placeholder":
        return page.get_by_placeholder(val_clean)
    elif strategy_clean == "xpath":
        return page.locator(f"xpath={val_clean}")
    elif strategy_clean == "none" or not strategy_clean:
        return None
    else:
        raise BrowserLibraryError(
            ERR_BROWSER_SCHEMA_INVALID,
            f"Unsupported locator strategy: {strategy}"
        )


def _parse_fallback_locators(raw_fallback: Any) -> List[Dict[str, str]]:
    """Parse optional fallback_locators JSON string or list into normalized dicts."""
    if not raw_fallback:
        return []
    parsed: Any = raw_fallback
    if isinstance(raw_fallback, str):
        stripped = raw_fallback.strip()
        if not stripped:
            return []
        try:
            parsed = json.loads(stripped)
        except json.JSONDecodeError as exc:
            logger.warning("Ignoring malformed fallback_locators JSON: %s", exc)
            return []
    if not isinstance(parsed, list):
        return []
    result: List[Dict[str, str]] = []
    for entry in parsed:
        if not isinstance(entry, dict):
            continue
        strat = str(entry.get("strategy") or "").strip().lower()
        val = str(entry.get("value") or "").strip()
        if strat and strat != "none" and val:
            result.append({"strategy": strat, "value": val})
    return result


def _resolve_locator_candidates(
    page: Any,
    primary_strategy: str,
    primary_value: str,
    fallback_raw: Any = None,
    session_variables: Optional[Dict[str, Any]] = None,
) -> List[tuple[str, str, Any]]:
    """Build ordered list of (strategy, value, locator) starting with primary then fallbacks."""
    vars_dict = session_variables or {}
    candidates: List[tuple[str, str, Any]] = []
    seen = set()

    primary_strat_clean = str(primary_strategy or "").strip().lower()
    primary_val_clean = str(primary_value or "").strip()
    if primary_strat_clean and primary_strat_clean != "none" and primary_val_clean:
        loc = _resolve_page_locator(page, primary_strat_clean, primary_val_clean)
        if loc is not None:
            candidates.append((primary_strat_clean, primary_val_clean, loc))
            seen.add((primary_strat_clean, primary_val_clean))

    for entry in _parse_fallback_locators(fallback_raw):
        fb_strat = entry["strategy"]
        fb_val = _interpolate_string(entry["value"], vars_dict).strip()
        pair = (fb_strat, fb_val)
        if not fb_val or pair in seen:
            continue
        seen.add(pair)
        loc = _resolve_page_locator(page, fb_strat, fb_val)
        if loc is not None:
            candidates.append((fb_strat, fb_val, loc))

    return candidates


async def _execute_with_locator_fallback(
    candidates: List[tuple[str, str, Any]],
    timeout_ms: int,
    step_index: int,
    verb: str,
    action_fn: Callable[[Any, int], Any],
) -> Any:
    """
    Try primary locator then each fallback locator in order within the total
    step timeout_ms budget. Does not swallow cancellation or non-locator
    BrowserLibraryError codes (schema/IO/unknown verb).
    """
    if not candidates:
        raise BrowserLibraryError(
            ERR_BROWSER_LOCATOR_NOT_FOUND,
            f"Step {step_index}: {verb} action requires a valid locator",
        )
    last_exc: Optional[Exception] = None
    total_candidates = len(candidates)
    deadline = time.monotonic() + (max(1, int(timeout_ms)) / 1000.0)
    base_slice = max(1, int(timeout_ms) // total_candidates)

    for idx, (strat, val, loc) in enumerate(candidates):
        remaining_ms = int((deadline - time.monotonic()) * 1000)
        if remaining_ms <= 0 and idx > 0:
            break
        attempt_timeout = timeout_ms if total_candidates == 1 else max(100, min(remaining_ms if remaining_ms > 0 else base_slice, base_slice))
        try:
            return await action_fn(loc, attempt_timeout)
        except asyncio.CancelledError:
            raise
        except BrowserLibraryError as b_exc:
            if b_exc.code not in (ERR_BROWSER_LOCATOR_NOT_FOUND, ERR_BROWSER_ACTION_TIMEOUT):
                raise
            last_exc = b_exc
        except Exception as exc:
            last_exc = exc
        if idx < total_candidates - 1:
            logger.debug(
                "Step %s (%s): candidate %s=%r failed (%s); trying next fallback",
                step_index,
                verb,
                strat,
                val,
                last_exc,
            )
    if last_exc is not None:
        raise last_exc
    raise BrowserLibraryError(
        ERR_BROWSER_ACTION_TIMEOUT,
        f"Step {step_index}: {verb} exhausted timeout budget across {total_candidates} locator candidates",
    )


# ---------------------------------------------------------------------------
# Playbook Execution Engine
# ---------------------------------------------------------------------------
async def run_browser_playbook_async(
    playbook_path: Union[str, Path],
    vars_override: Optional[Dict[str, Any]] = None,
    resume: bool = True,
    auto_attach_monitor: Optional[bool] = None,
    allow_private_ips: bool = True,
    allow_eval_js: bool = True,
    preloaded_document: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Asynchronous row-by-row execution engine for BEJSON 105a Browser Playbooks.
    Loads and validates the document, sorts rows by step_index, executes actions,
    and atomically persists progress after every step.
    """
    resolved_path = Path(playbook_path).resolve()
    if not resolved_path.exists():
        raise BrowserLibraryError(
            ERR_BROWSER_IO_FAILURE,
            f"Playbook file not found: {resolved_path}"
        )

    # 1. Use pre-validated document when supplied, otherwise load and validate once
    if preloaded_document is not None:
        playbook_document = preloaded_document
    else:
        try:
            with open(resolved_path, "r", encoding="utf-8") as file_read_handle:
                playbook_document = json.load(file_read_handle)
        except Exception as read_err:
            raise BrowserLibraryError(
                ERR_BROWSER_IO_FAILURE,
                f"Failed to read playbook document: {read_err}"
            ) from read_err
        validation_result = validate_browser_playbook(playbook_document, is_file=False)
        if not validation_result.valid:
            error_summary = "; ".join(validation_result.errors[:3])
            raise BrowserLibraryError(
                ERR_BROWSER_SCHEMA_INVALID,
                f"Playbook validation failed: {error_summary}"
            )

    # 2. Compile O(1) field map cache once
    field_map: Dict[str, int] = bejson_core_get_field_map(playbook_document)
    step_col_index = field_map["step_index"]

    # 3. Sort rows by step_index
    rows: List[List[Any]] = playbook_document.get("Values", [])
    rows.sort(key=lambda item_row: item_row[step_col_index])

    # 4. Initialize session variables dictionary
    session_variables: Dict[str, Any] = dict(vars_override) if vars_override else {}

    # 5. Extract Session_Config for browser launch
    config_dict = playbook_document.get("Session_Config", {})
    headless_setting = bool(config_dict.get("headless", True))
    viewport_width = int(config_dict.get("viewport_width", 1280))
    viewport_height = int(config_dict.get("viewport_height", 720))
    default_timeout = int(config_dict.get("default_timeout_ms", 30000))
    user_agent_setting = config_dict.get("user_agent") or None
    storage_state_setting = config_dict.get("storage_state_path") or None
    auto_attach_setting = bool(config_dict.get("auto_attach_monitor", True)) if auto_attach_monitor is None else bool(auto_attach_monitor)
    humanize_enabled = bool(config_dict.get("humanize_enabled", True))
    humanize_profile = browser_humanize_profile_from_config(config_dict)

    # 6. Execute actions within a single BrowserSession
    async with BrowserSession(
        headless=headless_setting,
        viewport_width=viewport_width,
        viewport_height=viewport_height,
        default_timeout_ms=default_timeout,
        user_agent=user_agent_setting,
        storage_state_path=storage_state_setting,
        auto_attach_monitor=auto_attach_setting,
    ) as session:
        page = session.page
        humanizer: Optional[BrowserHumanizer] = (
            BrowserHumanizer(
                page,
                profile=humanize_profile,
                viewport_width=viewport_width,
                viewport_height=viewport_height,
            )
            if humanize_enabled
            else None
        )

        # Attach redirect/subresource SSRF route guard when allow_private_ips is False
        if not allow_private_ips and hasattr(page, "route"):
            async def _ssrf_route_guard(route: Any) -> None:
                req_url = getattr(route.request, "url", "")
                if req_url.startswith(("http://", "https://")):
                    try:
                        await asyncio.to_thread(validate_navigation_url_ssrf, req_url, False)
                    except BrowserLibraryError as ssrf_err:
                        logger.warning("SSRF route guard aborted %s: %s", req_url, ssrf_err)
                        await route.abort()
                        return
                await route.continue_()
            await page.route("**/*", _ssrf_route_guard)

        # Track the most recent completed navigation URL for session restoration on resume
        last_completed_nav_url: Optional[str] = None
        for prior_row in rows:
            if bool(prior_row[field_map["is_completed"]]) and str(prior_row[field_map["action_verb"]]).strip() == "goto":
                candidate_url = str(prior_row[field_map["locator_value"]]).strip() or str(prior_row[field_map["input_payload"]]).strip()
                if candidate_url:
                    last_completed_nav_url = _interpolate_string(candidate_url, session_variables)

        for current_row in rows:
            is_completed_flag = bool(current_row[field_map["is_completed"]])
            step_index = current_row[field_map["step_index"]]

            # Skip completed rows if resuming
            if resume and is_completed_flag:
                logger.debug(f"Skipping already completed step {step_index}")
                continue

            # If resuming and page has not navigated away from blank, restore last navigated URL
            if resume and page.url == "about:blank" and last_completed_nav_url:
                validate_navigation_url_ssrf(last_completed_nav_url, allow_private_ips=allow_private_ips)
                logger.info(f"Restoring navigation to {last_completed_nav_url} for resume")
                await page.goto(last_completed_nav_url, timeout=default_timeout)

            raw_verb = str(current_row[field_map["action_verb"]]).strip()
            raw_strategy = str(current_row[field_map["locator_strategy"]]).strip()
            raw_locator_value = str(current_row[field_map["locator_value"]]).strip()
            raw_input_payload = str(current_row[field_map["input_payload"]]).strip()
            timeout_ms = int(current_row[field_map["timeout_ms"]])
            wait_after_ms = int(current_row[field_map["wait_after_ms"]])
            save_var_key = str(current_row[field_map["save_var_key"]]).strip()
            artifact_path_raw = str(current_row[field_map["artifact_path"]]).strip()
            raw_fallback_locators = (
                current_row[field_map["fallback_locators"]]
                if "fallback_locators" in field_map
                else ""
            )
            is_optional_step = (
                bool(current_row[field_map["is_optional"]])
                if "is_optional" in field_map
                else False
            )

            # Variable interpolation
            interpolated_locator_val = _interpolate_string(raw_locator_value, session_variables)
            interpolated_payload = _interpolate_string(raw_input_payload, session_variables)
            interpolated_artifact_path = _interpolate_string(artifact_path_raw, session_variables)

            try:
                if humanizer is not None:
                    await humanizer.maybe_trigger_focus_loss()

                # Verb dispatch
                if raw_verb == "goto":
                    target_url = interpolated_locator_val if interpolated_locator_val else interpolated_payload
                    validate_navigation_url_ssrf(target_url, allow_private_ips=allow_private_ips)
                    await page.goto(target_url, timeout=timeout_ms)
                    if humanizer is not None:
                        await humanizer.idle_wander()

                elif raw_verb == "click":
                    candidates = _resolve_locator_candidates(
                        page, raw_strategy, interpolated_locator_val, raw_fallback_locators, session_variables
                    )
                    async def _do_click(loc: Any, t_ms: int) -> None:
                        if humanizer is not None:
                            await humanizer.click_locator(loc, timeout_ms=t_ms)
                        else:
                            await loc.click(timeout=t_ms)
                    await _execute_with_locator_fallback(candidates, timeout_ms, step_index, raw_verb, _do_click)

                elif raw_verb == "fill":
                    candidates = _resolve_locator_candidates(
                        page, raw_strategy, interpolated_locator_val, raw_fallback_locators, session_variables
                    )
                    async def _do_fill(loc: Any, t_ms: int) -> None:
                        if humanizer is not None:
                            await humanizer.fill_locator(loc, interpolated_payload, timeout_ms=t_ms)
                        else:
                            await loc.fill(interpolated_payload, timeout=t_ms)
                    await _execute_with_locator_fallback(candidates, timeout_ms, step_index, raw_verb, _do_fill)

                elif raw_verb == "select":
                    candidates = _resolve_locator_candidates(
                        page, raw_strategy, interpolated_locator_val, raw_fallback_locators, session_variables
                    )
                    async def _do_select(loc: Any, t_ms: int) -> None:
                        if humanizer is not None:
                            await humanizer.select_locator(loc, interpolated_payload, timeout_ms=t_ms)
                        else:
                            await loc.select_option(interpolated_payload, timeout=t_ms)
                    await _execute_with_locator_fallback(candidates, timeout_ms, step_index, raw_verb, _do_select)

                elif raw_verb == "press":
                    locator = _resolve_page_locator(page, raw_strategy, interpolated_locator_val)
                    if humanizer is not None:
                        await humanizer.press_key(interpolated_payload, locator=locator, timeout_ms=timeout_ms)
                    elif locator is not None:
                        await locator.press(interpolated_payload, timeout=timeout_ms)
                    else:
                        await page.keyboard.press(interpolated_payload)

                elif raw_verb == "wait_for":
                    if raw_strategy != "none" and interpolated_locator_val:
                        candidates = _resolve_locator_candidates(
                            page, raw_strategy, interpolated_locator_val, raw_fallback_locators, session_variables
                        )
                        async def _do_wait(loc: Any, t_ms: int) -> None:
                            await loc.wait_for(timeout=t_ms)
                        await _execute_with_locator_fallback(candidates, timeout_ms, step_index, raw_verb, _do_wait)
                    else:
                        await page.wait_for_timeout(timeout_ms)

                elif raw_verb == "extract_text":
                    candidates = _resolve_locator_candidates(
                        page, raw_strategy, interpolated_locator_val, raw_fallback_locators, session_variables
                    )
                    async def _do_extract_text(loc: Any, t_ms: int) -> Any:
                        return await loc.text_content(timeout=t_ms)
                    extracted_text = await _execute_with_locator_fallback(
                        candidates, timeout_ms, step_index, raw_verb, _do_extract_text
                    )
                    extracted_result = str(extracted_text) if extracted_text is not None else ""
                    current_row[field_map["extracted_value"]] = extracted_result
                    if save_var_key:
                        session_variables[save_var_key] = extracted_result

                elif raw_verb == "extract_attr":
                    candidates = _resolve_locator_candidates(
                        page, raw_strategy, interpolated_locator_val, raw_fallback_locators, session_variables
                    )
                    attribute_target = interpolated_payload.strip()
                    async def _do_extract_attr(loc: Any, t_ms: int) -> Any:
                        return await loc.get_attribute(attribute_target, timeout=t_ms)
                    extracted_attr = await _execute_with_locator_fallback(
                        candidates, timeout_ms, step_index, raw_verb, _do_extract_attr
                    )
                    extracted_result = str(extracted_attr) if extracted_attr is not None else ""
                    current_row[field_map["extracted_value"]] = extracted_result
                    if save_var_key:
                        session_variables[save_var_key] = extracted_result

                elif raw_verb == "screenshot":
                    target_image_path = interpolated_artifact_path or interpolated_payload
                    if not target_image_path:
                        raise BrowserLibraryError(
                            ERR_BROWSER_IO_FAILURE,
                            f"Step {step_index}: screenshot requires artifact_path or input_payload"
                        )
                    parent_directory = os.path.dirname(os.path.abspath(target_image_path))
                    if parent_directory:
                        os.makedirs(parent_directory, exist_ok=True)

                    locator = _resolve_page_locator(page, raw_strategy, interpolated_locator_val)
                    if locator is not None:
                        await locator.screenshot(path=target_image_path, timeout=timeout_ms)
                    else:
                        await page.screenshot(path=target_image_path, timeout=timeout_ms)
                    current_row[field_map["artifact_path"]] = target_image_path

                elif raw_verb == "eval_js":
                    if not allow_eval_js:
                        raise BrowserLibraryError(
                            ERR_BROWSER_SCHEMA_INVALID,
                            f"Step {step_index}: eval_js is disabled by policy (set allow_eval_js=True to permit)"
                        )
                    script_code = interpolated_payload if interpolated_payload else interpolated_locator_val
                    eval_output = await page.evaluate(script_code)
                    if isinstance(eval_output, (str, int, float, bool)):
                        eval_str = str(eval_output)
                    else:
                        eval_str = json.dumps(eval_output)
                    current_row[field_map["extracted_value"]] = eval_str
                    if save_var_key:
                        session_variables[save_var_key] = eval_str

                elif raw_verb == "aria_snapshot":
                    if raw_strategy != "none" and interpolated_locator_val:
                        candidates = _resolve_locator_candidates(
                            page, raw_strategy, interpolated_locator_val, raw_fallback_locators, session_variables
                        )
                        async def _do_aria(loc: Any, t_ms: int) -> Any:
                            return await loc.aria_snapshot(timeout=t_ms)
                        snapshot_out = await _execute_with_locator_fallback(
                            candidates, timeout_ms, step_index, raw_verb, _do_aria
                        )
                    else:
                        snapshot_out = await page.locator("body").aria_snapshot(timeout=timeout_ms)
                    snapshot_str = str(snapshot_out) if snapshot_out is not None else ""
                    current_row[field_map["extracted_value"]] = snapshot_str
                    if save_var_key:
                        session_variables[save_var_key] = snapshot_str

                elif raw_verb == "assert_visible":
                    candidates = _resolve_locator_candidates(
                        page, raw_strategy, interpolated_locator_val, raw_fallback_locators, session_variables
                    )
                    async def _do_assert_vis(loc: Any, t_ms: int) -> None:
                        await loc.wait_for(state="visible", timeout=t_ms)
                        if not await loc.is_visible():
                            raise BrowserLibraryError(
                                ERR_BROWSER_LOCATOR_NOT_FOUND,
                                f"Step {step_index}: locator is not visible"
                            )
                    await _execute_with_locator_fallback(
                        candidates, timeout_ms, step_index, raw_verb, _do_assert_vis
                    )

                elif raw_verb == "assert_text":
                    candidates = _resolve_locator_candidates(
                        page, raw_strategy, interpolated_locator_val, raw_fallback_locators, session_variables
                    )
                    async def _do_assert_text(loc: Any, t_ms: int) -> Any:
                        return await loc.text_content(timeout=t_ms)
                    actual_raw = await _execute_with_locator_fallback(
                        candidates, timeout_ms, step_index, raw_verb, _do_assert_text
                    )
                    actual_text = str(actual_raw) if actual_raw is not None else ""
                    if not interpolated_payload:
                        raise BrowserLibraryError(
                            ERR_BROWSER_SCHEMA_INVALID,
                            f"Step {step_index}: assert_text requires non-empty expected text"
                        )
                    if interpolated_payload not in actual_text:
                        raise BrowserLibraryError(
                            ERR_BROWSER_LOCATOR_NOT_FOUND,
                            f"Step {step_index}: expected text {interpolated_payload!r} not found in {actual_text!r}"
                        )
                    current_row[field_map["extracted_value"]] = actual_text
                    if save_var_key:
                        session_variables[save_var_key] = actual_text

                elif raw_verb == "scroll":
                    if raw_strategy != "none" and interpolated_locator_val:
                        candidates = _resolve_locator_candidates(
                            page, raw_strategy, interpolated_locator_val, raw_fallback_locators, session_variables
                        )
                        async def _do_scroll(loc: Any, t_ms: int) -> None:
                            await loc.scroll_into_view_if_needed(timeout=t_ms)
                        await _execute_with_locator_fallback(
                            candidates, timeout_ms, step_index, raw_verb, _do_scroll
                        )
                    else:
                        dx, dy = 0, 600
                        payload_clean = interpolated_payload.strip()
                        if payload_clean:
                            if "," in payload_clean:
                                parts = payload_clean.split(",", 1)
                                dx = int(parts[0].strip() or 0)
                                dy = int(parts[1].strip() or 0)
                            else:
                                dy = int(payload_clean)
                        await page.mouse.wheel(dx, dy)

                elif raw_verb == "save_storage_state":
                    target_state_path = interpolated_artifact_path or interpolated_payload
                    if not target_state_path:
                        raise BrowserLibraryError(
                            ERR_BROWSER_IO_FAILURE,
                            f"Step {step_index}: save_storage_state requires artifact_path or input_payload"
                        )
                    state_parent = os.path.dirname(os.path.abspath(target_state_path))
                    if state_parent:
                        os.makedirs(state_parent, exist_ok=True)
                    await page.context.storage_state(path=target_state_path)
                    current_row[field_map["artifact_path"]] = target_state_path

                else:
                    raise BrowserLibraryError(
                        ERR_BROWSER_UNKNOWN_VERB,
                        f"Step {step_index}: unrecognized action_verb '{raw_verb}'"
                    )

                # Post-step settling pause
                if wait_after_ms > 0:
                    actual_wait_ms = humanizer.settle_ms(wait_after_ms) if humanizer is not None else wait_after_ms
                    if actual_wait_ms > 0:
                        await page.wait_for_timeout(actual_wait_ms)

                # Mark step success and persist atomically
                current_row[field_map["is_completed"]] = True
                current_row[field_map["error_code"]] = ERR_BROWSER_SUCCESS
                write_success = bejson_core_atomic_write(str(resolved_path), playbook_document)
                if not write_success:
                    raise BrowserLibraryError(
                        ERR_BROWSER_IO_FAILURE,
                        f"Atomic writeback failed for step {step_index}"
                    )

            except Exception as step_exc:
                # Classify error code from exception
                determined_error_code: int = ERR_BROWSER_IO_FAILURE
                if isinstance(step_exc, BrowserLibraryError):
                    determined_error_code = step_exc.code
                else:
                    exception_type_name = type(step_exc).__name__.lower()
                    exception_message = str(step_exc).lower()
                    if "timeout" in exception_type_name or "timeout" in exception_message:
                        determined_error_code = ERR_BROWSER_ACTION_TIMEOUT
                    elif "locator" in exception_message or "waiting for selector" in exception_message:
                        determined_error_code = ERR_BROWSER_LOCATOR_NOT_FOUND
                    elif "launch" in exception_message or "browser" in exception_message:
                        determined_error_code = ERR_BROWSER_LAUNCH_FAILED
                    else:
                        determined_error_code = ERR_BROWSER_SCHEMA_INVALID

                if is_optional_step and determined_error_code in (
                    ERR_BROWSER_LOCATOR_NOT_FOUND,
                    ERR_BROWSER_ACTION_TIMEOUT,
                ):
                    logger.warning(
                        f"Optional step {step_index} ({raw_verb}) skipped after error {determined_error_code}: {step_exc}"
                    )
                    current_row[field_map["extracted_value"]] = "SKIPPED_OPTIONAL"
                    current_row[field_map["error_code"]] = ERR_BROWSER_SUCCESS
                    current_row[field_map["is_completed"]] = True
                    bejson_core_atomic_write(str(resolved_path), playbook_document)
                    continue

                # Record error code on row, write atomically, and halt cleanly
                current_row[field_map["error_code"]] = determined_error_code
                current_row[field_map["is_completed"]] = False
                bejson_core_atomic_write(str(resolved_path), playbook_document)
                raise BrowserLibraryError(
                    determined_error_code,
                    f"Step {step_index} ({raw_verb}) failed: {step_exc}"
                ) from step_exc

    return playbook_document


def run_browser_playbook(
    playbook_path: Union[str, Path],
    vars_override: Optional[Dict[str, Any]] = None,
    resume: bool = True,
    auto_attach_monitor: Optional[bool] = None,
    allow_private_ips: bool = True,
    allow_eval_js: bool = True,
    preloaded_document: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Synchronous entrypoint for executing a BEJSON 105a Browser Playbook row-by-row.
    Safely executes run_browser_playbook_async in a managed event loop or thread.
    """
    try:
        active_loop = asyncio.get_running_loop()
    except RuntimeError:
        active_loop = None

    if active_loop and active_loop.is_running():
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool_executor:
            future_result = pool_executor.submit(
                asyncio.run,
                run_browser_playbook_async(
                    playbook_path=playbook_path,
                    vars_override=vars_override,
                    resume=resume,
                    auto_attach_monitor=auto_attach_monitor,
                    allow_private_ips=allow_private_ips,
                    allow_eval_js=allow_eval_js,
                    preloaded_document=preloaded_document,
                )
            )
            return future_result.result()
    else:
        return asyncio.run(
            run_browser_playbook_async(
                playbook_path=playbook_path,
                vars_override=vars_override,
                resume=resume,
                auto_attach_monitor=auto_attach_monitor,
                allow_private_ips=allow_private_ips,
                allow_eval_js=allow_eval_js,
                preloaded_document=preloaded_document,
            )
        )


# ---------------------------------------------------------------------------
# High-Level Fluent Action List / Script Engine
# ---------------------------------------------------------------------------
class PlaywrightActionList:
    """
    Fluent, line-by-line, row-by-row, record-by-record action list builder
    for automated Playwright scripts in canonical BEJSON 105a format.
    Simplifies writing Playwright automation quickly while enforcing strict
    Format 105a invariants (column 0 record_uuid, O(1) field-map caching).
    """

    def __init__(
        self,
        name: str = "Playwright_Automation_Script",
        headless: bool = True,
        viewport_width: int = 1280,
        viewport_height: int = 720,
        default_timeout_ms: int = 30000,
        user_agent: str = "",
        storage_state_path: str = "",
        auto_attach_monitor: bool = True,
    ) -> None:
        self.name: str = name
        self.config: Dict[str, Any] = {
            "headless": headless,
            "viewport_width": viewport_width,
            "viewport_height": viewport_height,
            "default_timeout_ms": default_timeout_ms,
            "user_agent": user_agent,
            "storage_state_path": storage_state_path,
            "auto_attach_monitor": auto_attach_monitor,
        }
        self.actions: List[Dict[str, Any]] = []

    def add_action(
        self,
        action_verb: str,
        locator_strategy: str = "none",
        locator_value: str = "",
        input_payload: str = "",
        timeout_ms: int = 30000,
        wait_after_ms: int = 0,
        save_var_key: str = "",
        artifact_path: str = "",
        extracted_value: str = "",
        is_completed: bool = False,
        error_code: int = 0,
        fallback_locators: Optional[List[Dict[str, str]]] = None,
        is_optional: bool = False,
    ) -> "PlaywrightActionList":
        """Appends a single action record to the automated action list."""
        step_index = len(self.actions) + 1
        action_record: Dict[str, Any] = {
            "step_index": step_index,
            "action_verb": action_verb,
            "locator_strategy": locator_strategy,
            "locator_value": locator_value,
            "input_payload": input_payload,
            "timeout_ms": timeout_ms,
            "wait_after_ms": wait_after_ms,
            "save_var_key": save_var_key,
            "extracted_value": extracted_value,
            "artifact_path": artifact_path,
            "is_completed": is_completed,
            "error_code": error_code,
        }
        if fallback_locators:
            action_record["fallback_locators"] = list(fallback_locators)
        if is_optional:
            action_record["is_optional"] = True
        self.actions.append(action_record)
        return self

    def goto(self, url: str, timeout_ms: int = 30000, wait_after_ms: int = 0) -> "PlaywrightActionList":
        """Navigates to the specified URL."""
        return self.add_action("goto", locator_strategy="none", locator_value=url, timeout_ms=timeout_ms, wait_after_ms=wait_after_ms)

    def click(self, selector: str, strategy: str = "css", timeout_ms: int = 30000, wait_after_ms: int = 0, fallback_locators: Optional[List[Dict[str, str]]] = None, is_optional: bool = False) -> "PlaywrightActionList":
        """Clicks on a target DOM element."""
        return self.add_action("click", locator_strategy=strategy, locator_value=selector, timeout_ms=timeout_ms, wait_after_ms=wait_after_ms, fallback_locators=fallback_locators, is_optional=is_optional)

    def fill(self, selector: str, value: str, strategy: str = "css", timeout_ms: int = 30000, wait_after_ms: int = 0, fallback_locators: Optional[List[Dict[str, str]]] = None, is_optional: bool = False) -> "PlaywrightActionList":
        """Fills an input or textarea element with text value."""
        return self.add_action("fill", locator_strategy=strategy, locator_value=selector, input_payload=value, timeout_ms=timeout_ms, wait_after_ms=wait_after_ms, fallback_locators=fallback_locators, is_optional=is_optional)

    def select(self, selector: str, value: str, strategy: str = "css", timeout_ms: int = 30000, wait_after_ms: int = 0, fallback_locators: Optional[List[Dict[str, str]]] = None, is_optional: bool = False) -> "PlaywrightActionList":
        """Selects an option in a dropdown element."""
        return self.add_action("select", locator_strategy=strategy, locator_value=selector, input_payload=value, timeout_ms=timeout_ms, wait_after_ms=wait_after_ms, fallback_locators=fallback_locators, is_optional=is_optional)

    def press(self, key: str, selector: str = "", strategy: str = "none", timeout_ms: int = 30000, wait_after_ms: int = 0, is_optional: bool = False) -> "PlaywrightActionList":
        """Presses a key on the keyboard or focused element."""
        return self.add_action("press", locator_strategy=strategy, locator_value=selector, input_payload=key, timeout_ms=timeout_ms, wait_after_ms=wait_after_ms, is_optional=is_optional)

    def wait_for(self, selector: str = "", strategy: str = "css", timeout_ms: int = 5000, wait_after_ms: int = 0, fallback_locators: Optional[List[Dict[str, str]]] = None, is_optional: bool = False) -> "PlaywrightActionList":
        """Waits for a selector to appear or a timeout pause if selector is empty."""
        actual_strategy = strategy if selector else "none"
        return self.add_action("wait_for", locator_strategy=actual_strategy, locator_value=selector, timeout_ms=timeout_ms, wait_after_ms=wait_after_ms, fallback_locators=fallback_locators, is_optional=is_optional)

    def extract_text(self, selector: str, strategy: str = "css", save_var_key: str = "", timeout_ms: int = 30000, wait_after_ms: int = 0, fallback_locators: Optional[List[Dict[str, str]]] = None, is_optional: bool = False) -> "PlaywrightActionList":
        """Extracts text content from a DOM element into a session variable."""
        return self.add_action("extract_text", locator_strategy=strategy, locator_value=selector, save_var_key=save_var_key, timeout_ms=timeout_ms, wait_after_ms=wait_after_ms, fallback_locators=fallback_locators, is_optional=is_optional)

    def extract_attr(self, selector: str, attribute: str, strategy: str = "css", save_var_key: str = "", timeout_ms: int = 30000, wait_after_ms: int = 0, fallback_locators: Optional[List[Dict[str, str]]] = None, is_optional: bool = False) -> "PlaywrightActionList":
        """Extracts an attribute value from a DOM element into a session variable."""
        return self.add_action("extract_attr", locator_strategy=strategy, locator_value=selector, input_payload=attribute, save_var_key=save_var_key, timeout_ms=timeout_ms, wait_after_ms=wait_after_ms, fallback_locators=fallback_locators, is_optional=is_optional)

    def screenshot(self, artifact_path: str, selector: str = "", strategy: str = "none", timeout_ms: int = 30000, wait_after_ms: int = 0, is_optional: bool = False) -> "PlaywrightActionList":
        """Captures a screenshot of the entire page or a specific locator."""
        return self.add_action("screenshot", locator_strategy=strategy, locator_value=selector, artifact_path=artifact_path, timeout_ms=timeout_ms, wait_after_ms=wait_after_ms, is_optional=is_optional)

    def eval_js(self, script: str, save_var_key: str = "", timeout_ms: int = 30000, wait_after_ms: int = 0) -> "PlaywrightActionList":
        """Evaluates JavaScript expression in browser context."""
        return self.add_action("eval_js", locator_strategy="none", locator_value="", input_payload=script, save_var_key=save_var_key, timeout_ms=timeout_ms, wait_after_ms=wait_after_ms)

    def aria_snapshot(self, selector: str = "", strategy: str = "none", save_var_key: str = "", timeout_ms: int = 10000, wait_after_ms: int = 0, is_optional: bool = False) -> "PlaywrightActionList":
        """Captures an accessibility tree YAML snapshot for the page or a specific locator."""
        actual_strategy = strategy if selector else "none"
        return self.add_action("aria_snapshot", locator_strategy=actual_strategy, locator_value=selector, save_var_key=save_var_key, timeout_ms=timeout_ms, wait_after_ms=wait_after_ms, is_optional=is_optional)

    def assert_visible(self, selector: str, strategy: str = "css", timeout_ms: int = 5000, wait_after_ms: int = 0, fallback_locators: Optional[List[Dict[str, str]]] = None, is_optional: bool = False) -> "PlaywrightActionList":
        """Asserts that the target DOM element is visible within timeout_ms."""
        return self.add_action("assert_visible", locator_strategy=strategy, locator_value=selector, timeout_ms=timeout_ms, wait_after_ms=wait_after_ms, fallback_locators=fallback_locators, is_optional=is_optional)

    def assert_text(self, selector: str, expected_text: str, strategy: str = "css", save_var_key: str = "", timeout_ms: int = 5000, wait_after_ms: int = 0, fallback_locators: Optional[List[Dict[str, str]]] = None, is_optional: bool = False) -> "PlaywrightActionList":
        """Asserts that the target DOM element contains expected_text."""
        return self.add_action("assert_text", locator_strategy=strategy, locator_value=selector, input_payload=expected_text, save_var_key=save_var_key, timeout_ms=timeout_ms, wait_after_ms=wait_after_ms, fallback_locators=fallback_locators, is_optional=is_optional)

    def scroll(self, delta_y: int = 600, delta_x: int = 0, selector: str = "", strategy: str = "none", timeout_ms: int = 5000, wait_after_ms: int = 0, is_optional: bool = False) -> "PlaywrightActionList":
        """Scrolls the viewport by (delta_x, delta_y) or scrolls a locator into view."""
        actual_strategy = strategy if selector else "none"
        payload = "" if selector else f"{delta_x},{delta_y}"
        return self.add_action("scroll", locator_strategy=actual_strategy, locator_value=selector, input_payload=payload, timeout_ms=timeout_ms, wait_after_ms=wait_after_ms, is_optional=is_optional)

    def save_storage_state(self, artifact_path: str, timeout_ms: int = 10000, wait_after_ms: int = 0) -> "PlaywrightActionList":
        """Saves browser context storage state (cookies and localStorage) to artifact_path."""
        return self.add_action("save_storage_state", locator_strategy="none", locator_value="", artifact_path=artifact_path, timeout_ms=timeout_ms, wait_after_ms=wait_after_ms)

    def to_bejson_105a(self) -> Dict[str, Any]:
        """Compiles the action list into a canonical BEJSON 105a document dictionary."""
        return create_playwright_action_list_105a(
            name=self.name,
            actions=self.actions,
            config=self.config,
        )

    def validate(self, raise_on_error: bool = False) -> Any:
        """Validates the in-memory action list against the two-tier barrier validator."""
        doc = self.to_bejson_105a()
        res = validate_browser_playbook(doc, is_file=False)
        if raise_on_error and not res.valid:
            raise BrowserLibraryError(
                ERR_BROWSER_SCHEMA_INVALID,
                f"Action list validation failed: {'; '.join(res.errors)}"
            )
        return res

    def save(self, file_path: Union[str, Path], validate_first: bool = True) -> Path:
        """Atomically saves the action list to a BEJSON 105a file."""
        if validate_first:
            self.validate(raise_on_error=True)
        doc = self.to_bejson_105a()
        target_path = Path(file_path).resolve()
        target_path.parent.mkdir(parents=True, exist_ok=True)
        success = bejson_core_atomic_write(str(target_path), doc)
        if not success:
            raise BrowserLibraryError(
                ERR_BROWSER_IO_FAILURE,
                f"Failed to atomically write action list to {target_path}"
            )
        return target_path

    def run(
        self,
        playbook_path: Optional[Union[str, Path]] = None,
        vars_override: Optional[Dict[str, Any]] = None,
        resume: bool = True,
        auto_attach_monitor: Optional[bool] = None,
        allow_private_ips: bool = True,
        allow_eval_js: bool = True,
    ) -> Dict[str, Any]:
        """Runs the action list using the synchronous Playwright runner."""
        is_temp = not bool(playbook_path)
        if playbook_path:
            p = self.save(playbook_path)
        else:
            import tempfile
            tmp = tempfile.NamedTemporaryFile(suffix=".105a.bejson", delete=False)
            tmp.close()
            p = self.save(tmp.name)
        try:
            return run_browser_playbook(
                p,
                vars_override=vars_override,
                resume=resume,
                auto_attach_monitor=auto_attach_monitor,
                allow_private_ips=allow_private_ips,
                allow_eval_js=allow_eval_js,
            )
        finally:
            if is_temp:
                try:
                    Path(p).unlink(missing_ok=True)
                except OSError:
                    pass

    async def run_async(
        self,
        playbook_path: Optional[Union[str, Path]] = None,
        vars_override: Optional[Dict[str, Any]] = None,
        resume: bool = True,
        auto_attach_monitor: Optional[bool] = None,
        allow_private_ips: bool = True,
        allow_eval_js: bool = True,
    ) -> Dict[str, Any]:
        """Runs the action list using the asynchronous Playwright runner."""
        is_temp = not bool(playbook_path)
        if playbook_path:
            p = self.save(playbook_path)
        else:
            import tempfile
            tmp = tempfile.NamedTemporaryFile(suffix=".105a.bejson", delete=False)
            tmp.close()
            p = self.save(tmp.name)
        try:
            return await run_browser_playbook_async(
                p,
                vars_override=vars_override,
                resume=resume,
                auto_attach_monitor=auto_attach_monitor,
                allow_private_ips=allow_private_ips,
                allow_eval_js=allow_eval_js,
            )
        finally:
            if is_temp:
                try:
                    Path(p).unlink(missing_ok=True)
                except OSError:
                    pass


# Canonical Aliases
BrowserActionList = PlaywrightActionList
PlaywrightScript = PlaywrightActionList
BrowserPlaybookBuilder = PlaywrightActionList

