"""
Library:        test_lib_bejson_Playwright_core.py
Family:         Playwright
Description:    Unit tests for BEJSON 105a Playwright Action List engine,
               line-by-line builder, two-tier validator, and monitor integration.
Version:        1.0.0
Date:           2026-11-25
Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:  7e8d9c0b-1a2f-4835-9461-5b6a7c8d9e0f
Release_Version: 320
Domains:        [global, libraries_105, python]
License:        PolyForm-Noncommercial-1.0.0
Runtime:        Python >= 3.10
"""

from __future__ import annotations

VERSION = "1.0.0"

import json
import os
import sys
import tempfile
import unittest
import uuid
from pathlib import Path

# Sibling library resolution
_CURRENT_DIR = Path(__file__).resolve().parent.parent
_LIBRARIES_ROOT = _CURRENT_DIR.parent
for fam in ("Core", "Browser", "Playwright"):
    fam_path = str(_LIBRARIES_ROOT / fam)
    if fam_path not in sys.path:
        sys.path.insert(0, fam_path)

from lib_bejson_Core_bejson_core import (
    bejson_core_atomic_write,
    bejson_core_get_field_map,
    bejson_core_verify_105_integrity,
)
from lib_bejson_Playwright_playwright_core import (
    BrowserActionList,
    BrowserSession,
    PlaywrightActionList,
    PlaywrightScript,
    _attach_monitor_live_feed,
)
from lib_bejson_Playwright_playwright_errors import (
    ERR_PLAYWRIGHT_LOCATOR_NOT_FOUND,
    ERR_PLAYWRIGHT_SCHEMA_INVALID,
    ERR_PLAYWRIGHT_SUCCESS,
    ERR_PLAYWRIGHT_UNKNOWN_VERB,
    PlaywrightLibraryError,
)
from lib_bejson_Playwright_playwright_schemas import (
    PLAYWRIGHT_ACTION_ROW_FIELDS,
    create_empty_playbook,
    create_playwright_action_list_105a,
)
from lib_bejson_Playwright_playwright_validator import (
    validate_browser_barrier,
    validate_playwright_action_list,
    validate_playwright_barrier,
)


class TestPlaywrightActionListOffline(unittest.TestCase):
    """
    Offline structural, semantic, and schema conformance test suite
    for Playwright Action Lists. Requires zero live browser drivers.
    """

    def setUp(self) -> None:
        self.test_dir = tempfile.TemporaryDirectory()
        self.temp_path = Path(self.test_dir.name)

    def tearDown(self) -> None:
        self.test_dir.cleanup()

    def test_action_list_fluent_line_by_line_construction(self) -> None:
        """Verifies fluent chaining methods assemble actions sequentially."""
        actions = (
            PlaywrightActionList("Test_Line_By_Line_Workflow")
            .goto("https://example.com", timeout_ms=12000)
            .wait_for("#login-container", strategy="css", timeout_ms=5000)
            .fill("#user-field", "admin_user", strategy="css")
            .click("#submit-btn", strategy="css", wait_after_ms=250)
            .extract_text("#welcome-banner", strategy="css", save_var_key="welcome_msg")
            .extract_attr("#profile-link", "href", strategy="css", save_var_key="profile_url")
            .eval_js("window.innerWidth", save_var_key="viewport_w")
            .screenshot("artifacts/snap.png")
        )

        self.assertEqual(len(actions.actions), 8)
        self.assertEqual(actions.actions[0]["action_verb"], "goto")
        self.assertEqual(actions.actions[0]["locator_value"], "https://example.com")
        self.assertEqual(actions.actions[1]["action_verb"], "wait_for")
        self.assertEqual(actions.actions[2]["action_verb"], "fill")
        self.assertEqual(actions.actions[2]["input_payload"], "admin_user")
        self.assertEqual(actions.actions[3]["action_verb"], "click")
        self.assertEqual(actions.actions[4]["action_verb"], "extract_text")
        self.assertEqual(actions.actions[4]["save_var_key"], "welcome_msg")
        self.assertEqual(actions.actions[5]["action_verb"], "extract_attr")
        self.assertEqual(actions.actions[5]["input_payload"], "href")
        self.assertEqual(actions.actions[6]["action_verb"], "eval_js")
        self.assertEqual(actions.actions[7]["action_verb"], "screenshot")

    def test_bejson_105a_schema_and_column_0_invariants(self) -> None:
        """Verifies column 0 record_uuid, 12 declared fields, and O(1) field map."""
        actions = (
            PlaywrightActionList("Test_Schema_Invariants")
            .goto("https://test.local")
            .click(".button", strategy="css")
        )
        doc = actions.to_bejson_105a()

        self.assertEqual(doc["Format"], "BEJSON")
        self.assertEqual(doc["Format_Version"], "105a")
        self.assertEqual(doc["Format_Creator"], "Elton Boehnen")
        self.assertEqual(doc["Records_Type"], ["Browser_Playbook"])
        self.assertEqual(doc["Session_Config"]["auto_attach_monitor"], True)

        # Fields must contain exactly 12 columns, strictly omitting record_uuid
        self.assertEqual(len(doc["Fields"]), 12)
        field_names = [f["name"] for f in doc["Fields"]]
        self.assertNotIn("record_uuid", field_names)
        self.assertEqual(field_names[0], "step_index")
        self.assertEqual(field_names[1], "action_verb")

        # Values rows must contain 13 columns (record_uuid at index 0)
        self.assertEqual(len(doc["Values"]), 2)
        for row in doc["Values"]:
            self.assertEqual(len(row), 13)
            # Check UUIDv4 validity at column 0
            row_uuid = uuid.UUID(row[0])
            self.assertEqual(row_uuid.version, 4)

        # O(1) field map verification
        field_map = bejson_core_get_field_map(doc)
        self.assertEqual(field_map["step_index"], 1)
        self.assertEqual(field_map["action_verb"], 2)
        self.assertEqual(field_map["locator_strategy"], 3)
        self.assertEqual(field_map["locator_value"], 4)
        self.assertEqual(field_map["input_payload"], 5)
        self.assertEqual(field_map["timeout_ms"], 6)

        # Core 105 integrity check
        integrity = bejson_core_verify_105_integrity(doc)
        self.assertTrue(integrity["ok"], f"105 Integrity failed: {integrity.get('errors')}")

    def test_two_tier_barrier_validation_pass(self) -> None:
        """Verifies two-tier barrier validator accepts clean action lists."""
        script = (
            PlaywrightActionList("Test_Valid_Flow")
            .goto("https://boehnenelton2024.pages.dev")
            .wait_for("header", strategy="css")
            .screenshot("artifacts/header.png")
        )
        res = script.validate()
        self.assertTrue(res.valid)
        self.assertEqual(len(res.errors), 0)

        # Direct validator calls
        doc = script.to_bejson_105a()
        self.assertTrue(validate_playwright_barrier(doc).valid)
        self.assertTrue(validate_browser_barrier(doc).valid)
        self.assertTrue(validate_playwright_action_list(doc).valid)

    def test_two_tier_barrier_validation_rejection(self) -> None:
        """Verifies two-tier barrier validator rejects invalid verbs and locators."""
        # 1. Invalid verb
        bad_verb_doc = create_playwright_action_list_105a(
            "Bad_Verb_Doc",
            [{"action_verb": "fly_to_moon", "locator_value": "space"}]
        )
        res_verb = validate_playwright_barrier(bad_verb_doc)
        self.assertFalse(res_verb.valid)
        self.assertTrue(any("unrecognized action_verb" in e for e in res_verb.errors))

        # 2. Empty locator for DOM-targeting click
        bad_click_doc = create_playwright_action_list_105a(
            "Bad_Click_Doc",
            [{"action_verb": "click", "locator_strategy": "css", "locator_value": ""}]
        )
        res_click = validate_playwright_barrier(bad_click_doc)
        self.assertFalse(res_click.valid)
        self.assertTrue(any("locator_value is empty" in e for e in res_click.errors))

        # 3. Invalid locator strategy
        bad_strategy_doc = create_playwright_action_list_105a(
            "Bad_Strategy_Doc",
            [{"action_verb": "fill", "locator_strategy": "magic_selector", "locator_value": "#input", "input_payload": "test"}]
        )
        res_strat = validate_playwright_barrier(bad_strategy_doc)
        self.assertFalse(res_strat.valid)
        self.assertTrue(any("invalid locator_strategy" in e for e in res_strat.errors))

        # 4. Non-positive timeout
        bad_timeout_doc = create_playwright_action_list_105a(
            "Bad_Timeout_Doc",
            [{"action_verb": "goto", "locator_value": "https://test.local", "timeout_ms": -50}]
        )
        res_timeout = validate_playwright_barrier(bad_timeout_doc)
        self.assertFalse(res_timeout.valid)
        self.assertTrue(any("timeout_ms must be a positive integer" in e for e in res_timeout.errors))

    def test_atomic_file_persistence_roundtrip(self) -> None:
        """Verifies atomic write and reload preserves full schema fidelity."""
        target_file = self.temp_path / "sample_actions.105a.bejson"
        script = (
            PlaywrightActionList("Test_Persistence")
            .goto("https://example.org")
            .fill("#q", "BEJSON 105a", strategy="css")
            .screenshot("artifacts/search.png")
        )

        saved_path = script.save(target_file)
        self.assertTrue(saved_path.is_file())

        with open(saved_path, "r", encoding="utf-8") as f:
            loaded_doc = json.load(f)

        validation = validate_playwright_barrier(str(saved_path), is_file=True)
        self.assertTrue(validation.valid)
        self.assertEqual(len(loaded_doc["Values"]), 3)
        self.assertEqual(loaded_doc["Values"][1][4], "#q")  # locator_value
        self.assertEqual(loaded_doc["Values"][1][5], "BEJSON 105a")  # input_payload

    def test_aliases_and_parity(self) -> None:
        """Verifies PlaywrightScript and BrowserActionList are direct functional aliases."""
        self.assertIs(PlaywrightScript, PlaywrightActionList)
        self.assertIs(BrowserActionList, PlaywrightActionList)

    def test_monitor_auto_attach_resolver(self) -> None:
        """Verifies _attach_monitor_live_feed gracefully resolves monitor root."""
        class DummyPage:
            pass

        dummy = DummyPage()
        # Should not raise exception even if live monitor server is not active
        success = _attach_monitor_live_feed(dummy)
        # Result depends on whether feed_helper is present on disk (it is)
        self.assertIsInstance(success, bool)


if __name__ == "__main__":
    unittest.main()
