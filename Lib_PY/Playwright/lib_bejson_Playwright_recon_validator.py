"""
Library:        lib_bejson_Playwright_recon_validator.py
Family:         Playwright
Description:    Read-only Two-Tier Validator and validated writer for BEJSON 105SF Site Recon Blueprints.
Version:        1.1.0
Date:           2026-12-12
Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:  8b0f3d52-9c4e-4a23-8f6b-202612120002
Release_Version: 350
Domains:        [global, libraries_105, data_bejson, python]
License:        PolyForm-Noncommercial-1.0.0
Module Purpose: Read-only Two-Tier Validator and validated writer for BEJSON 105SF Site Recon Blueprints.
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Format_Creator: Elton Boehnen
"""

from __future__ import annotations

VERSION = "1.1.0"

import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Union

_CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
_CORE_DIR = os.path.normpath(os.path.join(_CURRENT_DIR, "..", "Core"))
if os.path.isdir(_CORE_DIR) and _CORE_DIR not in sys.path:
    sys.path.insert(0, _CORE_DIR)

from lib_bejson_Core_bejson_validator import ValidationResult
from lib_bejson_Core_bejson_core import (
    sf_core_atomic_write,
    sf_core_get_field_map,
    validate_sf_document,
)
from lib_bejson_Playwright_playwright_errors import (
    ERR_PLAYWRIGHT_IO_FAILURE,
    ERR_PLAYWRIGHT_SCHEMA_INVALID,
    PlaywrightLibraryError,
)
from lib_bejson_Playwright_recon_schemas import (
    RECON_BROWSER_ENGINES,
    RECON_ENTITIES,
    RECON_GUARD_SIGNAL_TYPES,
    RECON_LOCATOR_STRATEGIES,
)


def _load_recon_doc(
    input_data: Union[str, Path, Dict[str, Any]],
    is_file: bool,
    result: ValidationResult,
) -> Union[Dict[str, Any], None]:
    if isinstance(input_data, dict):
        return input_data
    if is_file or (isinstance(input_data, (str, Path)) and os.path.isfile(str(input_data))):
        try:
            with open(str(input_data), "r", encoding="utf-8") as fh:
                loaded = json.load(fh)
        except Exception as exc:
            result.add_error(f"[{ERR_PLAYWRIGHT_SCHEMA_INVALID}] Failed to read recon blueprint file: {exc}")
            return None
    elif isinstance(input_data, str):
        try:
            loaded = json.loads(input_data)
        except Exception as exc:
            result.add_error(f"[{ERR_PLAYWRIGHT_SCHEMA_INVALID}] Failed to parse recon blueprint JSON: {exc}")
            return None
    else:
        result.add_error(f"[{ERR_PLAYWRIGHT_SCHEMA_INVALID}] Unsupported recon blueprint type: {type(input_data)}")
        return None

    if not isinstance(loaded, dict):
        result.add_error(f"[{ERR_PLAYWRIGHT_SCHEMA_INVALID}] Recon blueprint root must be an object")
        return None
    return loaded


def _recon_semantic_checks(doc: Dict[str, Any], result: ValidationResult) -> None:
    """Tier 1: Playwright Recon domain checks using Core SF O(1) field maps."""
    records_type = doc.get("Records_Type")
    if not isinstance(records_type, list):
        result.add_error(f"[{ERR_PLAYWRIGHT_SCHEMA_INVALID}] Records_Type must be a list")
        return

    missing_entities = RECON_ENTITIES - set(records_type)
    if missing_entities:
        result.add_error(
            f"[{ERR_PLAYWRIGHT_SCHEMA_INVALID}] Missing recon entities: {sorted(missing_entities)}"
        )
        return

    try:
        fmaps = sf_core_get_field_map(doc)
    except Exception as exc:
        result.add_error(f"[{ERR_PLAYWRIGHT_SCHEMA_INVALID}] Failed to build SF field map: {exc}")
        return

    by_entity = fmaps.get("by_entity", {})

    # SiteProfile checks
    sp_map = by_entity.get("SiteProfile", {}).get("by_name_row", {})
    for idx, row in enumerate(doc.get("Values_SiteProfile", [])):
        engine = row[sp_map["browser_engine"]] if "browser_engine" in sp_map and len(row) > sp_map["browser_engine"] else ""
        if engine not in RECON_BROWSER_ENGINES:
            result.add_error(
                f"[{ERR_PLAYWRIGHT_SCHEMA_INVALID}] SiteProfile[{idx}]: invalid browser_engine '{engine}'"
            )

    # PageRoute checks
    pr_map = by_entity.get("PageRoute", {}).get("by_name_row", {})
    for idx, row in enumerate(doc.get("Values_PageRoute", [])):
        url_val = row[pr_map["url"]] if "url" in pr_map and len(row) > pr_map["url"] else ""
        if not isinstance(url_val, str) or not url_val.strip():
            result.add_error(f"[{ERR_PLAYWRIGHT_SCHEMA_INVALID}] PageRoute[{idx}]: url cannot be empty")
        status_val = row[pr_map["http_status"]] if "http_status" in pr_map and len(row) > pr_map["http_status"] else -1
        if isinstance(status_val, bool) or not isinstance(status_val, int) or status_val < 0:
            result.add_error(f"[{ERR_PLAYWRIGHT_SCHEMA_INVALID}] PageRoute[{idx}]: http_status must be >= 0")

    # ElementLocator checks
    el_map = by_entity.get("ElementLocator", {}).get("by_name_row", {})
    for idx, row in enumerate(doc.get("Values_ElementLocator", [])):
        strat = row[el_map["locator_strategy"]] if "locator_strategy" in el_map and len(row) > el_map["locator_strategy"] else ""
        fb_strat = row[el_map["fallback_strategy"]] if "fallback_strategy" in el_map and len(row) > el_map["fallback_strategy"] else ""
        loc_val = row[el_map["locator_value"]] if "locator_value" in el_map and len(row) > el_map["locator_value"] else ""
        if strat not in RECON_LOCATOR_STRATEGIES:
            result.add_error(
                f"[{ERR_PLAYWRIGHT_SCHEMA_INVALID}] ElementLocator[{idx}]: invalid locator_strategy '{strat}'"
            )
        if fb_strat not in RECON_LOCATOR_STRATEGIES:
            result.add_error(
                f"[{ERR_PLAYWRIGHT_SCHEMA_INVALID}] ElementLocator[{idx}]: invalid fallback_strategy '{fb_strat}'"
            )
        if strat != "none" and (not isinstance(loc_val, str) or not loc_val.strip()):
            result.add_error(
                f"[{ERR_PLAYWRIGHT_SCHEMA_INVALID}] ElementLocator[{idx}]: locator_value empty for strategy '{strat}'"
            )
        if "match_count" in el_map and len(row) > el_map["match_count"]:
            mc_val = row[el_map["match_count"]]
            if isinstance(mc_val, bool) or not isinstance(mc_val, int) or mc_val < 0:
                result.add_error(
                    f"[{ERR_PLAYWRIGHT_SCHEMA_INVALID}] ElementLocator[{idx}]: match_count must be integer >= 0"
                )

    # GuardSignal checks
    gs_map = by_entity.get("GuardSignal", {}).get("by_name_row", {})
    for idx, row in enumerate(doc.get("Values_GuardSignal", [])):
        sig_type = row[gs_map["signal_type"]] if "signal_type" in gs_map and len(row) > gs_map["signal_type"] else ""
        if sig_type not in RECON_GUARD_SIGNAL_TYPES:
            result.add_error(
                f"[{ERR_PLAYWRIGHT_SCHEMA_INVALID}] GuardSignal[{idx}]: invalid signal_type '{sig_type}'"
            )


def validate_recon_blueprint(
    input_data: Union[str, Path, Dict[str, Any]],
    is_file: bool = False,
) -> ValidationResult:
    """
    Two-tier validator for BEJSON 105SF Site Recon Blueprints.
    Tier 1: Recon semantic & enum checks.
    Tier 2: Core 105SF structural + strict FK integrity validation.
    """
    result = ValidationResult()
    doc = _load_recon_doc(input_data, is_file, result)
    if doc is None:
        return result

    _recon_semantic_checks(doc, result)
    if not result.valid:
        return result

    sf_res = validate_sf_document(doc, strict_fk=True)
    if not sf_res.valid:
        for err in sf_res.errors:
            result.add_error(f"[{ERR_PLAYWRIGHT_SCHEMA_INVALID}] Core 105SF validation: {err}")
    return result


def recon_write_validated(
    output_path: Union[str, Path],
    document: Dict[str, Any],
) -> Path:
    """Validate, atomically write, and re-validate a BEJSON 105SF Site Recon Blueprint."""
    pre = validate_recon_blueprint(document)
    if not pre.valid:
        raise PlaywrightLibraryError(
            ERR_PLAYWRIGHT_SCHEMA_INVALID,
            "Recon blueprint failed pre-write validation: " + "; ".join(pre.errors),
        )

    target = Path(output_path).expanduser().resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        sf_core_atomic_write(target, document, validate=True)
    except Exception as exc:
        raise PlaywrightLibraryError(
            ERR_PLAYWRIGHT_IO_FAILURE,
            f"Failed to write recon blueprint to {target}: {exc}",
        ) from exc

    post = validate_recon_blueprint(target, is_file=True)
    if not post.valid:
        raise PlaywrightLibraryError(
            ERR_PLAYWRIGHT_SCHEMA_INVALID,
            "Recon blueprint failed post-write verification: " + "; ".join(post.errors),
        )
    return target


__all__ = [
    "validate_recon_blueprint",
    "recon_write_validated",
]
