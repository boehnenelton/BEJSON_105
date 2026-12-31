"""
Library:        lib_bejson_Playwright_promo_schemas.py
Family:         Playwright
Description:    Canonical BEJSON 105a schemas and assistive Playwright recipe builders for the Universal Social Media & Project Promotion Framework.
Version:        1.0.0
Date:           2026-12-18
Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:  4d8e9f10-3a2c-4b75-91f2-202612180201
Release_Version: 350
Domains:        [global, libraries_105, data_bejson, python]
License:        PolyForm-Noncommercial-1.0.0
Module Purpose: Canonical BEJSON 105a schemas and assistive Playwright recipe builders for the Universal Social Media & Project Promotion Framework.
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Format_Creator: Elton Boehnen
"""

from __future__ import annotations

VERSION = "1.0.0"

import json
import os
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

_CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
_CORE_DIR = os.path.normpath(os.path.join(_CURRENT_DIR, "..", "Core"))
for _family_dir in (_CURRENT_DIR, _CORE_DIR):
    if os.path.isdir(_family_dir) and _family_dir not in sys.path:
        sys.path.insert(0, _family_dir)

from lib_bejson_Core_bejson_core import bejson_core_create_105a  # noqa: E402
from lib_bejson_Playwright_playwright_core import PlaywrightScript  # noqa: E402
from lib_bejson_Playwright_playwright_errors import (  # noqa: E402
    ERR_PLAYWRIGHT_SCHEMA_INVALID,
    PlaywrightLibraryError,
)

PROMO_CHANNELS: Tuple[str, ...] = (
    "hacker_news",
    "github_discussions",
    "devto",
    "reddit",
    "substack",
    "x_thread",
    "product_hunt",
)

PROMO_POST_TYPES: Tuple[str, ...] = (
    "show_hn",
    "ask_hn",
    "link",
    "article",
    "thread",
    "note",
    "discussion",
    "showcase",
)

PROMO_STATUSES: Tuple[str, ...] = (
    "draft",
    "staged",
    "reviewed",
    "published",
    "skipped",
)

PROMO_CHANNEL_URLS: Dict[str, str] = {
    "hacker_news": "https://news.ycombinator.com/submit",
    "github_discussions": "https://github.com",
    "devto": "https://dev.to/new",
    "reddit": "https://www.reddit.com/submit",
    "substack": "https://substack.com/home",
    "x_thread": "https://x.com/compose/post",
    "product_hunt": "https://www.producthunt.com/posts/new",
}

PROMO_LEDGER_RECORD_TYPE = "PromoCampaignLedger"
PROMO_METRICS_RECORD_TYPE = "PromoChannelMetrics"

PROMO_LEDGER_FIELDS: Tuple[Tuple[str, str], ...] = (
    ("campaign_id", "string"),
    ("project_name", "string"),
    ("package_version", "string"),
    ("channel", "string"),
    ("post_type", "string"),
    ("title", "string"),
    ("target_url", "string"),
    ("published_url", "string"),
    ("status", "string"),
    ("recipe_path", "string"),
    ("asset_paths", "string"),
    ("published_at", "string"),
)

PROMO_METRICS_FIELDS: Tuple[Tuple[str, str], ...] = (
    ("campaign_id", "string"),
    ("channel", "string"),
    ("published_url", "string"),
    ("score_or_likes", "integer"),
    ("comment_count", "integer"),
    ("checked_at", "string"),
)


def _field_specs_list(field_tuples: Sequence[Tuple[str, str]]) -> List[Dict[str, str]]:
    """Convert (name, type) tuples into BEJSON 105a field definition dicts."""
    return [{"name": field_name, "type": field_type} for field_name, field_type in field_tuples]


def create_promo_campaign_ledger_105a(
    campaign_name: str = "universal_promo_ledger",
) -> Dict[str, Any]:
    """Create an empty BEJSON 105a PromoCampaignLedger document."""
    return bejson_core_create_105a(
        PROMO_LEDGER_RECORD_TYPE,
        _field_specs_list(PROMO_LEDGER_FIELDS),
        values=[],
        Campaign_Ledger_Name=campaign_name,
        Schema_Version="1.0.0",
    )


def create_promo_channel_metrics_105a(
    metrics_name: str = "universal_promo_metrics",
) -> Dict[str, Any]:
    """Create an empty BEJSON 105a PromoChannelMetrics document."""
    return bejson_core_create_105a(
        PROMO_METRICS_RECORD_TYPE,
        _field_specs_list(PROMO_METRICS_FIELDS),
        values=[],
        Metrics_Store_Name=metrics_name,
        Schema_Version="1.0.0",
    )


def build_promo_channel_recipe_105a(
    channel: str,
    title: str,
    target_url: str = "",
    body_text: str = "",
    subreddit: str = "",
    asset_paths: Optional[Sequence[str]] = None,
    auto_submit: bool = False,
) -> Dict[str, Any]:
    """
    Build a validated BEJSON 105a assistive Playwright recipe for the requested promotion channel.
    Human-in-the-loop pause is the default; final submit clicks are only appended when auto_submit=True.
    """
    normalized_channel = str(channel or "").strip().lower()
    if normalized_channel not in PROMO_CHANNELS:
        raise PlaywrightLibraryError(
            ERR_PLAYWRIGHT_SCHEMA_INVALID,
            f"Unsupported promotion channel '{normalized_channel}'. Allowed: {PROMO_CHANNELS}",
        )

    cleaned_title = " ".join(str(title or "").split()).strip()
    cleaned_url = str(target_url or "").strip()
    cleaned_body = str(body_text or "").strip()
    staged_assets = [str(asset_item).strip() for asset_item in (asset_paths or []) if str(asset_item).strip()]

    script_builder = PlaywrightScript(f"promo_{normalized_channel}")

    if normalized_channel == "hacker_news":
        script_builder.goto(PROMO_CHANNEL_URLS["hacker_news"])
        script_builder.wait_for('input[name="title"]')
        script_builder.fill('input[name="title"]', cleaned_title)
        if cleaned_url:
            script_builder.fill('input[name="url"]', cleaned_url)
        elif cleaned_body:
            script_builder.fill('textarea[name="text"]', cleaned_body)
        if auto_submit:
            script_builder.click('input[type="submit"]')

    elif normalized_channel == "x_thread":
        script_builder.goto(PROMO_CHANNEL_URLS["x_thread"])
        script_builder.wait_for('[data-testid="tweetTextarea_0"]')
        tweet_copy = cleaned_body if cleaned_body else (f"{cleaned_title} {cleaned_url}".strip())
        script_builder.fill('[data-testid="tweetTextarea_0"]', tweet_copy[:280])
        if auto_submit:
            script_builder.click('[data-testid="tweetButton"]')

    elif normalized_channel == "devto":
        script_builder.goto(PROMO_CHANNEL_URLS["devto"])
        script_builder.wait_for("#article-form-title")
        script_builder.fill("#article-form-title", cleaned_title)
        if cleaned_body:
            script_builder.fill("#article_body_markdown", cleaned_body)

    elif normalized_channel == "reddit":
        clean_sub = str(subreddit or "").strip().lstrip("r/").strip("/")
        submit_url = f"https://www.reddit.com/r/{clean_sub}/submit" if clean_sub else PROMO_CHANNEL_URLS["reddit"]
        script_builder.goto(submit_url)
        script_builder.wait_for("textarea, input")

    elif normalized_channel == "substack":
        script_builder.goto(PROMO_CHANNEL_URLS["substack"])
        script_builder.wait_for("body")

    elif normalized_channel == "github_discussions":
        dest_url = cleaned_url if cleaned_url else PROMO_CHANNEL_URLS["github_discussions"]
        script_builder.goto(dest_url)
        script_builder.wait_for("body")

    else:
        script_builder.goto(PROMO_CHANNEL_URLS["product_hunt"])
        script_builder.wait_for("body")

    recipe_doc = script_builder.to_bejson_105a()
    recipe_doc["Promo_Channel"] = normalized_channel
    recipe_doc["Promo_Auto_Submit"] = bool(auto_submit)
    recipe_doc["Promo_Asset_Paths"] = json.dumps(staged_assets)
    return recipe_doc


__all__ = [
    "PROMO_CHANNELS",
    "PROMO_POST_TYPES",
    "PROMO_STATUSES",
    "PROMO_CHANNEL_URLS",
    "PROMO_LEDGER_RECORD_TYPE",
    "PROMO_METRICS_RECORD_TYPE",
    "PROMO_LEDGER_FIELDS",
    "PROMO_METRICS_FIELDS",
    "create_promo_campaign_ledger_105a",
    "create_promo_channel_metrics_105a",
    "build_promo_channel_recipe_105a",
]
