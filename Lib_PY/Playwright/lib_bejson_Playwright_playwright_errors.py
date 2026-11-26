"""
Library:        lib_bejson_Playwright_playwright_errors.py
Family:         Playwright
Description:    Canonical error registry and exception classes for BEJSON Playwright Action List execution.
Version:        1.0.0
Date:           2026-11-25
Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:  782df421-4d1a-4c91-9428-1ef89b72a6bc
Release_Version: 301
License:        PolyForm-Noncommercial-1.0.0
"""

from __future__ import annotations

import os
import sys

_CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
_BROWSER_DIR = os.path.normpath(os.path.join(_CURRENT_DIR, "..", "Browser"))
if os.path.isdir(_BROWSER_DIR) and _BROWSER_DIR not in sys.path:
    sys.path.insert(0, _BROWSER_DIR)

from lib_bejson_Browser_browser_errors import (
    ERR_BROWSER_ACTION_TIMEOUT,
    ERR_BROWSER_IO_FAILURE,
    ERR_BROWSER_LAUNCH_FAILED,
    ERR_BROWSER_LOCATOR_NOT_FOUND,
    ERR_BROWSER_SCHEMA_INVALID,
    ERR_BROWSER_SUCCESS,
    ERR_BROWSER_UNKNOWN_VERB,
    ERR_PLAYWRIGHT_ACTION_TIMEOUT,
    ERR_PLAYWRIGHT_IO_FAILURE,
    ERR_PLAYWRIGHT_LAUNCH_FAILED,
    ERR_PLAYWRIGHT_LOCATOR_NOT_FOUND,
    ERR_PLAYWRIGHT_SCHEMA_INVALID,
    ERR_PLAYWRIGHT_SUCCESS,
    ERR_PLAYWRIGHT_UNKNOWN_VERB,
    ERROR_DESCRIPTIONS,
    BrowserLibraryError,
    PlaywrightLibraryError,
)

__all__ = [
    "ERR_PLAYWRIGHT_SUCCESS",
    "ERR_PLAYWRIGHT_SCHEMA_INVALID",
    "ERR_PLAYWRIGHT_UNKNOWN_VERB",
    "ERR_PLAYWRIGHT_LOCATOR_NOT_FOUND",
    "ERR_PLAYWRIGHT_ACTION_TIMEOUT",
    "ERR_PLAYWRIGHT_LAUNCH_FAILED",
    "ERR_PLAYWRIGHT_IO_FAILURE",
    "ERR_BROWSER_SUCCESS",
    "ERR_BROWSER_SCHEMA_INVALID",
    "ERR_BROWSER_UNKNOWN_VERB",
    "ERR_BROWSER_LOCATOR_NOT_FOUND",
    "ERR_BROWSER_ACTION_TIMEOUT",
    "ERR_BROWSER_LAUNCH_FAILED",
    "ERR_BROWSER_IO_FAILURE",
    "ERROR_DESCRIPTIONS",
    "PlaywrightLibraryError",
    "BrowserLibraryError",
]
