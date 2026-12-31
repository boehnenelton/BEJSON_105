"""
Library:        lib_bejson_Playwright_playwright_schemas.py
Family:         Playwright
Description:    Canonical BEJSON 105a schema definitions and factories for Playwright Action Lists.
Version:        1.0.0
Date:           2026-11-25
Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:  4f3a2b1c-9e8d-4762-b91c-3a2b1c0d4e5f
Release_Version: 350
Domains:        [global, libraries_105, data_bejson, python]
License:        PolyForm-Noncommercial-1.0.0
Module Purpose: Canonical BEJSON 105a schema definitions and factories for Playwright Action Lists.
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

from lib_bejson_Browser_browser_schemas import (
    BROWSER_ACTION_ROW_FIELDS,
    BROWSER_SESSION_CONFIG_FIELDS,
    create_browser_playbook_105a,
    create_empty_playbook,
    create_playwright_action_list_105a,
)

PLAYWRIGHT_ACTION_ROW_FIELDS = BROWSER_ACTION_ROW_FIELDS
PLAYWRIGHT_SESSION_CONFIG_FIELDS = BROWSER_SESSION_CONFIG_FIELDS

__all__ = [
    "PLAYWRIGHT_ACTION_ROW_FIELDS",
    "PLAYWRIGHT_SESSION_CONFIG_FIELDS",
    "BROWSER_ACTION_ROW_FIELDS",
    "BROWSER_SESSION_CONFIG_FIELDS",
    "create_empty_playbook",
    "create_playwright_action_list_105a",
    "create_browser_playbook_105a",
]
