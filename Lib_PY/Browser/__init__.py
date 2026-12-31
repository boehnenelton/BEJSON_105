"""
Library:        __init__.py
Family:         Browser
Description:    Package entry point for the BEJSON 105a Browser library family.
Version:        1.0.0
Date:           2026-11-21
Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:  9bbbc629-3890-440a-b226-eb9e756ea2e5
Release_Version: 320
License:        PolyForm-Noncommercial-1.0.0
"""

from __future__ import annotations

import os
import sys

_CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
if _CURRENT_DIR not in sys.path:
    sys.path.insert(0, _CURRENT_DIR)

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
from lib_bejson_Browser_browser_schemas import (
    BROWSER_ACTION_OPTIONAL_FIELDS,
    BROWSER_ACTION_ROW_FIELDS,
    BROWSER_SESSION_CONFIG_FIELDS,
    create_browser_playbook_105a,
    create_empty_playbook,
    create_playwright_action_list_105a,
)
from lib_bejson_Browser_browser_validator import (
    ALLOWED_ACTION_VERBS,
    ALLOWED_LOCATOR_STRATEGIES,
    DOM_TARGETING_VERBS,
    validate_browser_barrier,
    validate_browser_playbook,
    validate_playbook_rows,
    validate_playwright_action_list,
    validate_playwright_barrier,
    validate_playwright_playbook,
)
from lib_bejson_Browser_browser_humanize import (
    BrowserHumanizePoint,
    BrowserHumanizeProfile,
    BrowserHumanizer,
    browser_humanize_create_rng,
    browser_humanize_mouse_path,
    browser_humanize_profile_from_config,
    browser_humanize_sample_click_offset,
    browser_humanize_sample_delay_ms,
)
from lib_bejson_Browser_browser_core import (
    BrowserActionList,
    BrowserPlaybookBuilder,
    BrowserSession,
    PlaywrightActionList,
    PlaywrightScript,
    run_browser_playbook,
    run_browser_playbook_async,
    parse_role_locator,
    run_with_browser,
    validate_navigation_url_ssrf,
)

__all__ = [
    "ERR_BROWSER_SUCCESS",
    "ERR_BROWSER_SCHEMA_INVALID",
    "ERR_BROWSER_UNKNOWN_VERB",
    "ERR_BROWSER_LOCATOR_NOT_FOUND",
    "ERR_BROWSER_ACTION_TIMEOUT",
    "ERR_BROWSER_LAUNCH_FAILED",
    "ERR_BROWSER_IO_FAILURE",
    "ERR_PLAYWRIGHT_SUCCESS",
    "ERR_PLAYWRIGHT_SCHEMA_INVALID",
    "ERR_PLAYWRIGHT_UNKNOWN_VERB",
    "ERR_PLAYWRIGHT_LOCATOR_NOT_FOUND",
    "ERR_PLAYWRIGHT_ACTION_TIMEOUT",
    "ERR_PLAYWRIGHT_LAUNCH_FAILED",
    "ERR_PLAYWRIGHT_IO_FAILURE",
    "ERROR_DESCRIPTIONS",
    "BrowserLibraryError",
    "PlaywrightLibraryError",
    "BROWSER_SESSION_CONFIG_FIELDS",
    "BROWSER_ACTION_ROW_FIELDS",
    "BROWSER_ACTION_OPTIONAL_FIELDS",
    "create_empty_playbook",
    "create_playwright_action_list_105a",
    "create_browser_playbook_105a",
    "ALLOWED_ACTION_VERBS",
    "ALLOWED_LOCATOR_STRATEGIES",
    "DOM_TARGETING_VERBS",
    "validate_browser_barrier",
    "validate_browser_playbook",
    "validate_playbook_rows",
    "validate_playwright_barrier",
    "validate_playwright_action_list",
    "validate_playwright_playbook",
    "BrowserHumanizePoint",
    "BrowserHumanizeProfile",
    "BrowserHumanizer",
    "browser_humanize_profile_from_config",
    "browser_humanize_create_rng",
    "browser_humanize_sample_delay_ms",
    "browser_humanize_sample_click_offset",
    "browser_humanize_mouse_path",
    "BrowserSession",
    "run_with_browser",
    "parse_role_locator",
    "validate_navigation_url_ssrf",
    "run_browser_playbook",
    "run_browser_playbook_async",
    "PlaywrightActionList",
    "BrowserActionList",
    "PlaywrightScript",
    "BrowserPlaybookBuilder",
]

