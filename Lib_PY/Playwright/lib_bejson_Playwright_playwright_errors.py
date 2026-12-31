"""
Library:        lib_bejson_Playwright_playwright_errors.py
Family:         Playwright
Description:    Canonical error registry and exception classes for BEJSON Playwright Action List and Recon execution.
Version:        1.1.0
Date:           2026-12-08
Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:  a9c3e1f4-8b2d-4c6a-9f1e-5d4b3a2c1e08
Release_Version: 350
Domains:        [global, libraries_105, python]
License:        PolyForm-Noncommercial-1.0.0
Module Purpose: Canonical error registry and exception classes for BEJSON Playwright Action List and Recon execution.
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Format_Creator: Elton Boehnen
"""

from __future__ import annotations

VERSION = "1.1.0"

import os
import sys
from typing import Dict, Final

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
    ERROR_DESCRIPTIONS as _BASE_ERROR_DESCRIPTIONS,
    BrowserLibraryError,
)

# Playwright Recon Error Codes (607-610 inside allocated 600-629 block)
ERR_PLAYWRIGHT_RECON_INVALID_URL: Final[int] = 607
ERR_PLAYWRIGHT_RECON_NAVIGATION_FAILED: Final[int] = 608
ERR_PLAYWRIGHT_RECON_PACKAGE_FAILED: Final[int] = 609
ERR_PLAYWRIGHT_RECON_DEPENDENCY_MISSING: Final[int] = 610

ERROR_DESCRIPTIONS: Final[Dict[int, str]] = {
    **_BASE_ERROR_DESCRIPTIONS,
    ERR_PLAYWRIGHT_RECON_INVALID_URL: "Target URL failed scheme or format validation (must be http/https)",
    ERR_PLAYWRIGHT_RECON_NAVIGATION_FAILED: "Playwright navigation or DOM extraction failed for target URL",
    ERR_PLAYWRIGHT_RECON_PACKAGE_FAILED: "Failed to build or verify the recon ZIP bundle",
    ERR_PLAYWRIGHT_RECON_DEPENDENCY_MISSING: "Required Playwright runtime dependency is not installed",
}


class PlaywrightLibraryError(BrowserLibraryError):
    """Playwright-family exception supporting extended recon error codes (607-610)."""

    def __init__(self, code: int, message: str) -> None:
        self.code: int = code
        self.message: str = message
        self.description: str = ERROR_DESCRIPTIONS.get(code, "Unknown Playwright library error")
        Exception.__init__(self, f"[Error {self.code}] {self.description}: {self.message}")

__all__ = [
    "ERR_PLAYWRIGHT_SUCCESS",
    "ERR_PLAYWRIGHT_SCHEMA_INVALID",
    "ERR_PLAYWRIGHT_UNKNOWN_VERB",
    "ERR_PLAYWRIGHT_LOCATOR_NOT_FOUND",
    "ERR_PLAYWRIGHT_ACTION_TIMEOUT",
    "ERR_PLAYWRIGHT_LAUNCH_FAILED",
    "ERR_PLAYWRIGHT_IO_FAILURE",
    "ERR_PLAYWRIGHT_RECON_INVALID_URL",
    "ERR_PLAYWRIGHT_RECON_NAVIGATION_FAILED",
    "ERR_PLAYWRIGHT_RECON_PACKAGE_FAILED",
    "ERR_PLAYWRIGHT_RECON_DEPENDENCY_MISSING",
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
