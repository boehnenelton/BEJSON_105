"""
Library:        lib_bejson_Playwright_promo_core.py
Family:         Playwright
Description:    Universal Promotion Framework core: locked atomic BEJSON 105a ledger/metrics writers, duplicate guard, project context loader, and channel recipe exporter.
Version:        1.0.0
Date:           2026-12-18
Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:  4d8e9f10-3a2c-4b75-91f2-202612180203
Release_Version: 350
Domains:        [global, libraries_105, data_bejson, python]
License:        PolyForm-Noncommercial-1.0.0
Module Purpose: Universal Promotion Framework core: locked atomic BEJSON 105a ledger/metrics writers, duplicate guard, project context loader, and channel recipe exporter.
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Format_Creator: Elton Boehnen
"""

from __future__ import annotations

VERSION = "1.0.0"

import json
import logging
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional, Sequence, Union

_CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
_CORE_DIR = os.path.normpath(os.path.join(_CURRENT_DIR, "..", "Core"))
for _family_dir in (_CURRENT_DIR, _CORE_DIR):
    if os.path.isdir(_family_dir) and _family_dir not in sys.path:
        sys.path.insert(0, _family_dir)

from lib_bejson_Core_bejson_core import (  # noqa: E402
    ResilientPIDLock,
    bejson_core_add_record_105,
    bejson_core_atomic_write,
    bejson_core_get_field_map,
    bejson_core_load_file,
)
from lib_bejson_Playwright_playwright_core import (  # noqa: E402
    playwright_core_write_validated,
)
from lib_bejson_Playwright_playwright_errors import (  # noqa: E402
    ERR_PLAYWRIGHT_IO_FAILURE,
    ERR_PLAYWRIGHT_SCHEMA_INVALID,
    PlaywrightLibraryError,
)
from lib_bejson_Playwright_promo_schemas import (  # noqa: E402
    PROMO_LEDGER_FIELDS,
    PROMO_METRICS_FIELDS,
    build_promo_channel_recipe_105a,
    create_promo_campaign_ledger_105a,
    create_promo_channel_metrics_105a,
)
from lib_bejson_Playwright_promo_validator import (  # noqa: E402
    validate_promo_ledger_or_raise,
    validate_promo_metrics_or_raise,
)

logger = logging.getLogger("bejson.playwright.promo.core")


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def promo_ledger_write_validated(
    output_path: Union[str, Path],
    document: Dict[str, Any],
    lock_timeout_seconds: float = 10.0,
) -> Path:
    """Validate PromoCampaignLedger, write atomically under ResilientPIDLock, and re-validate on disk."""
    validate_promo_ledger_or_raise(document)
    target_path = Path(output_path).expanduser().resolve()
    target_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = str(target_path) + ".lock"
    try:
        with ResilientPIDLock(lock_path, timeout_seconds=lock_timeout_seconds):
            bejson_core_atomic_write(str(target_path), document)
    except Exception as write_exc:
        raise PlaywrightLibraryError(
            ERR_PLAYWRIGHT_IO_FAILURE,
            f"Failed to write PromoCampaignLedger to {target_path}: {write_exc}",
        ) from write_exc

    validate_promo_ledger_or_raise(target_path, is_file=True)
    logger.info("Wrote and re-validated PromoCampaignLedger at %s", target_path)
    return target_path


def promo_metrics_write_validated(
    output_path: Union[str, Path],
    document: Dict[str, Any],
    lock_timeout_seconds: float = 10.0,
) -> Path:
    """Validate PromoChannelMetrics, write atomically under ResilientPIDLock, and re-validate on disk."""
    validate_promo_metrics_or_raise(document)
    target_path = Path(output_path).expanduser().resolve()
    target_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = str(target_path) + ".lock"
    try:
        with ResilientPIDLock(lock_path, timeout_seconds=lock_timeout_seconds):
            bejson_core_atomic_write(str(target_path), document)
    except Exception as write_exc:
        raise PlaywrightLibraryError(
            ERR_PLAYWRIGHT_IO_FAILURE,
            f"Failed to write PromoChannelMetrics to {target_path}: {write_exc}",
        ) from write_exc

    validate_promo_metrics_or_raise(target_path, is_file=True)
    logger.info("Wrote and re-validated PromoChannelMetrics at %s", target_path)
    return target_path


def promo_ledger_load_or_init(ledger_path: Union[str, Path]) -> Dict[str, Any]:
    """Load an existing PromoCampaignLedger from disk (validated) or initialize a new 105a ledger."""
    target_path = Path(ledger_path).expanduser().resolve()
    if target_path.is_file():
        loaded_doc = bejson_core_load_file(str(target_path))
        validate_promo_ledger_or_raise(loaded_doc)
        return loaded_doc
    return create_promo_campaign_ledger_105a()


def promo_ledger_has_duplicate(
    ledger_doc: Dict[str, Any],
    project_name: str,
    package_version: str,
    channel: str,
    target_url: str = "",
) -> bool:
    """
    Duplicate & Fork Prevention Guard (Part 2 §5.2):
    Returns True if an active (non-skipped) record already exists for the same
    (project_name, package_version, channel) or same (channel, target_url) when published.
    """
    field_map = bejson_core_get_field_map(ledger_doc)
    norm_project = project_name.strip().lower()
    norm_pkg = package_version.strip().lower()
    norm_channel = channel.strip().lower()
    norm_url = target_url.strip().lower()

    for record_row in ledger_doc.get("Values") or []:
        row_status = str(record_row[field_map["status"]] or "").strip().lower()
        if row_status == "skipped":
            continue
        row_project = str(record_row[field_map["project_name"]] or "").strip().lower()
        row_pkg = str(record_row[field_map["package_version"]] or "").strip().lower()
        row_channel = str(record_row[field_map["channel"]] or "").strip().lower()
        row_url = str(record_row[field_map["target_url"]] or "").strip().lower()

        if row_project == norm_project and row_pkg == norm_pkg and row_channel == norm_channel:
            return True
        if norm_url and row_channel == norm_channel and row_url == norm_url and row_status == "published":
            return True
    return False


def promo_ledger_add_entry(
    ledger_path: Union[str, Path],
    campaign_id: str,
    project_name: str,
    package_version: str,
    channel: str,
    post_type: str,
    title: str,
    target_url: str = "",
    published_url: str = "",
    status: str = "draft",
    recipe_path: str = "",
    asset_paths: Optional[Sequence[str]] = None,
    published_at: str = "",
    allow_duplicate: bool = False,
) -> str:
    """
    Validate and append a new row to PromoCampaignLedger atomically.
    Returns the minted column-0 record_uuid.
    """
    ledger_doc = promo_ledger_load_or_init(ledger_path)
    if not allow_duplicate and promo_ledger_has_duplicate(
        ledger_doc, project_name, package_version, channel, target_url=target_url
    ):
        raise PlaywrightLibraryError(
            ERR_PLAYWRIGHT_SCHEMA_INVALID,
            f"Duplicate campaign entry blocked for {project_name} {package_version} on channel '{channel}'.",
        )

    serialized_assets = json.dumps([str(asset_path_entry) for asset_path_entry in (asset_paths or [])])
    row_dict: Dict[str, Any] = {
        "campaign_id": str(campaign_id).strip(),
        "project_name": str(project_name).strip(),
        "package_version": str(package_version).strip(),
        "channel": str(channel).strip().lower(),
        "post_type": str(post_type).strip().lower(),
        "title": " ".join(str(title).split()).strip(),
        "target_url": str(target_url).strip(),
        "published_url": str(published_url).strip(),
        "status": str(status).strip().lower(),
        "recipe_path": str(recipe_path).strip(),
        "asset_paths": serialized_assets,
        "published_at": str(published_at).strip(),
    }
    ordered_values = [row_dict[field_name] for field_name, _field_type in PROMO_LEDGER_FIELDS]
    record_uuid = bejson_core_add_record_105(ledger_doc, ordered_values)
    promo_ledger_write_validated(ledger_path, ledger_doc)
    return record_uuid


def promo_ledger_update_status(
    ledger_path: Union[str, Path],
    campaign_id: str,
    channel: str,
    new_status: str,
    published_url: str = "",
    recipe_path: str = "",
) -> bool:
    """Update status/published_url/recipe_path for a matching (campaign_id, channel) row."""
    ledger_doc = promo_ledger_load_or_init(ledger_path)
    field_map = bejson_core_get_field_map(ledger_doc)
    norm_campaign = campaign_id.strip().lower()
    norm_channel = channel.strip().lower()
    updated_flag = False

    for record_row in ledger_doc.get("Values") or []:
        row_campaign = str(record_row[field_map["campaign_id"]] or "").strip().lower()
        row_channel = str(record_row[field_map["channel"]] or "").strip().lower()
        if row_campaign == norm_campaign and row_channel == norm_channel:
            record_row[field_map["status"]] = str(new_status).strip().lower()
            if published_url:
                record_row[field_map["published_url"]] = str(published_url).strip()
            if recipe_path:
                record_row[field_map["recipe_path"]] = str(recipe_path).strip()
            if str(new_status).strip().lower() == "published" and not record_row[field_map["published_at"]]:
                record_row[field_map["published_at"]] = _utc_now_iso()
            updated_flag = True

    if updated_flag:
        promo_ledger_write_validated(ledger_path, ledger_doc)
    return updated_flag


def promo_metrics_record(
    metrics_path: Union[str, Path],
    campaign_id: str,
    channel: str,
    published_url: str,
    score_or_likes: int,
    comment_count: int,
    checked_at: str = "",
) -> str:
    """Append a validated metric snapshot to PromoChannelMetrics atomically."""
    target_path = Path(metrics_path).expanduser().resolve()
    if target_path.is_file():
        metrics_doc = bejson_core_load_file(str(target_path))
        validate_promo_metrics_or_raise(metrics_doc)
    else:
        metrics_doc = create_promo_channel_metrics_105a()

    row_dict: Dict[str, Any] = {
        "campaign_id": str(campaign_id).strip(),
        "channel": str(channel).strip().lower(),
        "published_url": str(published_url).strip(),
        "score_or_likes": int(score_or_likes),
        "comment_count": int(comment_count),
        "checked_at": str(checked_at).strip() or _utc_now_iso(),
    }
    ordered_values = [row_dict[field_name] for field_name, _field_type in PROMO_METRICS_FIELDS]
    record_uuid = bejson_core_add_record_105(metrics_doc, ordered_values)
    promo_metrics_write_validated(target_path, metrics_doc)
    return record_uuid


def promo_export_channel_recipe(
    output_path: Union[str, Path],
    channel: str,
    title: str,
    target_url: str = "",
    body_text: str = "",
    subreddit: str = "",
    asset_paths: Optional[Sequence[str]] = None,
    auto_submit: bool = False,
) -> Path:
    """Build and write a validated BEJSON 105a Playwright promotion recipe."""
    recipe_doc = build_promo_channel_recipe_105a(
        channel=channel,
        title=title,
        target_url=target_url,
        body_text=body_text,
        subreddit=subreddit,
        asset_paths=asset_paths,
        auto_submit=auto_submit,
    )
    return playwright_core_write_validated(output_path, recipe_doc)


def promo_extract_project_context(project_dir: Union[str, Path]) -> Dict[str, str]:
    """Read bejson_project.json from project_dir and return normalized campaign metadata."""
    root_dir = Path(project_dir).expanduser().resolve()
    tracker_path = root_dir / "bejson_project.json"
    if not tracker_path.is_file():
        raise PlaywrightLibraryError(
            ERR_PLAYWRIGHT_IO_FAILURE,
            f"Missing bejson_project.json in {root_dir}",
        )

    tracker_doc = bejson_core_load_file(str(tracker_path))
    project_name = str(tracker_doc.get("Project_Name") or root_dir.name).strip()
    project_version = str(tracker_doc.get("Project_Version") or "1.0.0").strip()
    pkg_num = int(tracker_doc.get("Package_Version") or 100)
    solid_ver = re.sub(r"[^0-9]", "", project_version) or "100"
    package_version = f"V{solid_ver}-PKG{pkg_num}"
    slug = re.sub(r"[^a-z0-9]+", "_", project_name.lower()).strip("_") or "project"
    campaign_id = f"{slug}_v{solid_ver}_pkg{pkg_num}"
    project_desc = str(tracker_doc.get("Project_Description") or f"{project_name} ({package_version})").strip()

    return {
        "campaign_id": campaign_id,
        "project_name": project_name,
        "project_version": project_version,
        "package_version": package_version,
        "project_description": project_desc,
    }


__all__ = [
    "promo_ledger_write_validated",
    "promo_metrics_write_validated",
    "promo_ledger_load_or_init",
    "promo_ledger_has_duplicate",
    "promo_ledger_add_entry",
    "promo_ledger_update_status",
    "promo_metrics_record",
    "promo_export_channel_recipe",
    "promo_extract_project_context",
]
