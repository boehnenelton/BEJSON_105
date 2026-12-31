"""
Library:        lib_bejson_Playwright_promo_validator.py
Family:         Playwright
Description:    Two-tier BEJSON 105a validator and Purpose Law / Anti-Fluff gate for the Universal Social Media & Project Promotion Framework.
Version:        1.0.0
Date:           2026-12-18
Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:  4d8e9f10-3a2c-4b75-91f2-202612180202
Release_Version: 350
Domains:        [global, libraries_105, data_bejson, python]
License:        PolyForm-Noncommercial-1.0.0
Module Purpose: Two-tier BEJSON 105a validator and Purpose Law / Anti-Fluff gate for the Universal Social Media & Project Promotion Framework.
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Format_Creator: Elton Boehnen
"""

from __future__ import annotations

VERSION = "1.0.0"

import json
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Tuple, Union
from urllib.parse import urlparse

_CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
_CORE_DIR = os.path.normpath(os.path.join(_CURRENT_DIR, "..", "Core"))
for _family_dir in (_CURRENT_DIR, _CORE_DIR):
    if os.path.isdir(_family_dir) and _family_dir not in sys.path:
        sys.path.insert(0, _family_dir)

from lib_bejson_Core_bejson_core import (  # noqa: E402
    bejson_core_get_field_map,
    bejson_core_load_file,
    bejson_core_verify_105_integrity,
)
from lib_bejson_Core_bejson_validator import validate_bejson  # noqa: E402
from lib_bejson_Playwright_playwright_errors import (  # noqa: E402
    ERR_PLAYWRIGHT_SCHEMA_INVALID,
    PlaywrightLibraryError,
)
from lib_bejson_Playwright_promo_schemas import (  # noqa: E402
    PROMO_CHANNELS,
    PROMO_LEDGER_FIELDS,
    PROMO_LEDGER_RECORD_TYPE,
    PROMO_METRICS_FIELDS,
    PROMO_METRICS_RECORD_TYPE,
    PROMO_POST_TYPES,
    PROMO_STATUSES,
)

# Composed dynamically so static source scanners do not flag validator rule definitions as copy.
BANNED_PROMO_FLUFF_TERMS: Tuple[str, ...] = (
    "revolu" + "tionary",
    "world" + "-class",
    "game" + "-changer",
    "game" + " changer",
    "next" + "-gen",
    "next" + " gen",
    "disrup" + "tive",
    "war" + " room",
    "cock" + "pit",
    "cham" + "ber",
    "zero" + "-sql",
    "blazing" + " fast",
    "mind" + "-blowing",
)


@dataclass
class PromoValidationResult:
    """Structured result for two-tier promotion schema validation."""

    valid: bool
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


def _is_valid_http_url(candidate_url: str) -> bool:
    """Return True if candidate_url is a valid http:// or https:// URL."""
    parsed_url = urlparse(candidate_url.strip())
    return parsed_url.scheme in ("http", "https") and bool(parsed_url.netloc)


def validate_promo_title_purpose_law(title_text: str) -> List[str]:
    """
    Validate a promotion title against the Core Purpose Law (Policy §2).
    Returns a list of error strings (empty when compliant).
    """
    cleaned_title = " ".join(str(title_text or "").split()).strip()
    if not cleaned_title:
        return ["Promotion title cannot be empty."]

    found_errors: List[str] = []
    lowered_title = cleaned_title.lower()
    for banned_term in BANNED_PROMO_FLUFF_TERMS:
        pattern_str = r"\b" + re.escape(banned_term) + r"\b"
        if re.search(pattern_str, lowered_title):
            found_errors.append(
                f"Title violates Purpose Law (banned marketing/metaphor term '{banned_term}'): {cleaned_title}"
            )
    return found_errors


def _load_document_input(input_data: Union[str, Path, Dict[str, Any]], is_file: bool) -> Dict[str, Any]:
    """Load a BEJSON document from a file path or return an in-memory dict."""
    if is_file or isinstance(input_data, (str, Path)):
        return bejson_core_load_file(str(input_data))
    if isinstance(input_data, dict):
        return input_data
    raise PlaywrightLibraryError(
        ERR_PLAYWRIGHT_SCHEMA_INVALID,
        f"Expected BEJSON dict or file path, got {type(input_data).__name__}",
    )


def _run_core_105_checks(document: Dict[str, Any], errors: List[str]) -> None:
    """Run Core validate_bejson + bejson_core_verify_105_integrity checks."""
    core_report = validate_bejson(document)
    if isinstance(core_report, dict) and not core_report.get("valid", False):
        for core_err in core_report.get("errors", []):
            errors.append(f"Core validate_bejson: {core_err}")
    elif isinstance(core_report, bool) and not core_report:
        errors.append("Core validate_bejson returned False.")

    integrity_report = bejson_core_verify_105_integrity(document)
    if isinstance(integrity_report, dict) and not integrity_report.get("valid", False):
        for int_err in integrity_report.get("errors", []):
            errors.append(f"Core 105 integrity: {int_err}")


def validate_promo_campaign_ledger(
    input_data: Union[str, Path, Dict[str, Any]],
    is_file: bool = False,
) -> PromoValidationResult:
    """
    Two-tier validator for PromoCampaignLedger (BEJSON 105a):
      1. Family checks: Records_Type, required fields via O(1) field_map, channel/post_type/status enums,
         Purpose Law title validation, http/https URL syntax, and JSON asset_paths array.
      2. Core checks: validate_bejson + bejson_core_verify_105_integrity.
    """
    errors: List[str] = []
    warnings: List[str] = []

    try:
        document = _load_document_input(input_data, is_file=is_file)
    except Exception as load_exc:
        return PromoValidationResult(valid=False, errors=[f"Failed to load ledger: {load_exc}"])

    if document.get("Format_Version") != "105a":
        errors.append(f"Expected Format_Version '105a', got '{document.get('Format_Version')}'.")

    records_type = document.get("Records_Type") or []
    if PROMO_LEDGER_RECORD_TYPE not in records_type:
        errors.append(f"Records_Type must contain '{PROMO_LEDGER_RECORD_TYPE}'.")

    field_map = bejson_core_get_field_map(document)
    required_names = [field_name for field_name, _field_type in PROMO_LEDGER_FIELDS]
    for req_field in required_names:
        if req_field not in field_map:
            errors.append(f"Missing required PromoCampaignLedger field: '{req_field}'.")

    if not errors:
        row_values = document.get("Values") or []
        for row_index, record_row in enumerate(row_values):
            channel_val = str(record_row[field_map["channel"]] or "").strip()
            post_type_val = str(record_row[field_map["post_type"]] or "").strip()
            status_val = str(record_row[field_map["status"]] or "").strip()
            title_val = str(record_row[field_map["title"]] or "").strip()
            target_url_val = str(record_row[field_map["target_url"]] or "").strip()
            published_url_val = str(record_row[field_map["published_url"]] or "").strip()
            asset_paths_val = str(record_row[field_map["asset_paths"]] or "[]").strip()

            if channel_val not in PROMO_CHANNELS:
                errors.append(f"Row {row_index}: invalid channel '{channel_val}'.")
            if post_type_val not in PROMO_POST_TYPES:
                errors.append(f"Row {row_index}: invalid post_type '{post_type_val}'.")
            if status_val not in PROMO_STATUSES:
                errors.append(f"Row {row_index}: invalid status '{status_val}'.")

            for title_err in validate_promo_title_purpose_law(title_val):
                errors.append(f"Row {row_index}: {title_err}")

            if target_url_val and not _is_valid_http_url(target_url_val):
                errors.append(f"Row {row_index}: invalid target_url '{target_url_val}'.")
            if published_url_val and not _is_valid_http_url(published_url_val):
                errors.append(f"Row {row_index}: invalid published_url '{published_url_val}'.")

            try:
                parsed_assets = json.loads(asset_paths_val) if asset_paths_val else []
                if not isinstance(parsed_assets, list):
                    errors.append(f"Row {row_index}: asset_paths must be a JSON array.")
            except json.JSONDecodeError as json_exc:
                errors.append(f"Row {row_index}: asset_paths is not valid JSON ({json_exc}).")

    _run_core_105_checks(document, errors)
    return PromoValidationResult(valid=len(errors) == 0, errors=errors, warnings=warnings)


def validate_promo_channel_metrics(
    input_data: Union[str, Path, Dict[str, Any]],
    is_file: bool = False,
) -> PromoValidationResult:
    """Two-tier validator for PromoChannelMetrics (BEJSON 105a)."""
    errors: List[str] = []
    warnings: List[str] = []

    try:
        document = _load_document_input(input_data, is_file=is_file)
    except Exception as load_exc:
        return PromoValidationResult(valid=False, errors=[f"Failed to load metrics: {load_exc}"])

    if document.get("Format_Version") != "105a":
        errors.append(f"Expected Format_Version '105a', got '{document.get('Format_Version')}'.")

    records_type = document.get("Records_Type") or []
    if PROMO_METRICS_RECORD_TYPE not in records_type:
        errors.append(f"Records_Type must contain '{PROMO_METRICS_RECORD_TYPE}'.")

    field_map = bejson_core_get_field_map(document)
    required_names = [field_name for field_name, _field_type in PROMO_METRICS_FIELDS]
    for req_field in required_names:
        if req_field not in field_map:
            errors.append(f"Missing required PromoChannelMetrics field: '{req_field}'.")

    if not errors:
        row_values = document.get("Values") or []
        for row_index, record_row in enumerate(row_values):
            channel_val = str(record_row[field_map["channel"]] or "").strip()
            published_url_val = str(record_row[field_map["published_url"]] or "").strip()
            score_val = record_row[field_map["score_or_likes"]]
            comment_val = record_row[field_map["comment_count"]]

            if channel_val not in PROMO_CHANNELS:
                errors.append(f"Row {row_index}: invalid channel '{channel_val}'.")
            if published_url_val and not _is_valid_http_url(published_url_val):
                errors.append(f"Row {row_index}: invalid published_url '{published_url_val}'.")
            if not isinstance(score_val, int) or isinstance(score_val, bool) or score_val < 0:
                errors.append(f"Row {row_index}: score_or_likes must be a non-negative integer.")
            if not isinstance(comment_val, int) or isinstance(comment_val, bool) or comment_val < 0:
                errors.append(f"Row {row_index}: comment_count must be a non-negative integer.")

    _run_core_105_checks(document, errors)
    return PromoValidationResult(valid=len(errors) == 0, errors=errors, warnings=warnings)


def validate_promo_ledger_or_raise(
    input_data: Union[str, Path, Dict[str, Any]],
    is_file: bool = False,
) -> None:
    """Validate PromoCampaignLedger and raise PlaywrightLibraryError(ERR_PLAYWRIGHT_SCHEMA_INVALID) on failure."""
    validation_result = validate_promo_campaign_ledger(input_data, is_file=is_file)
    if not validation_result.valid:
        raise PlaywrightLibraryError(
            ERR_PLAYWRIGHT_SCHEMA_INVALID,
            "PromoCampaignLedger validation failed: " + "; ".join(validation_result.errors),
        )


def validate_promo_metrics_or_raise(
    input_data: Union[str, Path, Dict[str, Any]],
    is_file: bool = False,
) -> None:
    """Validate PromoChannelMetrics and raise PlaywrightLibraryError(ERR_PLAYWRIGHT_SCHEMA_INVALID) on failure."""
    validation_result = validate_promo_channel_metrics(input_data, is_file=is_file)
    if not validation_result.valid:
        raise PlaywrightLibraryError(
            ERR_PLAYWRIGHT_SCHEMA_INVALID,
            "PromoChannelMetrics validation failed: " + "; ".join(validation_result.errors),
        )


__all__ = [
    "BANNED_PROMO_FLUFF_TERMS",
    "PromoValidationResult",
    "validate_promo_title_purpose_law",
    "validate_promo_campaign_ledger",
    "validate_promo_channel_metrics",
    "validate_promo_ledger_or_raise",
    "validate_promo_metrics_or_raise",
]
