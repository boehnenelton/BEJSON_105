"""
Library:        lib_bejson_Playwright_playwright_recipes.py
Family:         Playwright
Description:    Import, export, and execute BEJSON 105a Playwright automation recipe schemas.
Version:        1.0.0
Date:           2026-11-26
Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:  8a4e3f10-2c91-4d7b-a615-202611260615
Release_Version: 320
License:        PolyForm-Noncommercial-1.0.0
"""

from __future__ import annotations

import json
import logging
import os
import sys
from pathlib import Path
from typing import Any, Dict, Union

_CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
_CORE_DIR = os.path.normpath(os.path.join(_CURRENT_DIR, "..", "Core"))
for _dir in (_CURRENT_DIR, _CORE_DIR):
    if os.path.isdir(_dir) and _dir not in sys.path:
        sys.path.insert(0, _dir)

from lib_bejson_Playwright_playwright_core import (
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

logger = logging.getLogger("bejson.playwright.recipes")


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
    recipe_doc = import_playwright_recipe(recipe_path, validate=validate)
    return run_playwright_action_list(recipe_doc, **runner_kwargs)


async def run_playwright_recipe_async(
    recipe_path: Union[str, Path],
    validate: bool = True,
    **runner_kwargs: Any,
) -> Any:
    """Import, validate, and asynchronously execute a BEJSON 105a Playwright recipe schema."""
    recipe_doc = import_playwright_recipe(recipe_path, validate=validate)
    return await run_playwright_action_list_async(recipe_doc, **runner_kwargs)


__all__ = [
    "export_playwright_recipe",
    "import_playwright_recipe",
    "export_playwright_recipe_json",
    "import_playwright_recipe_json",
    "run_playwright_recipe",
    "run_playwright_recipe_async",
]
