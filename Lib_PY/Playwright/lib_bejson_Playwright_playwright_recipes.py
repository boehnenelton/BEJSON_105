"""
Library:        lib_bejson_Playwright_playwright_recipes.py
Family:         Playwright
Description:    Import, export, and execute BEJSON 105a Playwright automation recipe schemas.
Version:        1.2.0
Date:           2026-12-16
Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:  d4e5f6a1-7b8c-4d90-a123-202612160001
Release_Version: 320
Domains:        [global, libraries_105, data_bejson, python]
License:        PolyForm-Noncommercial-1.0.0
"""

from __future__ import annotations

VERSION = "1.2.0"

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
from lib_bejson_Playwright_playwright_validator import ALLOWED_LOCATOR_STRATEGIES

logger = logging.getLogger("bejson.playwright.recipes")

SELECTOR_PRIORITY_ORDER: Tuple[str, ...] = (
    "testid",
    "role",
    "text",
    "css",
    "xpath",
    "label",
    "placeholder",
)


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


def run_playwright_recipe(
    recipe_path: Union[str, Path],
    validate: bool = True,
    **runner_kwargs: Any,
) -> Any:
    """Import, validate, and synchronously execute a BEJSON 105a Playwright recipe schema."""
    import_playwright_recipe(recipe_path, validate=validate)
    return run_playwright_action_list(recipe_path, **runner_kwargs)


async def run_playwright_recipe_async(
    recipe_path: Union[str, Path],
    validate: bool = True,
    **runner_kwargs: Any,
) -> Any:
    """Import, validate, and asynchronously execute a BEJSON 105a Playwright recipe schema."""
    import_playwright_recipe(recipe_path, validate=validate)
    return await run_playwright_action_list_async(recipe_path, **runner_kwargs)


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

        fill_and_select_steps: List[Tuple[str, str, str, str]] = []
        click_steps: List[Tuple[str, str, str]] = []
        first_assertion_target: Optional[Tuple[str, str]] = None

        for elem_row in page_elements:
            if not bool(elem_row.get("is_visible", True)) or not bool(elem_row.get("is_interactive", True)):
                continue
            selector_info = resolve_element_selector_chain(elem_row)
            candidates = [{"strategy": selector_info["strategy"], "value": selector_info["value"]}] + list(
                selector_info["fallback_chain"]
            )
            chosen_strategy = "none"
            chosen_value = ""
            for cand in candidates:
                cand_strat = str(cand.get("strategy") or "")
                cand_val = str(cand.get("value") or "")
                if not cand_val or cand_strat == "none":
                    continue
                if cand_strat in ALLOWED_LOCATOR_STRATEGIES:
                    chosen_strategy = cand_strat
                    chosen_value = cand_val
                    break
                if cand_strat == "label":
                    safe_val = cand_val.replace('"', '\\"')
                    chosen_strategy = "css"
                    chosen_value = f'[aria-label="{safe_val}"]'
                    break
                if cand_strat == "placeholder":
                    safe_val = cand_val.replace('"', '\\"')
                    chosen_strategy = "css"
                    chosen_value = f'[placeholder="{safe_val}"]'
                    break
            if chosen_strategy == "none" or not chosen_value:
                continue

            if first_assertion_target is None:
                first_assertion_target = (chosen_strategy, chosen_value)

            tag_name = str(elem_row.get("tag_name") or "").strip().lower()
            input_type = str(elem_row.get("input_type") or "").strip().lower()
            if tag_name in ("input", "textarea") and input_type not in ("submit", "button", "reset", "hidden"):
                elem_key = str(elem_row.get("element_key") or "input")
                fill_and_select_steps.append(("fill", chosen_strategy, chosen_value, f"{{{{{elem_key}}}}}"))
            elif tag_name == "select":
                fill_and_select_steps.append(("select", chosen_strategy, chosen_value, ""))
            else:
                click_steps.append((chosen_strategy, chosen_value, tag_name))

            if len(fill_and_select_steps) + len(click_steps) >= max_actions_per_page:
                break

        if first_assertion_target is not None:
            script_builder.wait_for(
                selector=first_assertion_target[1],
                strategy=first_assertion_target[0],
                timeout_ms=5000,
            )

        for action_kind, strat_token, val_token, field_placeholder in fill_and_select_steps:
            if action_kind == "fill":
                script_builder.fill(val_token, field_placeholder, strategy=strat_token)
            else:
                script_builder.select(val_token, field_placeholder, strategy=strat_token)

        for strat_token, val_token, _tag_name in click_steps:
            script_builder.click(val_token, strategy=strat_token)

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
    "run_playwright_recipe",
    "run_playwright_recipe_async",
]
