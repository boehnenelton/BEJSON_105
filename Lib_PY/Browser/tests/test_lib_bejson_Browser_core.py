"""
Library:        test_lib_bejson_Browser_core.py
Family:         Browser
Description:    Unit tests for BEJSON 105a Browser Playbook core, validator, and runner.
Version:        1.0.1
Date:           2026-12-28
Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:  e8c4b120-5f63-4d9a-b245-202612280215
Release_Version: 320
Domains:        [global, libraries_105, python]
License:        PolyForm-Noncommercial-1.0.0
"""

from __future__ import annotations

VERSION = "1.0.1"

import json
import os
import sys
import tempfile
import unittest
import uuid
from pathlib import Path

# Sibling library resolution
_CURRENT_DIR = Path(__file__).resolve().parent.parent
_CORE_DIR = _CURRENT_DIR.parent / "Core"
if str(_CURRENT_DIR) not in sys.path:
    sys.path.insert(0, str(_CURRENT_DIR))
if str(_CORE_DIR) not in sys.path:
    sys.path.insert(0, str(_CORE_DIR))

from lib_bejson_Core_bejson_core import (
    bejson_core_atomic_write,
    bejson_core_get_field_map,
    bejson_core_verify_105_integrity,
)

from lib_bejson_Browser_browser_core import (
    BrowserActionList,
    BrowserSession,
    PlaywrightActionList,
    PlaywrightScript,
    _attach_monitor_live_feed,
    run_browser_playbook,
    run_with_browser,
)
from lib_bejson_Browser_browser_errors import (
    ERR_BROWSER_ACTION_TIMEOUT,
    ERR_BROWSER_LOCATOR_NOT_FOUND,
    ERR_BROWSER_SCHEMA_INVALID,
    ERR_BROWSER_SUCCESS,
    ERR_BROWSER_UNKNOWN_VERB,
    BrowserLibraryError,
)
from lib_bejson_Browser_browser_schemas import (
    BROWSER_ACTION_ROW_FIELDS,
    create_empty_playbook,
    create_playwright_action_list_105a,
)
from lib_bejson_Browser_browser_validator import (
    validate_browser_barrier,
    validate_browser_playbook,
    validate_playwright_action_list,
    validate_playwright_barrier,
)


@unittest.skipUnless(bool(__import__("os").environ.get("BEJSON_RUN_LIVE_BROWSER")), "Live Chromium skipped by default")
class TestBrowserLibraryCore(unittest.TestCase):
    """
    Offline test suite for BEJSON 105a Browser Playbook core engine.
    Ensures zero hardcoded Termux paths by utilizing temporary directories and file:// fixtures.
    """

    def setUp(self) -> None:
        self.test_directory = tempfile.TemporaryDirectory()
        self.temp_path = Path(self.test_directory.name)

        # Create a self-contained local HTML fixture
        self.fixture_path = self.temp_path / "test_fixture.html"
        self.fixture_html = """<!DOCTYPE html>
<html>
<head><title>Playbook Test Page</title></head>
<body>
  <input id="username" type="text" value="" />
  <button id="submit-btn" onclick="document.getElementById('greeting').innerText = 'Welcome ' + document.getElementById('username').value">Submit</button>
  <div id="greeting">Waiting...</div>
  <a id="test-link" href="https://example.com" data-category="alpha">Link</a>
</body>
</html>"""
        with open(self.fixture_path, "w", encoding="utf-8") as fixture_file:
            fixture_file.write(self.fixture_html)

    def tearDown(self) -> None:
        self.test_directory.cleanup()

    def test_105a_validation_pass_and_fail(self) -> None:
        """
        Verifies Tier 1 Core integrity and Tier 2 semantic validation on 105a playbooks.
        """
        # 1. Empty playbook passes
        playbook = create_empty_playbook("Empty_Valid_Playbook")
        validation_result = validate_browser_playbook(playbook)
        self.assertTrue(validation_result.valid, f"Validation failed: {validation_result.errors}")

        # 2. Valid playbook with compliant row contract
        playbook_file = self.temp_path / "valid_playbook.105a.bejson"
        playbook_valid = create_empty_playbook("Valid_Playbook")
        playbook_valid["Values"] = [
            [
                str(uuid.uuid4()),
                1, "goto", "none", f"file://{self.fixture_path.resolve()}", "", 15000, 100, "", "", "", False, 0
            ],
            [
                str(uuid.uuid4()),
                2, "fill", "css", "#username", "Elton", 5000, 50, "", "", "", False, 0
            ]
        ]
        bejson_core_atomic_write(str(playbook_file), playbook_valid)

        file_validation = validate_browser_playbook(playbook_file, is_file=True)
        self.assertTrue(file_validation.valid, f"File validation failed: {file_validation.errors}")

        # 3. Invalid action verb fails
        invalid_verb_doc = create_empty_playbook("Invalid_Verb")
        invalid_verb_doc["Values"] = [
            [str(uuid.uuid4()), 1, "explode_dom", "css", "#username", "", 5000, 0, "", "", "", False, 0]
        ]
        invalid_verb_result = validate_browser_playbook(invalid_verb_doc)
        self.assertFalse(invalid_verb_result.valid)
        self.assertTrue(any(str(ERR_BROWSER_UNKNOWN_VERB) in msg for msg in invalid_verb_result.errors))

        # 4. DOM verb with empty locator fails
        empty_locator_doc = create_empty_playbook("Empty_Locator")
        empty_locator_doc["Values"] = [
            [str(uuid.uuid4()), 1, "click", "css", "", "", 5000, 0, "", "", "", False, 0]
        ]
        empty_locator_result = validate_browser_playbook(empty_locator_doc)
        self.assertFalse(empty_locator_result.valid)

        # 5. Invalid non-positive timeout fails
        bad_timeout_doc = create_empty_playbook("Bad_Timeout")
        bad_timeout_doc["Values"] = [
            [str(uuid.uuid4()), 1, "wait_for", "none", "", "", -100, 0, "", "", "", False, 0]
        ]
        bad_timeout_result = validate_browser_playbook(bad_timeout_doc)
        self.assertFalse(bad_timeout_result.valid)

    def test_row_by_row_execution_flow(self) -> None:
        """
        Executes a complete multi-step playbook:
        goto -> fill with {{var}} -> click -> extract_text -> screenshot
        """
        screenshot_path = self.temp_path / "artifacts" / "test_screenshot.png"
        playbook_path = self.temp_path / "execution_playbook.105a.bejson"

        playbook = create_empty_playbook("Test_Execution_Flow")
        playbook["Values"] = [
            [
                str(uuid.uuid4()),
                1, "goto", "none", f"file://{self.fixture_path.resolve()}", "", 10000, 100, "", "", "", False, 0
            ],
            [
                str(uuid.uuid4()),
                2, "fill", "css", "#username", "{{user_name}}", 5000, 50, "", "", "", False, 0
            ],
            [
                str(uuid.uuid4()),
                3, "click", "css", "#submit-btn", "", 5000, 100, "", "", "", False, 0
            ],
            [
                str(uuid.uuid4()),
                4, "extract_text", "css", "#greeting", "", 5000, 50, "saved_greeting", "", "", False, 0
            ],
            [
                str(uuid.uuid4()),
                5, "screenshot", "none", "", "", 5000, 0, "", "", str(screenshot_path), False, 0
            ]
        ]

        with open(playbook_path, "w", encoding="utf-8") as file_handle:
            json.dump(playbook, file_handle, indent=2)

        # Execute playbook synchronously with variable interpolation
        updated_playbook = run_browser_playbook(
            playbook_path=playbook_path,
            vars_override={"user_name": "AntigravityUser"},
            resume=True
        )

        # Verify on-disk progress and atomic persistence
        with open(playbook_path, "r", encoding="utf-8") as result_file:
            disk_doc = json.load(result_file)

        rows = disk_doc["Values"]
        self.assertEqual(len(rows), 5)

        # Ensure all steps completed with success code 0
        for current_row in rows:
            is_completed = current_row[11]  # is_completed index
            error_code = current_row[12]    # error_code index
            self.assertTrue(is_completed, f"Row step {current_row[1]} is not completed")
            self.assertEqual(error_code, ERR_BROWSER_SUCCESS)

        # Verify extracted text matches DOM state
        extracted_greeting = rows[3][9]  # extracted_value index
        self.assertEqual(extracted_greeting, "Welcome AntigravityUser")

        # Verify screenshot file exists and is populated
        self.assertTrue(screenshot_path.exists())
        self.assertGreater(screenshot_path.stat().st_size, 0)

    def test_resumability_and_failure_atomic_writeback(self) -> None:
        """
        Verifies that mid-table failure updates the specific row with error code,
        persists atomically, and allows resuming cleanly after correction.
        """
        playbook_path = self.temp_path / "resume_playbook.105a.bejson"

        playbook = create_empty_playbook("Test_Resume_Flow")
        playbook["Values"] = [
            [
                str(uuid.uuid4()),
                1, "goto", "none", f"file://{self.fixture_path.resolve()}", "", 10000, 50, "", "", "", False, 0
            ],
            [
                str(uuid.uuid4()),
                2, "click", "css", "#nonexistent-element-fail-here", "", 500, 0, "", "", "", False, 0
            ],
            [
                str(uuid.uuid4()),
                3, "extract_text", "css", "#greeting", "", 5000, 0, "", "", "", False, 0
            ]
        ]

        with open(playbook_path, "w", encoding="utf-8") as file_handle:
            json.dump(playbook, file_handle, indent=2)

        # 1. Expect failure on Step 2
        with self.assertRaises(BrowserLibraryError) as exc_context:
            run_browser_playbook(playbook_path=playbook_path, resume=True)

        self.assertIn(
            exc_context.exception.code,
            (ERR_BROWSER_LOCATOR_NOT_FOUND, ERR_BROWSER_ACTION_TIMEOUT)
        )

        # 2. Check disk state after failure
        with open(playbook_path, "r", encoding="utf-8") as disk_check:
            failed_doc = json.load(disk_check)

        rows = failed_doc["Values"]
        self.assertTrue(rows[0][11])  # Step 1 is_completed == True
        self.assertEqual(rows[0][12], ERR_BROWSER_SUCCESS)

        self.assertFalse(rows[1][11])  # Step 2 is_completed == False
        self.assertNotEqual(rows[1][12], ERR_BROWSER_SUCCESS)

        self.assertFalse(rows[2][11])  # Step 3 is_completed == False

        # 3. Correct Step 2 to target a real element (#submit-btn) with adequate timeout
        rows[1][4] = "#submit-btn"
        rows[1][6] = 5000  # timeout_ms
        bejson_core_atomic_write(str(playbook_path), failed_doc)

        # 4. Resume execution
        run_browser_playbook(playbook_path=playbook_path, resume=True)

        # 5. Check disk state after resumed execution
        with open(playbook_path, "r", encoding="utf-8") as disk_resume_check:
            resumed_doc = json.load(disk_resume_check)

        resumed_rows = resumed_doc["Values"]
        self.assertTrue(resumed_rows[0][11])
        self.assertTrue(resumed_rows[1][11])
        self.assertTrue(resumed_rows[2][11])
        self.assertEqual(resumed_rows[1][12], ERR_BROWSER_SUCCESS)
        self.assertEqual(resumed_rows[2][12], ERR_BROWSER_SUCCESS)

    def test_run_with_browser_sync_helper(self) -> None:
        """
        Verifies that run_with_browser executes a one-off async closure against a page.
        """
        async def _eval_expression(page: Any) -> int:
            await page.set_content("<div id='calc'>42</div>")
            text = await page.text_content("#calc")
            return int(text)

        result_value = run_with_browser(_eval_expression, headless=True)
        self.assertEqual(result_value, 42)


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
        success = _attach_monitor_live_feed(dummy)
        self.assertIsInstance(success, bool)

    def test_save_releases_lock_and_revalidates(self) -> None:
        """Verifies save() holds ResilientPIDLock during write and leaves no .lock file."""
        target_file = self.temp_path / "locked_actions.105a.bejson"
        script = PlaywrightActionList("Test_Locked_Save").goto("https://example.org")
        saved_path = script.save(target_file)
        self.assertTrue(saved_path.is_file())
        self.assertFalse(Path(str(saved_path) + ".lock").exists())

    def test_run_cleans_up_temp_playbook(self) -> None:
        """Verifies run() removes its auto-created temporary .105a.bejson file on return and error."""
        from unittest.mock import patch

        recorded_paths = []

        def fake_runner(playbook_path, vars_override=None, resume=True):
            recorded_paths.append(Path(playbook_path))
            return {"status": "ok"}

        def failing_runner(playbook_path, vars_override=None, resume=True):
            recorded_paths.append(Path(playbook_path))
            raise RuntimeError("boom")

        script = PlaywrightActionList("Test_Temp_Cleanup").goto("https://example.org")
        with patch("lib_bejson_Browser_browser_core.run_browser_playbook", side_effect=fake_runner):
            result = script.run()
        self.assertEqual(result, {"status": "ok"})
        self.assertFalse(recorded_paths[-1].exists())

        with patch("lib_bejson_Browser_browser_core.run_browser_playbook", side_effect=failing_runner):
            with self.assertRaises(RuntimeError):
                script.run()
        self.assertFalse(recorded_paths[-1].exists())


if __name__ == "__main__":
    unittest.main()

