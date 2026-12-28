"""
Library:        lib_bejson_Playwright_playwright_validator.py
Family:         Playwright
Description:    Read-only Two-Tier Validator for Playwright Action Lists. Tier 1 runs the Playwright
                family's own semantic checks; only when Tier 1 passes does Tier 2 run the Core family
                validator (validate_bejson + 105 integrity). All column lookups use the Core O(1) field map.
Version:        1.1.0
Date:           2026-11-26
Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:  3e7a9c12-5b48-4d6f-8a21-202611260626
Release_Version: 320
Domains:        [global, libraries_105, data_bejson, python]
License:        PolyForm-Noncommercial-1.0.0
"""

from __future__ import annotations

VERSION = "1.1.0"

import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Union

_CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
for _family_name in ("Core", "Browser"):
    _family_path = os.path.normpath(os.path.join(_CURRENT_DIR, "..", _family_name))
    if os.path.isdir(_family_path) and _family_path not in sys.path:
        sys.path.insert(0, _family_path)

from lib_bejson_Core_bejson_core import (
    bejson_core_get_field_map,
    bejson_core_verify_105_integrity,
)
from lib_bejson_Core_bejson_validator import ValidationResult, validate_bejson
from lib_bejson_Browser_browser_validator import (
    ALLOWED_ACTION_VERBS,
    ALLOWED_LOCATOR_STRATEGIES,
    DOM_TARGETING_VERBS,
    REQUIRED_PLAYBOOK_FIELDS,
    validate_browser_barrier,
    validate_browser_playbook,
)
from lib_bejson_Playwright_playwright_errors import (
    ERR_PLAYWRIGHT_LOCATOR_NOT_FOUND,
    ERR_PLAYWRIGHT_SCHEMA_INVALID,
    ERR_PLAYWRIGHT_UNKNOWN_VERB,
)


def _load_document(
    input_data: Union[str, Path, Dict[str, Any]],
    is_file: bool,
    result: ValidationResult,
) -> Union[Dict[str, Any], None]:
    """Load the document without mutation; record an error on result and return None on failure."""
    if isinstance(input_data, dict):
        return input_data
    if is_file or (isinstance(input_data, (str, Path)) and os.path.isfile(str(input_data))):
        try:
            with open(str(input_data), "r", encoding="utf-8") as file_handle:
                loaded = json.load(file_handle)
        except Exception as read_exception:
            result.add_error(f"[{ERR_PLAYWRIGHT_SCHEMA_INVALID}] Failed to read recipe file: {read_exception}")
            return None
    elif isinstance(input_data, str):
        try:
            loaded = json.loads(input_data)
        except Exception as parse_exception:
            result.add_error(f"[{ERR_PLAYWRIGHT_SCHEMA_INVALID}] Failed to parse recipe JSON string: {parse_exception}")
            return None
    else:
        result.add_error(f"[{ERR_PLAYWRIGHT_SCHEMA_INVALID}] Unsupported input_data type: {type(input_data)}")
        return None

    if not isinstance(loaded, dict):
        result.add_error(f"[{ERR_PLAYWRIGHT_SCHEMA_INVALID}] Recipe root must be a BEJSON object")
        return None
    return loaded


def _playwright_semantic_checks(document: Dict[str, Any], result: ValidationResult) -> None:
    """Tier 1: Playwright family checks. Column offsets come only from the Core field map."""
    try:
        field_map = bejson_core_get_field_map(document)
    except Exception as map_exception:
        result.add_error(f"[{ERR_PLAYWRIGHT_SCHEMA_INVALID}] Failed to build Core field map: {map_exception}")
        return

    for expected_column in REQUIRED_PLAYBOOK_FIELDS:
        if expected_column not in field_map:
            result.add_error(
                f"[{ERR_PLAYWRIGHT_SCHEMA_INVALID}] Missing mandatory column '{expected_column}' in recipe schema"
            )
    if not result.valid:
        return

    rows: List[List[Any]] = document.get("Values", [])
    if not isinstance(rows, list):
        result.add_error(f"[{ERR_PLAYWRIGHT_SCHEMA_INVALID}] Values must be a list")
        return

    for row_position, row_values in enumerate(rows):
        if not isinstance(row_values, list):
            result.add_error(f"[{ERR_PLAYWRIGHT_SCHEMA_INVALID}] Row {row_position}: row must be a list")
            continue

        action_verb_raw = row_values[field_map["action_verb"]]
        if not isinstance(action_verb_raw, str):
            result.add_error(
                f"[{ERR_PLAYWRIGHT_SCHEMA_INVALID}] Row {row_position}: "
                f"action_verb must be string, got {type(action_verb_raw).__name__}"
            )
            continue
        action_verb = action_verb_raw.strip()
        if action_verb not in ALLOWED_ACTION_VERBS:
            result.add_error(
                f"[{ERR_PLAYWRIGHT_UNKNOWN_VERB}] Row {row_position}: "
                f"unrecognized action_verb '{action_verb}'. Permitted: {sorted(ALLOWED_ACTION_VERBS)}"
            )

        locator_strategy_raw = row_values[field_map["locator_strategy"]]
        locator_strategy = str(locator_strategy_raw).strip() if locator_strategy_raw is not None else ""
        if locator_strategy not in ALLOWED_LOCATOR_STRATEGIES:
            result.add_error(
                f"[{ERR_PLAYWRIGHT_SCHEMA_INVALID}] Row {row_position}: "
                f"invalid locator_strategy '{locator_strategy}'. Permitted: {sorted(ALLOWED_LOCATOR_STRATEGIES)}"
            )

        locator_value_raw = row_values[field_map["locator_value"]]
        locator_value = str(locator_value_raw).strip() if locator_value_raw is not None else ""
        if action_verb in DOM_TARGETING_VERBS:
            if not locator_value:
                result.add_error(
                    f"[{ERR_PLAYWRIGHT_LOCATOR_NOT_FOUND}] Row {row_position}: "
                    f"action_verb '{action_verb}' targets DOM nodes but locator_value is empty"
                )
            if locator_strategy == "none" and action_verb != "wait_for":
                result.add_error(
                    f"[{ERR_PLAYWRIGHT_SCHEMA_INVALID}] Row {row_position}: "
                    f"action_verb '{action_verb}' targets DOM nodes but locator_strategy is 'none'"
                )

        timeout_raw = row_values[field_map["timeout_ms"]]
        if isinstance(timeout_raw, bool) or not isinstance(timeout_raw, int) or timeout_raw <= 0:
            result.add_error(
                f"[{ERR_PLAYWRIGHT_SCHEMA_INVALID}] Row {row_position}: "
                f"timeout_ms must be a positive integer (>0), got {timeout_raw!r}"
            )


def validate_playwright_action_list(
    input_data: Union[str, Path, Dict[str, Any]],
    is_file: bool = False,
) -> ValidationResult:
    """
    Read-only two-tier validator for BEJSON 105a Playwright action lists / recipes.

    Tier 1 (Playwright own checks): column presence, verb enum, locator strategy, locator value,
    positive timeout. Offsets resolved through bejson_core_get_field_map().
    Tier 2 (Core family): runs only if Tier 1 passed. validate_bejson() then
    bejson_core_verify_105_integrity().
    """
    result = ValidationResult()
    document = _load_document(input_data, is_file, result)
    if document is None:
        return result

    _playwright_semantic_checks(document, result)
    if not result.valid:
        return result

    core_result: ValidationResult = validate_bejson(document)
    if not core_result.valid:
        core_result.errors.insert(
            0,
            f"[{ERR_PLAYWRIGHT_SCHEMA_INVALID}] Core validator rejected document "
            f"({len(core_result.errors)} errors) after Playwright checks passed",
        )
        return core_result

    integrity_status = bejson_core_verify_105_integrity(document)
    if not integrity_status.get("ok", False):
        for integrity_error in integrity_status.get("errors", []):
            core_result.add_error(f"[{ERR_PLAYWRIGHT_SCHEMA_INVALID}] 105 Integrity failure: {integrity_error}")
    return core_result


# Canonical aliases
validate_playwright_barrier = validate_playwright_action_list
validate_playwright_playbook = validate_playwright_action_list

__all__ = [
    "ALLOWED_ACTION_VERBS",
    "ALLOWED_LOCATOR_STRATEGIES",
    "DOM_TARGETING_VERBS",
    "REQUIRED_PLAYBOOK_FIELDS",
    "validate_playwright_barrier",
    "validate_playwright_action_list",
    "validate_playwright_playbook",
    "validate_browser_barrier",
    "validate_browser_playbook",
]
