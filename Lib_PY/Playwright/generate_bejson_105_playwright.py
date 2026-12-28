#!/usr/bin/env python3
"""
Script:        generate_bejson_105_playwright.py
Family:        Playwright
Description:   Thin delegating shim pointing to the canonical Browser/generate_bejson_105_playwright.py
               to prevent duplicate generator drift across families.
Version:       1.1.0
Release_Version: 320
Date:          2026-12-28
Author:        Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID: f2a3b4c5-6d7e-4890-b123-202612280219
Domains:       [global, libraries_105, python]
License:       PolyForm-Noncommercial-1.0.0
Runtime:       Python >= 3.10
"""

from __future__ import annotations

VERSION = "1.1.0"

import sys
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
_BROWSER_DIR = _SCRIPT_DIR.parent / "Browser"
if str(_BROWSER_DIR) not in sys.path:
    sys.path.insert(0, str(_BROWSER_DIR))

from generate_bejson_105_playwright import (
    build_exemplar_playwright_action_script,
    main,
)

__all__ = ["build_exemplar_playwright_action_script", "main"]

if __name__ == "__main__":
    main()
