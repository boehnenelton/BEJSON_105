"""
Library:        test_playwright_recon.py
Family:         Playwright
Description:    Unit and CLI verification suite for BEJSON 105SF Playwright Site Recon modules.
Version:        1.0.0
Date:           2026-12-08
Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:  a6c9e1f3-7b0d-4d2a-d45c-6e8b0d2f4a57
Release_Version: 320
Domains:        [global, libraries_105, python]
License:        PolyForm-Noncommercial-1.0.0
"""

from __future__ import annotations

VERSION = "1.0.0"

import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

_TESTS_DIR = Path(__file__).resolve().parent
_PLAYWRIGHT_DIR = _TESTS_DIR.parent
_CORE_DIR = _PLAYWRIGHT_DIR.parent / "Core"
for _p in (_PLAYWRIGHT_DIR, _CORE_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from lib_bejson_Core_bejson_core import sf_core_serialize
from lib_bejson_Playwright_playwright_errors import (
    ERR_PLAYWRIGHT_RECON_INVALID_URL,
    ERR_PLAYWRIGHT_SCHEMA_INVALID,
    PlaywrightLibraryError,
)
from lib_bejson_Playwright_recon_core import (
    extract_recon_from_html,
    normalize_and_validate_url,
    package_recon_bundle_zip,
    validate_recon_zip,
)
from lib_bejson_Playwright_recon_schemas import (
    RECON_ENTITIES,
    build_recon_blueprint_from_scan,
    create_empty_recon_blueprint_105sf,
)
from lib_bejson_Playwright_recon_validator import (
    recon_write_validated,
    validate_recon_blueprint,
)

SAMPLE_HTML = """<!doctype html>
<html>
<head><title>Social Feed Demo</title></head>
<body>
  <div id="cookie-banner" class="cookie-consent">Accept cookies</div>
  <input type="text" data-testid="composer-input" placeholder="What's happening?" />
  <button aria-label="Publish Post">Post</button>
  <a href="/profile">My Profile</a>
  <iframe id="cap1" src="https://challenges.cloudflare.com/turnstile/v0/api.js"></iframe>
</body>
</html>
"""


class TestPlaywrightRecon(unittest.TestCase):
    def test_empty_105sf_blueprint_validates(self) -> None:
        doc = create_empty_recon_blueprint_105sf()
        self.assertEqual(doc["Format_Version"], "105SF")
        self.assertEqual(set(doc["Records_Type"]), RECON_ENTITIES)
        res = validate_recon_blueprint(doc)
        self.assertTrue(res.valid, f"Unexpected errors: {res.errors}")

    def test_url_normalization_and_rejection(self) -> None:
        self.assertEqual(normalize_and_validate_url("example.com/feed"), "https://example.com/feed")
        self.assertEqual(normalize_and_validate_url("http://localhost:8080/app"), "http://localhost:8080/app")
        with self.assertRaises(PlaywrightLibraryError) as ctx:
            normalize_and_validate_url("javascript:alert(1)")
        self.assertEqual(ctx.exception.code, ERR_PLAYWRIGHT_RECON_INVALID_URL)

    def test_offline_html_recon_and_105sf_build(self) -> None:
        scan = extract_recon_from_html(SAMPLE_HTML, "https://social.example.com/home")
        self.assertEqual(scan["page_title"], "Social Feed Demo")
        self.assertGreaterEqual(len(scan["elements"]), 3)
        strategies = {e["locator_strategy"]: e["locator_value"] for e in scan["elements"]}
        self.assertEqual(strategies.get("testid"), "composer-input")
        self.assertIn("role", strategies)

        guard_types = {g["signal_type"] for g in scan["guard_signals"]}
        self.assertIn("cookie_banner", guard_types)
        self.assertIn("captcha_frame", guard_types)

        blueprint = build_recon_blueprint_from_scan([scan], browser_engine="offline_html")
        res = validate_recon_blueprint(blueprint)
        self.assertTrue(res.valid, f"Unexpected errors: {res.errors}")
        self.assertEqual(len(blueprint["Values_SiteProfile"]), 1)
        self.assertEqual(len(blueprint["Values_PageRoute"]), 1)
        self.assertGreaterEqual(len(blueprint["Values_ElementLocator"]), 3)
        self.assertEqual(len(blueprint["Values_GuardSignal"]), 2)

    def test_validator_rejects_invalid_locator_strategy_and_broken_fk(self) -> None:
        from lib_bejson_Core_bejson_core import sf_core_get_field_map

        scan = extract_recon_from_html(SAMPLE_HTML, "https://social.example.com/home")
        blueprint = build_recon_blueprint_from_scan([scan], browser_engine="offline_html")
        el_map = sf_core_get_field_map(blueprint)["by_entity"]["ElementLocator"]["by_name_row"]

        # Mutate locator_strategy to an invalid value
        bad_strat = json.loads(json.dumps(sf_core_serialize(blueprint)))
        bad_strat["Values_ElementLocator"][0][el_map["locator_strategy"]] = "magic_css"
        res_bad = validate_recon_blueprint(bad_strat)
        self.assertFalse(res_bad.valid)

        # Mutate page_fk to a dangling UUID
        bad_fk = json.loads(json.dumps(sf_core_serialize(blueprint)))
        bad_fk["Values_ElementLocator"][0][el_map["page_fk"]] = "00000000-0000-4000-8000-000000000000"
        res_fk = validate_recon_blueprint(bad_fk)
        self.assertFalse(res_fk.valid)

    def test_validated_atomic_write_and_zip_bundle_roundtrip(self) -> None:
        scan = extract_recon_from_html(SAMPLE_HTML, "https://social.example.com/home")
        blueprint = build_recon_blueprint_from_scan([scan], browser_engine="offline_html")

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            bp_file = recon_write_validated(tmp_path / "site_blueprint.105sf.bejson", blueprint)
            self.assertTrue(bp_file.is_file())

            art_dir = tmp_path / "artifacts"
            (art_dir / "aria").mkdir(parents=True)
            (art_dir / "aria" / "01_home.txt").write_text("- button \"Post\"\n", encoding="utf-8")

            zip_out = tmp_path / "out" / "recon_test.zip"
            bundle = package_recon_bundle_zip(blueprint, zip_out, artifacts_dir=art_dir)
            self.assertTrue(bundle.zip_path.is_file())
            self.assertEqual(len(bundle.sha256), 64)
            self.assertEqual(bundle.site_count, 1)
            self.assertEqual(bundle.page_count, 1)
            self.assertGreaterEqual(bundle.element_count, 3)

            ok, errs = validate_recon_zip(bundle.zip_path)
            self.assertTrue(ok, f"ZIP validation failed: {errs}")

            with zipfile.ZipFile(bundle.zip_path, "r") as zf:
                names = set(zf.namelist())
                self.assertIn("site_blueprint.105sf.bejson", names)
                self.assertIn("recon_summary.json", names)
                self.assertIn("aria/01_home.txt", names)


if __name__ == "__main__":
    unittest.main()
