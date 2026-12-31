"""
Library:        lib_bejson_Playwright_playwright_recipes.py
Family:         Playwright
Description:    Import, export, and execute BEJSON 105a Playwright automation recipe schemas.
Version:        1.3.2
Date:           2026-12-16
Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:  d4e5f6a1-7b8c-4d90-a123-202612160001
Release_Version: 350
License:        PolyForm-Noncommercial-1.0.0
Module Purpose: Import, export, and execute BEJSON 105a Playwright automation recipe schemas.
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Format_Creator: Elton Boehnen
"""

from __future__ import annotations

import json
import logging
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union
from urllib.parse import urlparse

_CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
_CORE_DIR = os.path.normpath(os.path.join(_CURRENT_DIR, "..", "Core"))
for _dir in (_CURRENT_DIR, _CORE_DIR):
    if os.path.isdir(_dir) and _dir not in sys.path:
        sys.path.insert(0, _dir)

from lib_bejson_Core_bejson_core import (
    bejson_core_get_field_map,
    sf_core_get_records,
    sf_core_load_file,
)
from lib_bejson_Playwright_playwright_core import (
    PlaywrightScript,
    playwright_core_validate_or_raise,
    playwright_core_write_validated,
    run_playwright_action_list,
    run_playwright_action_list_async,
)
from lib_bejson_Playwright_playwright_errors import (
    ERR_PLAYWRIGHT_IO_FAILURE,
    ERR_PLAYWRIGHT_SCHEMA_INVALID,
    PlaywrightLibraryError,
)
from lib_bejson_Browser_browser_core import (
    _parse_fallback_locators,
    validate_navigation_url_ssrf,
)
from lib_bejson_Playwright_playwright_validator import (
    ALLOWED_LOCATOR_STRATEGIES,
    validate_playwright_action_list,
)

logger = logging.getLogger("bejson.playwright.recipes")

SELECTOR_PRIORITY_ORDER: Tuple[str, ...] = (
    "testid",
    "label",
    "role",
    "placeholder",
    "text",
    "css",
    "xpath",
)

_VAR_TOKEN_RE = re.compile(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}")


def _extract_recipe_doc(recipe_source: Any) -> Dict[str, Any]:
    """Normalize a PlaywrightActionList/PlaywrightScript builder or dict into a BEJSON 105a dict."""
    if isinstance(recipe_source, dict):
        return recipe_source
    for attr in ("build", "to_dict", "doc"):
        if hasattr(recipe_source, attr):
            candidate = getattr(recipe_source, attr)
            result = candidate() if callable(candidate) else candidate
            if isinstance(result, dict):
                return result
    raise PlaywrightLibraryError(
        ERR_PLAYWRIGHT_SCHEMA_INVALID,
        f"Unsupported recipe source type: {type(recipe_source).__name__}",
    )


def _validate_recipe_or_raise(recipe_doc: Dict[str, Any]) -> None:
    """Validate via the Playwright core: Playwright checks first, Core validator only if they pass."""
    playwright_core_validate_or_raise(recipe_doc)


def export_playwright_recipe_json(
    recipe_source: Any,
    validate: bool = True,
    indent: int = 2,
) -> str:
    """Validate and serialize a Playwright automation recipe to a BEJSON 105a JSON string."""
    recipe_doc = _extract_recipe_doc(recipe_source)
    if validate:
        _validate_recipe_or_raise(recipe_doc)
    return json.dumps(recipe_doc, indent=indent, ensure_ascii=False)


def import_playwright_recipe_json(
    recipe_json_text: str,
    validate: bool = True,
) -> Dict[str, Any]:
    """Parse and validate a BEJSON 105a Playwright automation recipe from a JSON string."""
    try:
        recipe_doc = json.loads(recipe_json_text)
    except json.JSONDecodeError as exc:
        raise PlaywrightLibraryError(
            ERR_PLAYWRIGHT_SCHEMA_INVALID,
            f"Malformed recipe JSON: {exc}",
        ) from exc

    if not isinstance(recipe_doc, dict):
        raise PlaywrightLibraryError(
            ERR_PLAYWRIGHT_SCHEMA_INVALID,
            "Recipe JSON root must be a BEJSON object.",
        )

    if validate:
        _validate_recipe_or_raise(recipe_doc)
    return recipe_doc


def export_playwright_recipe(
    recipe_source: Any,
    output_path: Union[str, Path],
    lock_timeout_seconds: float = 10.0,
) -> Path:
    """Export a Playwright recipe through the Playwright core writer: validate, Core atomic write, re-validate."""
    recipe_doc = _extract_recipe_doc(recipe_source)
    target_path = playwright_core_write_validated(
        output_path, recipe_doc, lock_timeout_seconds=lock_timeout_seconds
    )
    logger.info("Exported Playwright recipe schema to %s", target_path)
    return target_path


def import_playwright_recipe(
    recipe_path: Union[str, Path],
    validate: bool = True,
) -> Dict[str, Any]:
    """Load and validate a BEJSON 105a Playwright automation recipe file from disk."""
    source_path = Path(recipe_path).expanduser().resolve()
    if not source_path.is_file():
        raise PlaywrightLibraryError(
            ERR_PLAYWRIGHT_IO_FAILURE,
            f"Playwright recipe file not found: {source_path}",
        )

    try:
        raw_text = source_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise PlaywrightLibraryError(
            ERR_PLAYWRIGHT_IO_FAILURE,
            f"Failed to read Playwright recipe {source_path}: {exc}",
        ) from exc

    recipe_doc = import_playwright_recipe_json(raw_text, validate=validate)
    logger.info("Imported Playwright recipe schema from %s", source_path)
    return recipe_doc


def extract_required_recipe_vars(recipe_source: Any) -> List[str]:
    """
    Scan a BEJSON 105a Playwright recipe for {{var_name}} placeholders that are NOT
    already populated by an earlier step's save_var_key.
    Returns a sorted list of unique required variable names.
    """
    recipe_doc = _extract_recipe_doc(recipe_source)
    field_map = bejson_core_get_field_map(recipe_doc)
    step_col = field_map.get("step_index")
    rows = list(recipe_doc.get("Values", []))
    if step_col is not None:
        rows.sort(key=lambda r: r[step_col])

    produced_vars = set()
    required_vars = set()
    scan_cols = [
        field_map[c]
        for c in ("locator_value", "input_payload", "artifact_path", "fallback_locators")
        if c in field_map
    ]
    save_col = field_map.get("save_var_key")

    for row in rows:
        for col_idx in scan_cols:
            cell = row[col_idx]
            if isinstance(cell, str) and "{{" in cell:
                for match in _VAR_TOKEN_RE.findall(cell):
                    if match not in produced_vars:
                        required_vars.add(match)
        if save_col is not None:
            saved = str(row[save_col] or "").strip()
            if saved:
                produced_vars.add(saved)

    return sorted(required_vars)


def validate_recipe_vars(
    recipe_source: Any,
    vars_override: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Compare required {{var_name}} placeholders in a recipe against vars_override.
    """
    required = extract_required_recipe_vars(recipe_source)
    provided = sorted(
        str(k) for k, v in (vars_override or {}).items() if v is not None
    )
    provided_set = set(provided)
    missing = [name for name in required if name not in provided_set]
    return {
        "valid": len(missing) == 0,
        "required_vars": required,
        "provided_vars": provided,
        "missing_vars": missing,
    }


def dry_run_playwright_recipe(
    recipe_source: Any,
    vars_override: Optional[Dict[str, Any]] = None,
    allow_private_ips: bool = False,
    allow_eval_js: bool = False,
) -> Dict[str, Any]:
    """
    Execute a zero-side-effect pre-flight dry run of a BEJSON 105a Playwright recipe
    without launching a browser or writing to disk.
    Checks schema validity, required template variables, SSRF navigation policy,
    eval_js policy, and reports per-step locator/fallback metadata.
    """
    recipe_doc = _extract_recipe_doc(recipe_source)
    validation = validate_playwright_action_list(recipe_doc, is_file=False)
    errors: List[str] = list(validation.errors)
    warnings: List[str] = []

    var_check = validate_recipe_vars(recipe_doc, vars_override=vars_override)
    if not var_check["valid"]:
        warnings.append(
            f"Missing required recipe variables: {', '.join(var_check['missing_vars'])}"
        )

    steps_report: List[Dict[str, Any]] = []
    if validation.valid:
        field_map = bejson_core_get_field_map(recipe_doc)
        step_col = field_map["step_index"]
        rows = sorted(recipe_doc.get("Values", []), key=lambda r: r[step_col])
        vars_dict = dict(vars_override or {})

        for row in rows:
            step_idx = row[step_col]
            verb = str(row[field_map["action_verb"]]).strip()
            strat = str(row[field_map["locator_strategy"]]).strip()
            loc_val = str(row[field_map["locator_value"]]).strip()
            payload = str(row[field_map["input_payload"]]).strip()
            fb_raw = row[field_map["fallback_locators"]] if "fallback_locators" in field_map else ""
            fallbacks = _parse_fallback_locators(fb_raw)
            is_opt = bool(row[field_map["is_optional"]]) if "is_optional" in field_map else False

            step_errors: List[str] = []
            if verb == "goto":
                target_url = _VAR_TOKEN_RE.sub(
                    lambda m: str(vars_dict.get(m.group(1), m.group(0))),
                    loc_val or payload,
                )
                if "{{" not in target_url:
                    try:
                        validate_navigation_url_ssrf(target_url, allow_private_ips=allow_private_ips)
                    except Exception as ssrf_exc:
                        msg = f"Step {step_idx} (goto): {ssrf_exc}"
                        step_errors.append(msg)
                        errors.append(msg)
            elif verb == "eval_js" and not allow_eval_js:
                msg = f"Step {step_idx} (eval_js): blocked by policy (allow_eval_js=False)"
                step_errors.append(msg)
                errors.append(msg)

            steps_report.append(
                {
                    "step_index": step_idx,
                    "action_verb": verb,
                    "locator_strategy": strat,
                    "locator_value": loc_val,
                    "fallback_count": len(fallbacks),
                    "fallback_locators": fallbacks,
                    "is_optional": is_opt,
                    "errors": step_errors,
                }
            )

    return {
        "valid": len(errors) == 0 and var_check["valid"],
        "schema_valid": validation.valid,
        "vars_valid": var_check["valid"],
        "required_vars": var_check["required_vars"],
        "missing_vars": var_check["missing_vars"],
        "errors": errors,
        "warnings": warnings,
        "steps": steps_report,
    }


def run_playwright_recipe(
    recipe_path: Union[str, Path],
    validate: bool = True,
    auto_attach_monitor: bool = False,
    allow_private_ips: bool = False,
    allow_eval_js: bool = False,
    **runner_kwargs: Any,
) -> Any:
    """Import, validate, and synchronously execute a BEJSON 105a Playwright recipe schema."""
    recipe_doc = import_playwright_recipe(recipe_path, validate=validate)
    return run_playwright_action_list(
        recipe_path,
        auto_attach_monitor=auto_attach_monitor,
        allow_private_ips=allow_private_ips,
        allow_eval_js=allow_eval_js,
        preloaded_document=recipe_doc if validate else None,
        **runner_kwargs,
    )


async def run_playwright_recipe_async(
    recipe_path: Union[str, Path],
    validate: bool = True,
    auto_attach_monitor: bool = False,
    allow_private_ips: bool = False,
    allow_eval_js: bool = False,
    **runner_kwargs: Any,
) -> Any:
    """Import, validate, and asynchronously execute a BEJSON 105a Playwright recipe schema."""
    recipe_doc = import_playwright_recipe(recipe_path, validate=validate)
    return await run_playwright_action_list_async(
        recipe_path,
        auto_attach_monitor=auto_attach_monitor,
        allow_private_ips=allow_private_ips,
        allow_eval_js=allow_eval_js,
        preloaded_document=recipe_doc if validate else None,
        **runner_kwargs,
    )


def _priority_rank_for_strategy(strategy_name: str) -> int:
    """Return sort rank for a locator strategy (lower is higher priority)."""
    normalized_strategy = str(strategy_name or "").strip().lower()
    if normalized_strategy in SELECTOR_PRIORITY_ORDER:
        return SELECTOR_PRIORITY_ORDER.index(normalized_strategy)
    return len(SELECTOR_PRIORITY_ORDER)


def resolve_element_selector_chain(element_row: Dict[str, Any]) -> Dict[str, Any]:
    """
    Build a ranked selector fallback chain (testid -> label -> role -> placeholder -> text -> css -> xpath)
    from a 105SF ElementLocator record.
    """
    raw_candidates: List[Tuple[str, str]] = []
    primary_strategy = str(element_row.get("locator_strategy") or "").strip().lower()
    primary_value = str(element_row.get("locator_value") or "").strip()
    if primary_strategy and primary_strategy != "none" and primary_value:
        raw_candidates.append((primary_strategy, primary_value))

    fallback_strategy = str(element_row.get("fallback_strategy") or "").strip().lower()
    fallback_value = str(element_row.get("fallback_value") or "").strip()
    if fallback_strategy and fallback_strategy != "none" and fallback_value:
        raw_candidates.append((fallback_strategy, fallback_value))

    accessible_name = str(element_row.get("accessible_name") or "").strip()
    tag_name = str(element_row.get("tag_name") or "").strip().lower()
    if accessible_name:
        if tag_name in ("input", "textarea", "select"):
            raw_candidates.append(("label", accessible_name))
        else:
            raw_candidates.append(("text", accessible_name))

    deduped_candidates: List[Dict[str, str]] = []
    seen_pairs = set()
    for strat_token, val_token in sorted(
        raw_candidates,
        key=lambda candidate_pair: _priority_rank_for_strategy(candidate_pair[0]),
    ):
        pair_key = (strat_token, val_token)
        if pair_key in seen_pairs:
            continue
        seen_pairs.add(pair_key)
        deduped_candidates.append({"strategy": strat_token, "value": val_token})

    if not deduped_candidates:
        return {"strategy": "none", "value": "", "fallback_chain": []}

    return {
        "strategy": deduped_candidates[0]["strategy"],
        "value": deduped_candidates[0]["value"],
        "fallback_chain": deduped_candidates[1:],
    }


def _route_screenshot_slug(page_url: str, route_name: str, page_index: int) -> str:
    """Derive a safe deterministic filename stem for a page screenshot step."""
    candidate_slug = str(route_name or "").strip("/") or urlparse(page_url).path.strip("/") or f"page_{page_index}"
    sanitized_slug = re.sub(r"[^A-Za-z0-9_-]+", "_", candidate_slug).strip("_")
    return sanitized_slug[:48] or f"page_{page_index}"


def _load_recon_blueprint(recon_source: Union[Dict[str, Any], str, Path]) -> Dict[str, Any]:
    """Load a 105SF recon blueprint dict from memory or disk."""
    if isinstance(recon_source, dict):
        return recon_source
    source_path = Path(recon_source).expanduser().resolve()
    if not source_path.is_file():
        raise PlaywrightLibraryError(
            ERR_PLAYWRIGHT_IO_FAILURE,
            f"Recon blueprint file not found: {source_path}",
        )
    try:
        return sf_core_load_file(source_path)
    except Exception as exc:
        raise PlaywrightLibraryError(
            ERR_PLAYWRIGHT_SCHEMA_INVALID,
            f"Failed to load recon blueprint {source_path}: {exc}",
        ) from exc


def build_recipe_from_recon(
    recon_source: Union[Dict[str, Any], str, Path],
    *,
    recipe_name: Optional[str] = None,
    headless: bool = True,
    viewport_width: Optional[int] = None,
    viewport_height: Optional[int] = None,
    max_actions_per_page: int = 12,
    include_screenshot: bool = True,
    screenshot_dir: str = "screenshots",
) -> Dict[str, Any]:
    """
    Convert a BEJSON 105SF recon blueprint into a deterministic, validated BEJSON 105a
    Playwright automation recipe (navigate -> wait_for -> fill -> select -> click -> screenshot)
    using ranked selector fallback chains.
    """
    blueprint_doc = _load_recon_blueprint(recon_source)
    site_records = sf_core_get_records(blueprint_doc, "SiteProfile")
    page_records = sf_core_get_records(blueprint_doc, "PageRoute")
    element_records = sf_core_get_records(blueprint_doc, "ElementLocator")

    if not page_records:
        raise PlaywrightLibraryError(
            ERR_PLAYWRIGHT_SCHEMA_INVALID,
            "Recon blueprint contains no PageRoute records to generate a recipe.",
        )

    first_site = next(iter(site_records), {})
    resolved_width = int(viewport_width or first_site.get("viewport_w") or 1280)
    resolved_height = int(viewport_height or first_site.get("viewport_h") or 800)
    resolved_name = recipe_name or f"Recipe_{first_site.get('site_key') or 'recon'}"

    elements_by_page_uuid: Dict[str, List[Dict[str, Any]]] = {}
    for elem_row in element_records:
        page_fk_uuid = str(elem_row.get("page_fk") or "")
        elements_by_page_uuid.setdefault(page_fk_uuid, []).append(elem_row)

    script_builder = PlaywrightScript(
        name=resolved_name,
        headless=headless,
        viewport_width=resolved_width,
        viewport_height=resolved_height,
    )

    for page_index, page_row in enumerate(page_records, start=1):
        page_url = str(page_row.get("final_url") or page_row.get("url") or "").strip()
        if not page_url:
            continue
        script_builder.goto(page_url, wait_after_ms=1000)

        page_uuid = str(page_row.get("record_uuid") or "")
        page_elements = elements_by_page_uuid.get(page_uuid, [])

        fill_and_select_steps: List[Tuple[str, str, str, str, List[Dict[str, str]]]] = []
        click_steps: List[Tuple[str, str, str, List[Dict[str, str]]]] = []
        first_assertion_target: Optional[Tuple[str, str, List[Dict[str, str]]]] = None

        for elem_row in page_elements:
            if not bool(elem_row.get("is_visible", True)) or not bool(elem_row.get("is_interactive", True)):
                continue
            selector_info = resolve_element_selector_chain(elem_row)
            raw_candidates = [{"strategy": selector_info["strategy"], "value": selector_info["value"]}] + list(
                selector_info["fallback_chain"]
            )
            normalized_candidates: List[Dict[str, str]] = []
            seen_norm = set()
            for cand in raw_candidates:
                cand_strat = str(cand.get("strategy") or "").strip().lower()
                cand_val = str(cand.get("value") or "").strip()
                if not cand_val or cand_strat == "none":
                    continue
                if cand_strat not in ALLOWED_LOCATOR_STRATEGIES:
                    continue
                pair = (cand_strat, cand_val)
                if pair in seen_norm:
                    continue
                seen_norm.add(pair)
                normalized_candidates.append({"strategy": cand_strat, "value": cand_val})

            if not normalized_candidates:
                continue

            chosen_strategy = normalized_candidates[0]["strategy"]
            chosen_value = normalized_candidates[0]["value"]
            fallback_list = normalized_candidates[1:]

            if first_assertion_target is None:
                first_assertion_target = (chosen_strategy, chosen_value, fallback_list)

            tag_name = str(elem_row.get("tag_name") or "").strip().lower()
            input_type = str(elem_row.get("input_type") or "").strip().lower()
            if tag_name in ("input", "textarea") and input_type not in ("submit", "button", "reset", "hidden"):
                elem_key = str(elem_row.get("element_key") or "input")
                fill_and_select_steps.append(
                    ("fill", chosen_strategy, chosen_value, f"{{{{{elem_key}}}}}", fallback_list)
                )
            elif tag_name == "select":
                fill_and_select_steps.append(
                    ("select", chosen_strategy, chosen_value, "", fallback_list)
                )
            else:
                click_steps.append((chosen_strategy, chosen_value, tag_name, fallback_list))

            if len(fill_and_select_steps) + len(click_steps) >= max_actions_per_page:
                break

        if first_assertion_target is not None:
            script_builder.wait_for(
                selector=first_assertion_target[1],
                strategy=first_assertion_target[0],
                timeout_ms=5000,
                fallback_locators=first_assertion_target[2] or None,
            )

        for action_kind, strat_token, val_token, field_placeholder, fb_chain in fill_and_select_steps:
            if action_kind == "fill":
                script_builder.fill(
                    val_token,
                    field_placeholder,
                    strategy=strat_token,
                    fallback_locators=fb_chain or None,
                )
            else:
                script_builder.select(
                    val_token,
                    field_placeholder,
                    strategy=strat_token,
                    fallback_locators=fb_chain or None,
                )

        for strat_token, val_token, _tag_name, fb_chain in click_steps:
            script_builder.click(
                val_token,
                strategy=strat_token,
                fallback_locators=fb_chain or None,
            )

        if include_screenshot:
            slug = _route_screenshot_slug(page_url, str(page_row.get("route_name") or ""), page_index)
            script_builder.screenshot(f"{screenshot_dir.rstrip('/')}/{slug}.png")

    recipe_doc = script_builder.to_bejson_105a()
    playwright_core_validate_or_raise(recipe_doc)
    return recipe_doc


def export_recipe_from_recon(
    recon_source: Union[Dict[str, Any], str, Path],
    output_path: Union[str, Path],
    *,
    lock_timeout_seconds: float = 10.0,
    **builder_kwargs: Any,
) -> Path:
    """Build a validated BEJSON 105a recipe from a 105SF recon blueprint and write it atomically."""
    recipe_doc = build_recipe_from_recon(recon_source, **builder_kwargs)
    return export_playwright_recipe(
        recipe_doc,
        output_path,
        lock_timeout_seconds=lock_timeout_seconds,
    )


__all__ = [
    "SELECTOR_PRIORITY_ORDER",
    "resolve_element_selector_chain",
    "build_recipe_from_recon",
    "export_recipe_from_recon",
    "export_playwright_recipe",
    "import_playwright_recipe",
    "export_playwright_recipe_json",
    "import_playwright_recipe_json",
    "extract_required_recipe_vars",
    "validate_recipe_vars",
    "dry_run_playwright_recipe",
    "run_playwright_recipe",
    "run_playwright_recipe_async",
]
