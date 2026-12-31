"""
Library:        lib_bejson_Playwright_hackernews.py
Family:         Playwright
Description:    Hacker News (news.ycombinator.com) submission draft validator, BEJSON 105a builder, and assistive Playwright recipe generator.
Version:        1.0.0
Date:           2026-12-16
Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:  8a2f4c19-3e7b-4d12-9c84-202612160002
Release_Version: 350
Domains:        [global, libraries_105, data_bejson, python]
License:        PolyForm-Noncommercial-1.0.0
Module Purpose: Hacker News (news.ycombinator.com) submission draft validator, BEJSON 105a builder, and assistive Playwright recipe generator.
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Format_Creator: Elton Boehnen
"""

from __future__ import annotations

VERSION = "1.0.0"

import logging
import os
import sys
from pathlib import Path
from typing import Any, Dict, Tuple, Union
from urllib.parse import urlparse

_CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
_CORE_DIR = os.path.normpath(os.path.join(_CURRENT_DIR, "..", "Core"))
for _dir in (_CURRENT_DIR, _CORE_DIR):
    if os.path.isdir(_dir) and _dir not in sys.path:
        sys.path.insert(0, _dir)

from lib_bejson_Core_bejson_core import (
    bejson_core_add_record,
    bejson_core_atomic_write,
    bejson_core_create_105a,
    bejson_core_get_field_map,
    bejson_core_load_file,
)
from lib_bejson_Core_bejson_validator import validate_bejson
from lib_bejson_Playwright_playwright_core import (
    PlaywrightScript,
    playwright_core_validate_or_raise,
)
from lib_bejson_Playwright_playwright_errors import (
    ERR_PLAYWRIGHT_IO_FAILURE,
    ERR_PLAYWRIGHT_SCHEMA_INVALID,
    PlaywrightLibraryError,
)
from lib_bejson_Playwright_playwright_recipes import (
    export_playwright_recipe,
    run_playwright_recipe,
)

logger = logging.getLogger("bejson.playwright.hackernews")

HN_SUBMIT_URL = "https://news.ycombinator.com/submit"
HN_LOGIN_URL = "https://news.ycombinator.com/login"
HN_MAX_TITLE_CHARS = 80
HN_POST_TYPES: Tuple[str, ...] = ("show_hn", "ask_hn", "link")

HN_DRAFT_FIELDS: Tuple[Tuple[str, str], ...] = (
    ("post_type", "string"),
    ("title", "string"),
    ("url", "string"),
    ("text", "string"),
    ("first_comment", "string"),
    ("target_submit_url", "string"),
)


def validate_hn_submission(
    title: str,
    url: str = "",
    text: str = "",
    post_type: str = "show_hn",
) -> Dict[str, Any]:
    """
    Validate and normalize a Hacker News submission draft.
    Enforces HN title length (<= 80 chars), post_type prefix conventions,
    and requires either a valid http/https URL or text body.
    """
    normalized_type = str(post_type or "link").strip().lower()
    if normalized_type not in HN_POST_TYPES:
        raise PlaywrightLibraryError(
            ERR_PLAYWRIGHT_SCHEMA_INVALID,
            f"Unsupported HN post_type '{normalized_type}'. Allowed: {HN_POST_TYPES}",
        )

    cleaned_title = " ".join(str(title or "").split()).strip()
    if not cleaned_title:
        raise PlaywrightLibraryError(
            ERR_PLAYWRIGHT_SCHEMA_INVALID,
            "Hacker News submission title cannot be empty.",
        )

    if normalized_type == "show_hn" and not cleaned_title.lower().startswith("show hn:"):
        cleaned_title = f"Show HN: {cleaned_title}"
    elif normalized_type == "ask_hn" and not cleaned_title.lower().startswith("ask hn:"):
        cleaned_title = f"Ask HN: {cleaned_title}"

    if len(cleaned_title) > HN_MAX_TITLE_CHARS:
        raise PlaywrightLibraryError(
            ERR_PLAYWRIGHT_SCHEMA_INVALID,
            f"HN title exceeds {HN_MAX_TITLE_CHARS} chars ({len(cleaned_title)}): {cleaned_title}",
        )

    cleaned_url = str(url or "").strip()
    cleaned_text = str(text or "").strip()
    if not cleaned_url and not cleaned_text:
        raise PlaywrightLibraryError(
            ERR_PLAYWRIGHT_SCHEMA_INVALID,
            "Hacker News submission requires either 'url' or 'text'.",
        )

    if cleaned_url:
        parsed_url = urlparse(cleaned_url)
        if parsed_url.scheme not in ("http", "https") or not parsed_url.netloc:
            raise PlaywrightLibraryError(
                ERR_PLAYWRIGHT_SCHEMA_INVALID,
                f"Invalid HN submission URL (must be http/https): {cleaned_url}",
            )

    return {
        "post_type": normalized_type,
        "title": cleaned_title,
        "url": cleaned_url,
        "text": cleaned_text,
        "target_submit_url": HN_SUBMIT_URL,
    }


def build_hn_draft_bejson_105a(
    title: str,
    url: str = "",
    text: str = "",
    post_type: str = "show_hn",
    first_comment: str = "",
) -> Dict[str, Any]:
    """Build and validate a BEJSON 105a HNSubmissionDraft document."""
    validated_fields = validate_hn_submission(
        title=title,
        url=url,
        text=text,
        post_type=post_type,
    )
    field_defs = [{"name": col_name, "type": col_type} for col_name, col_type in HN_DRAFT_FIELDS]
    draft_doc = bejson_core_create_105a("HNSubmissionDraft", field_defs)
    bejson_core_add_record(
        draft_doc,
        [
            validated_fields["post_type"],
            validated_fields["title"],
            validated_fields["url"],
            validated_fields["text"],
            str(first_comment or "").strip(),
            HN_SUBMIT_URL,
        ],
    )
    validation_result = validate_bejson(draft_doc)
    if not validation_result.valid:
        raise PlaywrightLibraryError(
            ERR_PLAYWRIGHT_SCHEMA_INVALID,
            f"HNSubmissionDraft failed BEJSON 105a validation: {validation_result.errors}",
        )
    return draft_doc


def export_hn_draft(
    draft_doc: Dict[str, Any],
    output_path: Union[str, Path],
) -> Path:
    """Validate and atomically write a BEJSON 105a HNSubmissionDraft file."""
    validation_result = validate_bejson(draft_doc)
    if not validation_result.valid:
        raise PlaywrightLibraryError(
            ERR_PLAYWRIGHT_SCHEMA_INVALID,
            f"HNSubmissionDraft invalid: {validation_result.errors}",
        )
    target_path = Path(output_path).expanduser().resolve()
    target_path.parent.mkdir(parents=True, exist_ok=True)
    bejson_core_atomic_write(target_path, draft_doc)
    logger.info("Exported HNSubmissionDraft 105a to %s", target_path)
    return target_path


def import_hn_draft(draft_path: Union[str, Path]) -> Dict[str, Any]:
    """Load and validate a BEJSON 105a HNSubmissionDraft file, returning its first record dict."""
    source_path = Path(draft_path).expanduser().resolve()
    if not source_path.is_file():
        raise PlaywrightLibraryError(
            ERR_PLAYWRIGHT_IO_FAILURE,
            f"HN draft file not found: {source_path}",
        )
    draft_doc = bejson_core_load_file(source_path)
    validation_result = validate_bejson(draft_doc)
    if not validation_result.valid:
        raise PlaywrightLibraryError(
            ERR_PLAYWRIGHT_SCHEMA_INVALID,
            f"HN draft failed validation: {validation_result.errors}",
        )
    draft_values = draft_doc.get("Values") or []
    if not draft_values:
        raise PlaywrightLibraryError(
            ERR_PLAYWRIGHT_SCHEMA_INVALID,
            f"HN draft contains zero records: {source_path}",
        )
    draft_field_map = bejson_core_get_field_map(draft_doc)
    raw_first_row = next(iter(draft_values))
    first_row = {
        col_name: raw_first_row[col_idx]
        for col_name, col_idx in draft_field_map.items()
        if col_idx < len(raw_first_row)
    }
    validate_hn_submission(
        title=str(first_row.get("title") or ""),
        url=str(first_row.get("url") or ""),
        text=str(first_row.get("text") or ""),
        post_type=str(first_row.get("post_type") or "link"),
    )
    return first_row


def build_hn_submit_recipe(
    title: str,
    url: str = "",
    text: str = "",
    post_type: str = "show_hn",
    *,
    recipe_name: str = "HackerNews_Submit_Assistant",
    headless: bool = False,
    auto_submit: bool = False,
    screenshot_path: str = "",
    submit_url: str = HN_SUBMIT_URL,
) -> Dict[str, Any]:
    """
    Build a validated BEJSON 105a Playwright recipe for assistive Hacker News submission.
    Fills title and url/text on news.ycombinator.com/submit; leaves final submit click
    manual by default (auto_submit=False) so the user can review or authenticate safely.
    """
    validated_fields = validate_hn_submission(
        title=title,
        url=url,
        text=text,
        post_type=post_type,
    )
    script_builder = PlaywrightScript(
        name=recipe_name,
        headless=headless,
        viewport_width=1280,
        viewport_height=800,
    )
    script_builder.goto(submit_url, wait_after_ms=2000)
    script_builder.wait_for('input[name="title"]', strategy="css", timeout_ms=8000)
    script_builder.fill('input[name="title"]', validated_fields["title"], strategy="css")
    if validated_fields["url"]:
        script_builder.fill('input[name="url"]', validated_fields["url"], strategy="css")
    if validated_fields["text"]:
        script_builder.fill('textarea[name="text"]', validated_fields["text"], strategy="css")
    if screenshot_path:
        script_builder.screenshot(screenshot_path)
    if auto_submit:
        script_builder.click('input[type="submit"]', strategy="css", wait_after_ms=2500)

    recipe_doc = script_builder.to_bejson_105a()
    playwright_core_validate_or_raise(recipe_doc)
    return recipe_doc


def export_hn_submit_recipe(
    output_path: Union[str, Path],
    title: str,
    url: str = "",
    text: str = "",
    post_type: str = "show_hn",
    **recipe_kwargs: Any,
) -> Path:
    """Build and atomically export a validated BEJSON 105a Hacker News Playwright recipe."""
    recipe_doc = build_hn_submit_recipe(
        title=title,
        url=url,
        text=text,
        post_type=post_type,
        **recipe_kwargs,
    )
    return export_playwright_recipe(recipe_doc, output_path)


def launch_hn_submit_recipe(
    recipe_path: Union[str, Path],
    **runner_kwargs: Any,
) -> Any:
    """Execute a validated BEJSON 105a Hacker News Playwright recipe."""
    return run_playwright_recipe(recipe_path, validate=True, **runner_kwargs)


__all__ = [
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
]
