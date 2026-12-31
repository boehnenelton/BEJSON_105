"""
Library:        lib_bejson_Playwright_playwright_core.py
Family:         Playwright
Description:    Playwright Session Driver, Row-by-Row Action List Execution Engine,
               and Fluent BEJSON 105a Script Builder with Live Monitor Auto-Attach.
Version:        1.0.0
Date:           2026-11-25
Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:  5c6d7e8f-1a2b-4390-8712-4e5f6a7b8c9d
Release_Version: 350
Domains:        [global, libraries_105, data_bejson, python]
License:        PolyForm-Noncommercial-1.0.0
Module Purpose: Playwright Session Driver, Row-by-Row Action List Execution Engine,
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Format_Creator: Elton Boehnen
"""

from __future__ import annotations

VERSION = "1.0.0"

import os
import sys

_CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
_BROWSER_DIR = os.path.normpath(os.path.join(_CURRENT_DIR, "..", "Browser"))
if os.path.isdir(_BROWSER_DIR) and _BROWSER_DIR not in sys.path:
    sys.path.insert(0, _BROWSER_DIR)

from lib_bejson_Browser_browser_core import (
    BrowserActionList,
    BrowserPlaybookBuilder,
    BrowserSession,
    PlaywrightActionList,
    PlaywrightScript,
    _attach_monitor_live_feed,
    run_browser_playbook,
    run_browser_playbook_async,
    run_with_browser,
)

# Canonical aliases
run_playwright_action_list = run_browser_playbook
run_playwright_action_list_async = run_browser_playbook_async

_CORE_DIR = os.path.normpath(os.path.join(_CURRENT_DIR, "..", "Core"))
if os.path.isdir(_CORE_DIR) and _CORE_DIR not in sys.path:
    sys.path.insert(0, _CORE_DIR)

import logging
from pathlib import Path
from typing import Any, Dict, Union

from lib_bejson_Core_bejson_core import ResilientPIDLock, bejson_core_atomic_write
from lib_bejson_Playwright_playwright_errors import (
    ERR_PLAYWRIGHT_IO_FAILURE,
    ERR_PLAYWRIGHT_SCHEMA_INVALID,
    PlaywrightLibraryError,
)
from lib_bejson_Playwright_playwright_validator import validate_playwright_action_list

_logger = logging.getLogger("bejson.playwright.core")


def playwright_core_validate_or_raise(
    input_data: Union[str, Path, Dict[str, Any]],
    is_file: bool = False,
) -> None:
    """Run the two-tier Playwright validation (own checks, then Core) and raise on failure."""
    result = validate_playwright_action_list(input_data, is_file=is_file)
    if not result.valid:
        raise PlaywrightLibraryError(
            ERR_PLAYWRIGHT_SCHEMA_INVALID,
            "Playwright schema validation failed: " + "; ".join(str(err) for err in result.errors),
        )


def playwright_core_write_validated(
    output_path: Union[str, Path],
    document: Dict[str, Any],
    lock_timeout_seconds: float = 10.0,
) -> Path:
    """
    Playwright family writer. Validates the document (Playwright checks, then Core), writes it with
    the Core locked atomic writer, then re-validates the file on disk. Only the Playwright family
    writes recipes through this path.
    """
    playwright_core_validate_or_raise(document)

    target_path = Path(output_path).expanduser().resolve()
    target_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = str(target_path) + ".lock"

    try:
        with ResilientPIDLock(lock_path, timeout_seconds=lock_timeout_seconds):
            bejson_core_atomic_write(str(target_path), document)
    except Exception as write_exception:
        raise PlaywrightLibraryError(
            ERR_PLAYWRIGHT_IO_FAILURE,
            f"Failed to write Playwright schema to {target_path}: {write_exception}",
        ) from write_exception

    playwright_core_validate_or_raise(str(target_path), is_file=True)
    _logger.info("Wrote and re-validated Playwright schema at %s", target_path)
    return target_path


__all__ = [
    "PlaywrightActionList",
    "PlaywrightScript",
    "BrowserActionList",
    "BrowserPlaybookBuilder",
    "BrowserSession",
    "run_with_browser",
    "run_browser_playbook",
    "run_browser_playbook_async",
    "run_playwright_action_list",
    "run_playwright_action_list_async",
    "playwright_core_validate_or_raise",
    "playwright_core_write_validated",
    "_attach_monitor_live_feed",
]
