"""
Library:        __init__.py
Family:         Playwright
Description:    Package entry point for the BEJSON 105/105a/105SF Playwright library family.
Version:        1.2.0
Date:           2026-12-08
Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:  f5b8d0e2-6a9c-4c1f-c34b-5d7a9c1e3f46
Release_Version: 320
Domains:        [global, libraries_105, data_bejson, python]
License:        PolyForm-Noncommercial-1.0.0
"""

from __future__ import annotations

VERSION = "1.2.0"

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
    ERR_PLAYWRIGHT_RECON_DEPENDENCY_MISSING,
    ERR_PLAYWRIGHT_RECON_INVALID_URL,
    ERR_PLAYWRIGHT_RECON_NAVIGATION_FAILED,
    ERR_PLAYWRIGHT_RECON_PACKAGE_FAILED,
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
    SELECTOR_PRIORITY_ORDER,
    build_recipe_from_recon,
    export_playwright_recipe,
    export_playwright_recipe_json,
    export_recipe_from_recon,
    import_playwright_recipe,
    import_playwright_recipe_json,
    resolve_element_selector_chain,
    run_playwright_recipe,
    run_playwright_recipe_async,
)
from lib_bejson_Playwright_hackernews import (
    HN_DRAFT_FIELDS,
    HN_LOGIN_URL,
    HN_MAX_TITLE_CHARS,
    HN_POST_TYPES,
    HN_SUBMIT_URL,
    build_hn_draft_bejson_105a,
    build_hn_submit_recipe,
    export_hn_draft,
    export_hn_submit_recipe,
    import_hn_draft,
    launch_hn_submit_recipe,
    validate_hn_submission,
)
from lib_bejson_Playwright_recon_schemas import (
    RECON_BROWSER_ENGINES,
    RECON_ENTITIES,
    RECON_GUARD_SIGNAL_TYPES,
    RECON_LOCATOR_STRATEGIES,
    build_recon_blueprint_from_scan,
    create_empty_recon_blueprint_105sf,
)
from lib_bejson_Playwright_recon_validator import (
    recon_write_validated,
    validate_recon_blueprint,
)
from lib_bejson_Playwright_recon_core import (
    ReconBundleResult,
    ReconConfig,
    extract_recon_from_html,
    normalize_and_validate_url,
    package_recon_bundle_zip,
    scan_urls_with_playwright,
    validate_recon_zip,
)

from lib_bejson_Playwright_promo_schemas import (
    PROMO_CHANNELS,
    PROMO_CHANNEL_URLS,
    PROMO_LEDGER_FIELDS,
    PROMO_LEDGER_RECORD_TYPE,
    PROMO_METRICS_FIELDS,
    PROMO_METRICS_RECORD_TYPE,
    PROMO_POST_TYPES,
    PROMO_STATUSES,
    build_promo_channel_recipe_105a,
    create_promo_campaign_ledger_105a,
    create_promo_channel_metrics_105a,
)
from lib_bejson_Playwright_promo_validator import (
    BANNED_PROMO_FLUFF_TERMS,
    PromoValidationResult,
    validate_promo_campaign_ledger,
    validate_promo_channel_metrics,
    validate_promo_ledger_or_raise,
    validate_promo_metrics_or_raise,
    validate_promo_title_purpose_law,
)
from lib_bejson_Playwright_promo_core import (
    promo_export_channel_recipe,
    promo_extract_project_context,
    promo_ledger_add_entry,
    promo_ledger_has_duplicate,
    promo_ledger_load_or_init,
    promo_ledger_update_status,
    promo_ledger_write_validated,
    promo_metrics_record,
    promo_metrics_write_validated,
)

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
    "SELECTOR_PRIORITY_ORDER",
    "resolve_element_selector_chain",
    "build_recipe_from_recon",
    "export_recipe_from_recon",
    "export_playwright_recipe",
    "import_playwright_recipe",
    "export_playwright_recipe_json",
    "import_playwright_recipe_json",
    "run_playwright_recipe",
    "run_playwright_recipe_async",
    "HN_SUBMIT_URL",
    "HN_LOGIN_URL",
    "HN_MAX_TITLE_CHARS",
    "HN_POST_TYPES",
    "HN_DRAFT_FIELDS",
    "validate_hn_submission",
    "build_hn_draft_bejson_105a",
    "export_hn_draft",
    "import_hn_draft",
    "build_hn_submit_recipe",
    "export_hn_submit_recipe",
    "launch_hn_submit_recipe",
    "RECON_ENTITIES",
    "RECON_LOCATOR_STRATEGIES",
    "RECON_GUARD_SIGNAL_TYPES",
    "RECON_BROWSER_ENGINES",
    "create_empty_recon_blueprint_105sf",
    "build_recon_blueprint_from_scan",
    "validate_recon_blueprint",
    "recon_write_validated",
    "ReconConfig",
    "ReconBundleResult",
    "normalize_and_validate_url",
    "extract_recon_from_html",
    "scan_urls_with_playwright",
    "package_recon_bundle_zip",
    "validate_recon_zip",
    "PROMO_CHANNELS",
    "PROMO_CHANNEL_URLS",
    "PROMO_LEDGER_FIELDS",
    "PROMO_LEDGER_RECORD_TYPE",
    "PROMO_METRICS_FIELDS",
    "PROMO_METRICS_RECORD_TYPE",
    "PROMO_POST_TYPES",
    "PROMO_STATUSES",
    "build_promo_channel_recipe_105a",
    "create_promo_campaign_ledger_105a",
    "create_promo_channel_metrics_105a",
    "BANNED_PROMO_FLUFF_TERMS",
    "PromoValidationResult",
    "validate_promo_campaign_ledger",
    "validate_promo_channel_metrics",
    "validate_promo_ledger_or_raise",
    "validate_promo_metrics_or_raise",
    "validate_promo_title_purpose_law",
    "promo_export_channel_recipe",
    "promo_extract_project_context",
    "promo_ledger_add_entry",
    "promo_ledger_has_duplicate",
    "promo_ledger_load_or_init",
    "promo_ledger_update_status",
    "promo_ledger_write_validated",
    "promo_metrics_record",
    "promo_metrics_write_validated",
]
