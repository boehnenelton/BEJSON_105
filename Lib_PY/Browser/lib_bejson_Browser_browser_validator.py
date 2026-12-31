"""
Library:        lib_bejson_Browser_browser_validator.py
Family:         Browser
Description:    Read-only two-tier structural and semantic validator for Browser Playbooks.
Version:        1.2.0
Date:           2026-12-27
Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:  2e9191d0-a6aa-4d90-97fb-226bb78a53a5
Release_Version: 350
License:        PolyForm-Noncommercial-1.0.0
Module Purpose: Read-only two-tier structural and semantic validator for Browser Playbooks.
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Format_Creator: Elton Boehnen
"""

from __future__ import annotations

import json
import logging
import os
import sys
from pathlib import Path
from typing import Any, Dict, Final, List, Set, Union

if sys.version_info < (3, 10):
    raise RuntimeError("Python 3.10+ is required.")

# Sibling family resolution for Core and Browser
_CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
for _family_name in ("Core", "Browser"):
    _family_path = os.path.normpath(os.path.join(_CURRENT_DIR, "..", _family_name))
    if os.path.isdir(_family_path) and _family_path not in sys.path:
        sys.path.insert(0, _family_path)

from lib_bejson_Core_bejson_core import (
    bejson_core_get_field_map,
    bejson_core_verify_105_integrity,
)
from lib_bejson_Core_bejson_validator import (
    ValidationResult,
    validate_bejson,
)
from lib_bejson_Browser_browser_errors import (
    ERR_BROWSER_LOCATOR_NOT_FOUND,
    ERR_BROWSER_SCHEMA_INVALID,
    ERR_BROWSER_UNKNOWN_VERB,
    ERROR_DESCRIPTIONS,
)

logger: logging.Logger = logging.getLogger("BrowserPlaybookValidator")

# Allowed action verbs enum
ALLOWED_ACTION_VERBS: Final[Set[str]] = {
    "goto",
    "click",
    "fill",
    "select",
    "press",
    "wait_for",
    "extract_text",
    "extract_attr",
    "screenshot",
    "eval_js",
    "aria_snapshot",
    "assert_visible",
    "assert_text",
    "scroll",
    "save_storage_state",
}

# Verbs that strictly target DOM nodes
DOM_TARGETING_VERBS: Final[Set[str]] = {
    "click",
    "fill",
    "select",
    "press",
    "wait_for",
    "extract_text",
    "extract_attr",
    "assert_visible",
    "assert_text",
}

# Allowed locator strategies
ALLOWED_LOCATOR_STRATEGIES: Final[Set[str]] = {
    "css",
    "role",
    "text",
    "testid",
    "xpath",
    "label",
    "placeholder",
    "none",
}

REQUIRED_PLAYBOOK_FIELDS: Final[List[str]] = [
    "step_index",
    "action_verb",
    "locator_strategy",
    "locator_value",
    "input_payload",
    "timeout_ms",
    "wait_after_ms",
    "save_var_key",
    "extracted_value",
    "artifact_path",
    "is_completed",
    "error_code",
]


def validate_playbook_rows(
    document: Dict[str, Any],
    field_map: Dict[str, int],
    result: ValidationResult,
    *,
    code_schema_invalid: int = ERR_BROWSER_SCHEMA_INVALID,
    code_unknown_verb: int = ERR_BROWSER_UNKNOWN_VERB,
    code_locator_not_found: int = ERR_BROWSER_LOCATOR_NOT_FOUND,
) -> None:
    """
    Single authoritative semantic row validator shared by Browser and Playwright families.
    Validates verbs, locator strategies, null-byte hygiene, scroll offsets, save_storage_state
    paths, assert_text payloads, positive timeouts, optional fallback_locators JSON, and
    optional is_optional booleans.
    """
    rows: List[List[Any]] = document.get("Values", [])
    if not isinstance(rows, list):
        result.add_error(f"[{code_schema_invalid}] Values must be a list")
        return

    for row_position, row_values in enumerate(rows):
        if not isinstance(row_values, list):
            result.add_error(f"[{code_schema_invalid}] Row {row_position}: row must be a list")
            continue

        # 1. Action verb validation
        action_verb_raw = row_values[field_map["action_verb"]]
        if not isinstance(action_verb_raw, str):
            result.add_error(
                f"[{code_schema_invalid}] Row {row_position}: "
                f"action_verb must be string, got {type(action_verb_raw).__name__}"
            )
            continue

        action_verb = action_verb_raw.strip()
        if action_verb not in ALLOWED_ACTION_VERBS:
            result.add_error(
                f"[{code_unknown_verb}] Row {row_position}: "
                f"unrecognized action_verb '{action_verb}'. Permitted: {sorted(ALLOWED_ACTION_VERBS)}"
            )

        # 2. Locator strategy validation
        locator_strategy_raw = row_values[field_map["locator_strategy"]]
        locator_strategy = str(locator_strategy_raw).strip() if locator_strategy_raw is not None else ""
        if locator_strategy not in ALLOWED_LOCATOR_STRATEGIES:
            result.add_error(
                f"[{code_schema_invalid}] Row {row_position}: "
                f"invalid locator_strategy '{locator_strategy}'. Permitted: {sorted(ALLOWED_LOCATOR_STRATEGIES)}"
            )

        # 3. DOM node targeting locator_value verification & control-char hygiene
        locator_value_raw = row_values[field_map["locator_value"]]
        locator_value = str(locator_value_raw).strip() if locator_value_raw is not None else ""
        input_payload_raw = row_values[field_map["input_payload"]]
        input_payload_str = str(input_payload_raw).strip() if input_payload_raw is not None else ""
        artifact_path_raw = row_values[field_map["artifact_path"]]
        artifact_path_str = str(artifact_path_raw).strip() if artifact_path_raw is not None else ""

        if "\x00" in locator_value or "\x00" in input_payload_str or "\x00" in artifact_path_str:
            result.add_error(
                f"[{code_schema_invalid}] Row {row_position}: "
                f"null byte detected in locator_value, input_payload, or artifact_path"
            )

        if action_verb == "scroll" and (locator_strategy == "none" or not locator_value):
            if input_payload_str:
                parts = input_payload_str.split(",")
                if len(parts) > 2:
                    result.add_error(
                        f"[{code_schema_invalid}] Row {row_position}: "
                        f"scroll input_payload must be '<dy>' or '<dx>,<dy>', got {input_payload_str!r}"
                    )
                else:
                    for part in parts:
                        p = part.strip()
                        if p:
                            try:
                                int(p)
                            except ValueError:
                                result.add_error(
                                    f"[{code_schema_invalid}] Row {row_position}: "
                                    f"scroll offset must be an integer, got {p!r}"
                                )

        if action_verb == "save_storage_state" and not (artifact_path_str or input_payload_str):
            result.add_error(
                f"[{code_schema_invalid}] Row {row_position}: "
                f"save_storage_state requires artifact_path or input_payload"
            )

        if action_verb == "assert_text" and not input_payload_str:
            result.add_error(
                f"[{code_schema_invalid}] Row {row_position}: "
                f"assert_text requires non-empty input_payload expected text"
            )

        if action_verb in DOM_TARGETING_VERBS:
            if not locator_value:
                result.add_error(
                    f"[{code_locator_not_found}] Row {row_position}: "
                    f"action_verb '{action_verb}' targets DOM nodes but locator_value is empty"
                )
            if locator_strategy == "none" and action_verb != "wait_for":
                result.add_error(
                    f"[{code_schema_invalid}] Row {row_position}: "
                    f"action_verb '{action_verb}' targets DOM nodes but locator_strategy is 'none'"
                )

        # 4. Timeout validation: positive integer
        timeout_raw = row_values[field_map["timeout_ms"]]
        if isinstance(timeout_raw, bool) or not isinstance(timeout_raw, int) or timeout_raw <= 0:
            result.add_error(
                f"[{code_schema_invalid}] Row {row_position}: "
                f"timeout_ms must be a positive integer (>0), got {timeout_raw!r}"
            )

        # 5. Optional fallback_locators column validation (JSON list of {strategy, value})
        if "fallback_locators" in field_map:
            fb_raw = row_values[field_map["fallback_locators"]]
            if fb_raw is not None and fb_raw != "":
                if not isinstance(fb_raw, str):
                    result.add_error(
                        f"[{code_schema_invalid}] Row {row_position}: "
                        f"fallback_locators must be a JSON string, got {type(fb_raw).__name__}"
                    )
                else:
                    try:
                        parsed_fb = json.loads(fb_raw)
                    except json.JSONDecodeError as fb_exc:
                        result.add_error(
                            f"[{code_schema_invalid}] Row {row_position}: "
                            f"fallback_locators is invalid JSON: {fb_exc}"
                        )
                        parsed_fb = None
                    if parsed_fb is not None:
                        if not isinstance(parsed_fb, list):
                            result.add_error(
                                f"[{code_schema_invalid}] Row {row_position}: "
                                f"fallback_locators JSON must be a list"
                            )
                        else:
                            for fb_idx, fb_entry in enumerate(parsed_fb):
                                if not isinstance(fb_entry, dict):
                                    result.add_error(
                                        f"[{code_schema_invalid}] Row {row_position}: "
                                        f"fallback_locators[{fb_idx}] must be an object"
                                    )
                                    continue
                                fb_strat = str(fb_entry.get("strategy") or "").strip().lower()
                                fb_val = str(fb_entry.get("value") or "").strip()
                                if fb_strat not in ALLOWED_LOCATOR_STRATEGIES or fb_strat == "none":
                                    result.add_error(
                                        f"[{code_schema_invalid}] Row {row_position}: "
                                        f"fallback_locators[{fb_idx}] invalid strategy '{fb_strat}'"
                                    )
                                if not fb_val:
                                    result.add_error(
                                        f"[{code_schema_invalid}] Row {row_position}: "
                                        f"fallback_locators[{fb_idx}] empty value"
                                    )

        # 6. Optional is_optional column validation
        if "is_optional" in field_map:
            opt_raw = row_values[field_map["is_optional"]]
            if not isinstance(opt_raw, bool):
                result.add_error(
                    f"[{code_schema_invalid}] Row {row_position}: "
                    f"is_optional must be a boolean, got {type(opt_raw).__name__}"
                )


def validate_browser_playbook(
    input_data: Union[str, Path, Dict[str, Any]],
    is_file: bool = False
) -> ValidationResult:
    """
    Read-only Two-Tier Barrier of Entry validator for BEJSON 105a Browser Playbooks.
    Never mutates files or documents on disk.
    """
    core_result: ValidationResult = validate_bejson(input_data, is_file=is_file)
    if not core_result.valid:
        core_result.errors.insert(
            0,
            f"[{ERR_BROWSER_SCHEMA_INVALID}] {ERROR_DESCRIPTIONS[ERR_BROWSER_SCHEMA_INVALID]}: "
            f"Core validator rejected document ({len(core_result.errors)} errors)"
        )
        return core_result

    document: Dict[str, Any]
    if is_file or (isinstance(input_data, (str, Path)) and os.path.isfile(str(input_data))):
        try:
            with open(str(input_data), "r", encoding="utf-8") as file_handle:
                document = json.load(file_handle)
        except Exception as read_exception:
            core_result.add_error(
                f"[{ERR_BROWSER_SCHEMA_INVALID}] Failed to read playbook file: {read_exception}"
            )
            return core_result
    elif isinstance(input_data, dict):
        document = input_data
    elif isinstance(input_data, str):
        try:
            document = json.loads(input_data)
        except Exception as parse_exception:
            core_result.add_error(
                f"[{ERR_BROWSER_SCHEMA_INVALID}] Failed to parse playbook JSON string: {parse_exception}"
            )
            return core_result
    else:
        core_result.add_error(
            f"[{ERR_BROWSER_SCHEMA_INVALID}] Unsupported input_data type: {type(input_data)}"
        )
        return core_result

    integrity_status = bejson_core_verify_105_integrity(document)
    if not integrity_status.get("ok", False):
        for err_msg in integrity_status.get("errors", []):
            core_result.add_error(
                f"[{ERR_BROWSER_SCHEMA_INVALID}] 105 Integrity failure: {err_msg}"
            )
        return core_result

    try:
        field_map = bejson_core_get_field_map(document)
    except Exception as map_exception:
        core_result.add_error(
            f"[{ERR_BROWSER_SCHEMA_INVALID}] Failed to build field map: {map_exception}"
        )
        return core_result

    for expected_column in REQUIRED_PLAYBOOK_FIELDS:
        if expected_column not in field_map:
            core_result.add_error(
                f"[{ERR_BROWSER_SCHEMA_INVALID}] Missing mandatory column '{expected_column}' in playbook schema"
            )

    if not core_result.valid:
        return core_result

    validate_playbook_rows(document, field_map, core_result)
    return core_result


# Canonical aliases matching two-tier barrier naming convention
validate_browser_barrier = validate_browser_playbook
validate_playwright_barrier = validate_browser_playbook
validate_playwright_action_list = validate_browser_playbook
validate_playwright_playbook = validate_browser_playbook
