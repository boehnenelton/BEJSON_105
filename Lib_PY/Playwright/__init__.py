"""
Library:        __init__.py
Family:         Playwright
Description:    Package entry point for the BEJSON 105a Playwright library family.
Version:        1.1.0
Date:           2026-11-26
Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:  7c4d5e6f-8a9b-4120-a345-202611260615
Release_Version: 302
License:        PolyForm-Noncommercial-1.0.0
"""

from __future__ import annotations

import os
import sys

_CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
if _CURRENT_DIR not in sys.path:
    sys.path.insert(0, _CURRENT_DIR)

from lib_bejson_Playwright_playwright_errors import (
    ERR_PLAYWRIGHT_ACTION_TIMEOUT,
    ERR_PLAYWRIGHT_IO_FAILURE,
    ERR_PLAYWRIGHT_LAUNCH_FAILED,
    ERR_PLAYWRIGHT_LOCATOR_NOT_FOUND,
    ERR_PLAYWRIGHT_SCHEMA_INVALID,
    ERR_PLAYWRIGHT_SUCCESS,
    ERR_PLAYWRIGHT_UNKNOWN_VERB,
    ERROR_DESCRIPTIONS,
    PlaywrightLibraryError,
)
from lib_bejson_Playwright_playwright_schemas import (
    PLAYWRIGHT_ACTION_ROW_FIELDS,
    PLAYWRIGHT_SESSION_CONFIG_FIELDS,
    create_empty_playbook,
    create_playwright_action_list_105a,
)
from lib_bejson_Playwright_playwright_validator import (
    ALLOWED_ACTION_VERBS,
    ALLOWED_LOCATOR_STRATEGIES,
    DOM_TARGETING_VERBS,
    REQUIRED_PLAYBOOK_FIELDS,
    validate_playwright_action_list,
    validate_playwright_barrier,
    validate_playwright_playbook,
)
from lib_bejson_Playwright_playwright_core import (
    BrowserActionList,
    BrowserPlaybookBuilder,
    BrowserSession,
    PlaywrightActionList,
    PlaywrightScript,
    playwright_core_validate_or_raise,
    playwright_core_write_validated,
    run_browser_playbook,
    run_browser_playbook_async,
    run_playwright_action_list,
    run_playwright_action_list_async,
    run_with_browser,
)
from lib_bejson_Playwright_playwright_recipes import (
    export_playwright_recipe,
    export_playwright_recipe_json,
    import_playwright_recipe,
    import_playwright_recipe_json,
    run_playwright_recipe,
    run_playwright_recipe_async,
)

__all__ = [
    "ERR_PLAYWRIGHT_SUCCESS",
    "ERR_PLAYWRIGHT_SCHEMA_INVALID",
    "ERR_PLAYWRIGHT_UNKNOWN_VERB",
    "ERR_PLAYWRIGHT_LOCATOR_NOT_FOUND",
    "ERR_PLAYWRIGHT_ACTION_TIMEOUT",
    "ERR_PLAYWRIGHT_LAUNCH_FAILED",
    "ERR_PLAYWRIGHT_IO_FAILURE",
    "ERROR_DESCRIPTIONS",
    "PlaywrightLibraryError",
    "PLAYWRIGHT_ACTION_ROW_FIELDS",
    "PLAYWRIGHT_SESSION_CONFIG_FIELDS",
    "create_empty_playbook",
    "create_playwright_action_list_105a",
    "ALLOWED_ACTION_VERBS",
    "ALLOWED_LOCATOR_STRATEGIES",
    "DOM_TARGETING_VERBS",
    "REQUIRED_PLAYBOOK_FIELDS",
    "validate_playwright_barrier",
    "validate_playwright_action_list",
    "validate_playwright_playbook",
    "BrowserSession",
    "run_with_browser",
    "run_browser_playbook",
    "run_browser_playbook_async",
    "run_playwright_action_list",
    "run_playwright_action_list_async",
    "PlaywrightActionList",
    "BrowserActionList",
    "PlaywrightScript",
    "BrowserPlaybookBuilder",
    "playwright_core_validate_or_raise",
    "playwright_core_write_validated",
    "export_playwright_recipe",
    "import_playwright_recipe",
    "export_playwright_recipe_json",
    "import_playwright_recipe_json",
    "run_playwright_recipe",
    "run_playwright_recipe_async",
]
