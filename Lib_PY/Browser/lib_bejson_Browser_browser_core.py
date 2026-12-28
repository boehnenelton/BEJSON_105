"""
Library:        lib_bejson_Browser_browser_core.py
Family:         Browser
Description:    Unified Playwright session driver and 105a row-by-row playbook execution engine.
Version:        1.0.1
Date:           2026-12-28
Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:  d7b3a910-4e52-4c8f-a134-202612280214
Release_Version: 320
Domains:        [global, libraries_105, data_bejson, python]
License:        PolyForm-Noncommercial-1.0.0
"""

from __future__ import annotations

VERSION = "1.0.1"

import asyncio
import concurrent.futures
import json
import logging
import os
import re
import sys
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
    ResilientPIDLock,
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
        except Exception:
            pass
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
            except Exception:
                pass
            self.page = None
        if self.context:
            try:
                await self.context.close()
            except Exception:
                pass
            self.context = None
        if self.browser:
            try:
                await self.browser.close()
            except Exception:
                pass
            self.browser = None
        if self.pw_cm:
            try:
                await self.pw_cm.__aexit__(None, None, None)
            except Exception:
                pass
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

    return re.sub(r"\{\{([a-zA-Z0-9_]+)\}\}", _replace_token, template_string)


def _resolve_page_locator(page: Any, strategy: str, value: str) -> Any:
    """
    Resolves a Playwright locator from strategy and selector value.
    """
    strategy_clean = strategy.strip().lower()
    val_clean = value.strip()

    if strategy_clean == "css":
        return page.locator(val_clean)
    elif strategy_clean == "role":
        return page.get_by_role(val_clean)
    elif strategy_clean == "text":
        return page.get_by_text(val_clean)
    elif strategy_clean == "testid":
        return page.get_by_test_id(val_clean)
    elif strategy_clean == "xpath":
        return page.locator(f"xpath={val_clean}")
    elif strategy_clean == "none" or not strategy_clean:
        return None
    else:
        raise BrowserLibraryError(
            ERR_BROWSER_SCHEMA_INVALID,
            f"Unsupported locator strategy: {strategy}"
        )


# ---------------------------------------------------------------------------
# Playbook Execution Engine
# ---------------------------------------------------------------------------
async def run_browser_playbook_async(
    playbook_path: Union[str, Path],
    vars_override: Optional[Dict[str, Any]] = None,
    resume: bool = True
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

    # 1. Load and validate the 105a playbook document
    validation_result = validate_browser_playbook(resolved_path, is_file=True)
    if not validation_result.valid:
        error_summary = "; ".join(validation_result.errors[:3])
        raise BrowserLibraryError(
            ERR_BROWSER_SCHEMA_INVALID,
            f"Playbook validation failed: {error_summary}"
        )

    try:
        with open(resolved_path, "r", encoding="utf-8") as file_read_handle:
            playbook_document: Dict[str, Any] = json.load(file_read_handle)
    except Exception as read_err:
        raise BrowserLibraryError(
            ERR_BROWSER_IO_FAILURE,
            f"Failed to read playbook document: {read_err}"
        ) from read_err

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
    auto_attach_setting = bool(config_dict.get("auto_attach_monitor", True))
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
                    await page.goto(target_url, timeout=timeout_ms)
                    if humanizer is not None:
                        await humanizer.idle_wander()

                elif raw_verb == "click":
                    locator = _resolve_page_locator(page, raw_strategy, interpolated_locator_val)
                    if locator is None:
                        raise BrowserLibraryError(
                            ERR_BROWSER_LOCATOR_NOT_FOUND,
                            f"Step {step_index}: click action requires a valid locator"
                        )
                    if humanizer is not None:
                        await humanizer.click_locator(locator, timeout_ms=timeout_ms)
                    else:
                        await locator.click(timeout=timeout_ms)

                elif raw_verb == "fill":
                    locator = _resolve_page_locator(page, raw_strategy, interpolated_locator_val)
                    if locator is None:
                        raise BrowserLibraryError(
                            ERR_BROWSER_LOCATOR_NOT_FOUND,
                            f"Step {step_index}: fill action requires a valid locator"
                        )
                    if humanizer is not None:
                        await humanizer.fill_locator(locator, interpolated_payload, timeout_ms=timeout_ms)
                    else:
                        await locator.fill(interpolated_payload, timeout=timeout_ms)

                elif raw_verb == "select":
                    locator = _resolve_page_locator(page, raw_strategy, interpolated_locator_val)
                    if locator is None:
                        raise BrowserLibraryError(
                            ERR_BROWSER_LOCATOR_NOT_FOUND,
                            f"Step {step_index}: select action requires a valid locator"
                        )
                    if humanizer is not None:
                        await humanizer.select_locator(locator, interpolated_payload, timeout_ms=timeout_ms)
                    else:
                        await locator.select_option(interpolated_payload, timeout=timeout_ms)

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
                        locator = _resolve_page_locator(page, raw_strategy, interpolated_locator_val)
                        await locator.wait_for(timeout=timeout_ms)
                    else:
                        await page.wait_for_timeout(timeout_ms)

                elif raw_verb == "extract_text":
                    locator = _resolve_page_locator(page, raw_strategy, interpolated_locator_val)
                    if locator is None:
                        raise BrowserLibraryError(
                            ERR_BROWSER_LOCATOR_NOT_FOUND,
                            f"Step {step_index}: extract_text requires a valid locator"
                        )
                    extracted_text = await locator.text_content(timeout=timeout_ms)
                    extracted_result = str(extracted_text) if extracted_text is not None else ""
                    current_row[field_map["extracted_value"]] = extracted_result
                    if save_var_key:
                        session_variables[save_var_key] = extracted_result

                elif raw_verb == "extract_attr":
                    locator = _resolve_page_locator(page, raw_strategy, interpolated_locator_val)
                    if locator is None:
                        raise BrowserLibraryError(
                            ERR_BROWSER_LOCATOR_NOT_FOUND,
                            f"Step {step_index}: extract_attr requires a valid locator"
                        )
                    attribute_target = interpolated_payload.strip()
                    extracted_attr = await locator.get_attribute(attribute_target, timeout=timeout_ms)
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
                    script_code = interpolated_payload if interpolated_payload else interpolated_locator_val
                    eval_output = await page.evaluate(script_code)
                    if isinstance(eval_output, (str, int, float, bool)):
                        eval_str = str(eval_output)
                    else:
                        eval_str = json.dumps(eval_output)
                    current_row[field_map["extracted_value"]] = eval_str
                    if save_var_key:
                        session_variables[save_var_key] = eval_str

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
    resume: bool = True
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
                    resume=resume
                )
            )
            return future_result.result()
    else:
        return asyncio.run(
            run_browser_playbook_async(
                playbook_path=playbook_path,
                vars_override=vars_override,
                resume=resume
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
    ) -> "PlaywrightActionList":
        """Appends a single action record to the automated action list."""
        step_index = len(self.actions) + 1
        action_record = {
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
        self.actions.append(action_record)
        return self

    def goto(self, url: str, timeout_ms: int = 30000, wait_after_ms: int = 0) -> "PlaywrightActionList":
        """Navigates to the specified URL."""
        return self.add_action("goto", locator_strategy="none", locator_value=url, timeout_ms=timeout_ms, wait_after_ms=wait_after_ms)

    def click(self, selector: str, strategy: str = "css", timeout_ms: int = 30000, wait_after_ms: int = 0) -> "PlaywrightActionList":
        """Clicks on a target DOM element."""
        return self.add_action("click", locator_strategy=strategy, locator_value=selector, timeout_ms=timeout_ms, wait_after_ms=wait_after_ms)

    def fill(self, selector: str, value: str, strategy: str = "css", timeout_ms: int = 30000, wait_after_ms: int = 0) -> "PlaywrightActionList":
        """Fills an input or textarea element with text value."""
        return self.add_action("fill", locator_strategy=strategy, locator_value=selector, input_payload=value, timeout_ms=timeout_ms, wait_after_ms=wait_after_ms)

    def select(self, selector: str, value: str, strategy: str = "css", timeout_ms: int = 30000, wait_after_ms: int = 0) -> "PlaywrightActionList":
        """Selects an option in a dropdown element."""
        return self.add_action("select", locator_strategy=strategy, locator_value=selector, input_payload=value, timeout_ms=timeout_ms, wait_after_ms=wait_after_ms)

    def press(self, key: str, selector: str = "", strategy: str = "none", timeout_ms: int = 30000, wait_after_ms: int = 0) -> "PlaywrightActionList":
        """Presses a key on the keyboard or focused element."""
        return self.add_action("press", locator_strategy=strategy, locator_value=selector, input_payload=key, timeout_ms=timeout_ms, wait_after_ms=wait_after_ms)

    def wait_for(self, selector: str = "", strategy: str = "css", timeout_ms: int = 5000, wait_after_ms: int = 0) -> "PlaywrightActionList":
        """Waits for a selector to appear or a timeout pause if selector is empty."""
        actual_strategy = strategy if selector else "none"
        return self.add_action("wait_for", locator_strategy=actual_strategy, locator_value=selector, timeout_ms=timeout_ms, wait_after_ms=wait_after_ms)

    def extract_text(self, selector: str, strategy: str = "css", save_var_key: str = "", timeout_ms: int = 30000, wait_after_ms: int = 0) -> "PlaywrightActionList":
        """Extracts text content from a DOM element into a session variable."""
        return self.add_action("extract_text", locator_strategy=strategy, locator_value=selector, save_var_key=save_var_key, timeout_ms=timeout_ms, wait_after_ms=wait_after_ms)

    def extract_attr(self, selector: str, attribute: str, strategy: str = "css", save_var_key: str = "", timeout_ms: int = 30000, wait_after_ms: int = 0) -> "PlaywrightActionList":
        """Extracts an attribute value from a DOM element into a session variable."""
        return self.add_action("extract_attr", locator_strategy=strategy, locator_value=selector, input_payload=attribute, save_var_key=save_var_key, timeout_ms=timeout_ms, wait_after_ms=wait_after_ms)

    def screenshot(self, artifact_path: str, selector: str = "", strategy: str = "none", timeout_ms: int = 30000, wait_after_ms: int = 0) -> "PlaywrightActionList":
        """Captures a screenshot of the entire page or a specific locator."""
        return self.add_action("screenshot", locator_strategy=strategy, locator_value=selector, artifact_path=artifact_path, timeout_ms=timeout_ms, wait_after_ms=wait_after_ms)

    def eval_js(self, script: str, save_var_key: str = "", timeout_ms: int = 30000, wait_after_ms: int = 0) -> "PlaywrightActionList":
        """Evaluates JavaScript expression in browser context."""
        return self.add_action("eval_js", locator_strategy="none", locator_value="", input_payload=script, save_var_key=save_var_key, timeout_ms=timeout_ms, wait_after_ms=wait_after_ms)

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

    def save(
        self,
        file_path: Union[str, Path],
        validate_first: bool = True,
        lock_timeout_seconds: float = 10.0,
    ) -> Path:
        """Atomically saves the action list to a BEJSON 105a file under ResilientPIDLock."""
        if validate_first:
            self.validate(raise_on_error=True)
        doc = self.to_bejson_105a()
        target_path = Path(file_path).resolve()
        target_path.parent.mkdir(parents=True, exist_ok=True)
        lock_path = str(target_path) + ".lock"
        try:
            with ResilientPIDLock(lock_path, timeout_seconds=lock_timeout_seconds):
                success = bejson_core_atomic_write(str(target_path), doc)
        except Exception as write_exception:
            raise BrowserLibraryError(
                ERR_BROWSER_IO_FAILURE,
                f"Failed to atomically write action list to {target_path}: {write_exception}"
            ) from write_exception
        if not success:
            raise BrowserLibraryError(
                ERR_BROWSER_IO_FAILURE,
                f"Failed to atomically write action list to {target_path}"
            )
        if validate_first:
            recheck = validate_browser_playbook(str(target_path), is_file=True)
            if not recheck.valid:
                raise BrowserLibraryError(
                    ERR_BROWSER_SCHEMA_INVALID,
                    f"Post-write validation failed for {target_path}: {'; '.join(recheck.errors)}"
                )
        return target_path

    def run(
        self,
        playbook_path: Optional[Union[str, Path]] = None,
        vars_override: Optional[Dict[str, Any]] = None,
        resume: bool = True
    ) -> Dict[str, Any]:
        """Runs the action list using the synchronous Playwright runner."""
        is_temp_playbook = False
        if playbook_path:
            target_playbook_path = self.save(playbook_path)
        else:
            import tempfile
            tmp_handle = tempfile.NamedTemporaryFile(suffix=".105a.bejson", delete=False)
            tmp_handle.close()
            is_temp_playbook = True
            target_playbook_path = self.save(tmp_handle.name)
        try:
            return run_browser_playbook(target_playbook_path, vars_override=vars_override, resume=resume)
        finally:
            if is_temp_playbook:
                try:
                    target_playbook_path.unlink(missing_ok=True)
                except OSError:
                    pass

    async def run_async(
        self,
        playbook_path: Optional[Union[str, Path]] = None,
        vars_override: Optional[Dict[str, Any]] = None,
        resume: bool = True
    ) -> Dict[str, Any]:
        """Runs the action list using the asynchronous Playwright runner."""
        is_temp_playbook = False
        if playbook_path:
            target_playbook_path = self.save(playbook_path)
        else:
            import tempfile
            tmp_handle = tempfile.NamedTemporaryFile(suffix=".105a.bejson", delete=False)
            tmp_handle.close()
            is_temp_playbook = True
            target_playbook_path = self.save(tmp_handle.name)
        try:
            return await run_browser_playbook_async(target_playbook_path, vars_override=vars_override, resume=resume)
        finally:
            if is_temp_playbook:
                try:
                    target_playbook_path.unlink(missing_ok=True)
                except OSError:
                    pass


# Canonical Aliases
BrowserActionList = PlaywrightActionList
PlaywrightScript = PlaywrightActionList
BrowserPlaybookBuilder = PlaywrightActionList

