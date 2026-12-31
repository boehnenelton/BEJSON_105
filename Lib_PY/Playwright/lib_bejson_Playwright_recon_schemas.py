"""
Library:        lib_bejson_Playwright_recon_schemas.py
Family:         Playwright
Description:    Canonical BEJSON 105SF Site Recon Blueprint schema definitions and builders.
Version:        1.1.0
Date:           2026-12-12
Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:  7a9e2c41-8b3d-4f12-9e5a-202612120001
Release_Version: 350
Domains:        [global, libraries_105, data_bejson, python]
License:        PolyForm-Noncommercial-1.0.0
Module Purpose: Canonical BEJSON 105SF Site Recon Blueprint schema definitions and builders.
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Format_Creator: Elton Boehnen
"""

from __future__ import annotations

VERSION = "1.1.0"

import os
import sys
from datetime import datetime, timezone
from typing import Any, Dict, FrozenSet, List, Optional
from urllib.parse import urlparse

_CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
_CORE_DIR = os.path.normpath(os.path.join(_CURRENT_DIR, "..", "Core"))
if os.path.isdir(_CORE_DIR) and _CORE_DIR not in sys.path:
    sys.path.insert(0, _CORE_DIR)

from lib_bejson_Core_bejson_core import (
    sf_core_add_record,
    sf_core_create_document,
    sf_core_define_field,
)

RECON_ENTITIES: FrozenSet[str] = frozenset({
    "SiteProfile",
    "PageRoute",
    "ElementLocator",
    "NetworkEndpoint",
    "GuardSignal",
})

RECON_LOCATOR_STRATEGIES: FrozenSet[str] = frozenset({
    "testid",
    "role",
    "label",
    "placeholder",
    "text",
    "css",
    "xpath",
    "none",
})

RECON_GUARD_SIGNAL_TYPES: FrozenSet[str] = frozenset({
    "auth_redirect",
    "captcha_frame",
    "cookie_banner",
    "rate_limit",
    "modal_overlay",
})

RECON_BROWSER_ENGINES: FrozenSet[str] = frozenset({
    "chromium",
    "firefox",
    "webkit",
    "offline_html",
})


def _recon_entity_definitions() -> Dict[str, List[Dict[str, Any]]]:
    """Build fresh 105SF entity field definitions with document-wide unique UUIDv4 field_uuids."""
    return {
        "SiteProfile": [
            sf_core_define_field("site_key", "string"),
            sf_core_define_field("base_url", "string"),
            sf_core_define_field("browser_engine", "string"),
            sf_core_define_field("viewport_w", "integer"),
            sf_core_define_field("viewport_h", "integer"),
            sf_core_define_field("scanned_at", "string"),
            sf_core_define_field("page_count", "integer"),
            sf_core_define_field("status", "string"),
        ],
        "PageRoute": [
            sf_core_define_field(
                "site_fk",
                "string",
                fk_target_entity="SiteProfile",
                fk_on_delete="cascade",
            ),
            sf_core_define_field("url", "string"),
            sf_core_define_field("final_url", "string"),
            sf_core_define_field("route_name", "string"),
            sf_core_define_field("http_status", "integer"),
            sf_core_define_field("page_title", "string"),
            sf_core_define_field("content_sha256", "string"),
            sf_core_define_field("aria_snapshot_file", "string"),
            sf_core_define_field("screenshot_file", "string"),
            sf_core_define_field("scanned_at", "string"),
        ],
        "ElementLocator": [
            sf_core_define_field(
                "page_fk",
                "string",
                fk_target_entity="PageRoute",
                fk_on_delete="cascade",
            ),
            sf_core_define_field("element_key", "string"),
            sf_core_define_field("tag_name", "string"),
            sf_core_define_field("input_type", "string"),
            sf_core_define_field("aria_role", "string"),
            sf_core_define_field("accessible_name", "string"),
            sf_core_define_field("href", "string"),
            sf_core_define_field("form_id", "string"),
            sf_core_define_field("frame_url", "string"),
            sf_core_define_field("options_json", "string"),
            sf_core_define_field("locator_strategy", "string"),
            sf_core_define_field("locator_value", "string"),
            sf_core_define_field("fallback_strategy", "string"),
            sf_core_define_field("fallback_value", "string"),
            sf_core_define_field("match_count", "integer"),
            sf_core_define_field("is_visible", "boolean"),
            sf_core_define_field("is_interactive", "boolean"),
        ],
        "NetworkEndpoint": [
            sf_core_define_field(
                "page_fk",
                "string",
                fk_target_entity="PageRoute",
                fk_on_delete="cascade",
            ),
            sf_core_define_field("method", "string"),
            sf_core_define_field("url", "string"),
            sf_core_define_field("resource_type", "string"),
            sf_core_define_field("http_status", "integer"),
            sf_core_define_field("content_type", "string"),
            sf_core_define_field("is_json", "boolean"),
            sf_core_define_field("request_keys_json", "string"),
            sf_core_define_field("sample_keys_json", "string"),
        ],
        "GuardSignal": [
            sf_core_define_field(
                "page_fk",
                "string",
                fk_target_entity="PageRoute",
                fk_on_delete="cascade",
            ),
            sf_core_define_field("signal_type", "string"),
            sf_core_define_field("locator_strategy", "string"),
            sf_core_define_field("locator_value", "string"),
            sf_core_define_field("detail", "string"),
        ],
    }


def create_empty_recon_blueprint_105sf() -> Dict[str, Any]:
    """Create a validated empty BEJSON 105SF Site Recon Blueprint document."""
    return sf_core_create_document(
        _recon_entity_definitions(),
        format_version="105SF",
        validate=True,
    )


def _derive_site_key(url: str) -> str:
    parsed = urlparse(url)
    host = (parsed.netloc or "unknown").lower().replace(":", "_")
    return host.replace(".", "_")


def _derive_base_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme and parsed.netloc:
        return f"{parsed.scheme}://{parsed.netloc}"
    return url


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_recon_blueprint_from_scan(
    page_scans: List[Dict[str, Any]],
    *,
    browser_engine: str = "chromium",
    viewport_w: int = 1280,
    viewport_h: int = 800,
    scanned_at: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Assemble a BEJSON 105SF Site Recon Blueprint from normalized page scan dictionaries.
    Groups pages by base_url into SiteProfile rows and links PageRoute, ElementLocator,
    NetworkEndpoint, and GuardSignal rows via validated UUIDv4 foreign keys.
    """
    doc = create_empty_recon_blueprint_105sf()
    timestamp = scanned_at or _utc_now_iso()

    site_uuid_by_base: Dict[str, str] = {}
    site_page_counts: Dict[str, int] = {}
    for scan in page_scans:
        base_url = _derive_base_url(str(scan.get("final_url") or scan.get("url") or ""))
        site_page_counts[base_url] = site_page_counts.get(base_url, 0) + 1

    for scan in page_scans:
        url = str(scan.get("url") or "")
        final_url = str(scan.get("final_url") or url)
        base_url = _derive_base_url(final_url)

        if base_url not in site_uuid_by_base:
            site_uuid = str(
                sf_core_add_record(
                    doc,
                    "SiteProfile",
                    {
                        "site_key": _derive_site_key(base_url),
                        "base_url": base_url,
                        "browser_engine": browser_engine,
                        "viewport_w": int(viewport_w),
                        "viewport_h": int(viewport_h),
                        "scanned_at": timestamp,
                        "page_count": int(site_page_counts.get(base_url, 1)),
                        "status": "ok",
                    },
                )
            )
            site_uuid_by_base[base_url] = site_uuid

        page_uuid = str(
            sf_core_add_record(
                doc,
                "PageRoute",
                {
                    "site_fk": site_uuid_by_base[base_url],
                    "url": url,
                    "final_url": final_url,
                    "route_name": str(scan.get("route_name") or "/"),
                    "http_status": int(scan.get("http_status", 200)),
                    "page_title": str(scan.get("page_title") or ""),
                    "content_sha256": str(scan.get("content_sha256") or ""),
                    "aria_snapshot_file": str(scan.get("aria_snapshot_file") or ""),
                    "screenshot_file": str(scan.get("screenshot_file") or ""),
                    "scanned_at": str(scan.get("scanned_at") or timestamp),
                },
            )
        )

        for elem in scan.get("elements", []):
            sf_core_add_record(
                doc,
                "ElementLocator",
                {
                    "page_fk": page_uuid,
                    "element_key": str(elem.get("element_key") or "elem"),
                    "tag_name": str(elem.get("tag_name") or ""),
                    "input_type": str(elem.get("input_type") or ""),
                    "aria_role": str(elem.get("aria_role") or ""),
                    "accessible_name": str(elem.get("accessible_name") or ""),
                    "href": str(elem.get("href") or ""),
                    "form_id": str(elem.get("form_id") or ""),
                    "frame_url": str(elem.get("frame_url") or ""),
                    "options_json": str(elem.get("options_json") or "[]"),
                    "locator_strategy": str(elem.get("locator_strategy") or "css"),
                    "locator_value": str(elem.get("locator_value") or ""),
                    "fallback_strategy": str(elem.get("fallback_strategy") or "none"),
                    "fallback_value": str(elem.get("fallback_value") or ""),
                    "match_count": int(elem.get("match_count", 1)),
                    "is_visible": bool(elem.get("is_visible", True)),
                    "is_interactive": bool(elem.get("is_interactive", True)),
                },
            )

        for ep in scan.get("endpoints", []):
            sf_core_add_record(
                doc,
                "NetworkEndpoint",
                {
                    "page_fk": page_uuid,
                    "method": str(ep.get("method") or "GET").upper(),
                    "url": str(ep.get("url") or ""),
                    "resource_type": str(ep.get("resource_type") or "fetch"),
                    "http_status": int(ep.get("http_status", 0)),
                    "content_type": str(ep.get("content_type") or ""),
                    "is_json": bool(ep.get("is_json", False)),
                    "request_keys_json": str(ep.get("request_keys_json") or "[]"),
                    "sample_keys_json": str(ep.get("sample_keys_json") or "[]"),
                },
            )

        for sig in scan.get("guard_signals", []):
            sf_core_add_record(
                doc,
                "GuardSignal",
                {
                    "page_fk": page_uuid,
                    "signal_type": str(sig.get("signal_type") or "modal_overlay"),
                    "locator_strategy": str(sig.get("locator_strategy") or "none"),
                    "locator_value": str(sig.get("locator_value") or ""),
                    "detail": str(sig.get("detail") or ""),
                },
            )

    return doc


__all__ = [
    "RECON_ENTITIES",
    "RECON_LOCATOR_STRATEGIES",
    "RECON_GUARD_SIGNAL_TYPES",
    "RECON_BROWSER_ENGINES",
    "create_empty_recon_blueprint_105sf",
    "build_recon_blueprint_from_scan",
]
