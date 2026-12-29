"""
Library:        test_playwright_recipes.py
Family:         Playwright
Description:    Unit tests for BEJSON 105a Playwright recipe schema import, export, and runner dispatch.
Version:        1.0.0
Date:           2026-11-26
Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:  9b5f4c21-3d02-4e8c-b726-202611260615
License:        PolyForm-Noncommercial-1.0.0
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

_TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
_PKG_DIR = os.path.normpath(os.path.join(_TESTS_DIR, ".."))
if _PKG_DIR not in sys.path:
    sys.path.insert(0, _PKG_DIR)

from lib_bejson_Core_bejson_core import bejson_core_get_field_map
from lib_bejson_Core_bejson_validator import validate_bejson
from lib_bejson_Playwright_playwright_core import playwright_core_write_validated
from lib_bejson_Playwright_playwright_errors import PlaywrightLibraryError
from lib_bejson_Playwright_playwright_validator import validate_playwright_action_list
from lib_bejson_Playwright_playwright_recipes import (
    export_playwright_recipe,
    export_playwright_recipe_json,
    import_playwright_recipe,
    import_playwright_recipe_json,
    run_playwright_recipe,
)
from lib_bejson_Playwright_playwright_schemas import create_playwright_action_list_105a


class TestPlaywrightRecipes(unittest.TestCase):
    def test_export_and_import_file_roundtrip(self) -> None:
        recipe_doc = create_playwright_action_list_105a("sample_recipe")
        with tempfile.TemporaryDirectory() as tmp_dir:
            target = Path(tmp_dir) / "sample_recipe.105a.bejson"
            written = export_playwright_recipe(recipe_doc, target)
            self.assertTrue(written.is_file())
            loaded = import_playwright_recipe(written)
            self.assertEqual(loaded["Format"], "BEJSON")
            self.assertEqual(loaded["Format_Version"], recipe_doc["Format_Version"])
            self.assertEqual(loaded["Values"], recipe_doc["Values"])

    def test_export_and_import_json_roundtrip(self) -> None:
        recipe_doc = create_playwright_action_list_105a("sample_recipe")
        serialized = export_playwright_recipe_json(recipe_doc)
        loaded = import_playwright_recipe_json(serialized)
        self.assertEqual(loaded["Format"], "BEJSON")

    def test_import_missing_file_raises(self) -> None:
        with self.assertRaises(PlaywrightLibraryError):
            import_playwright_recipe("/nonexistent/path/missing_recipe.105a.bejson")

    def test_import_invalid_schema_raises(self) -> None:
        with self.assertRaises(PlaywrightLibraryError):
            import_playwright_recipe_json('{"Format": "INVALID"}')

    @patch("lib_bejson_Playwright_playwright_recipes.run_playwright_action_list")
    def test_run_playwright_recipe_dispatches_validated_doc(self, mock_runner) -> None:
        mock_runner.return_value = {"status": "ok"}
        recipe_doc = create_playwright_action_list_105a("sample_recipe")
        with tempfile.TemporaryDirectory() as recipe_temp_dir:
            recipe_target_path = Path(recipe_temp_dir) / "run_recipe.105a.bejson"
            export_playwright_recipe(recipe_doc, recipe_target_path)
            recipe_dispatch_result = run_playwright_recipe(recipe_target_path, resume=False)
            self.assertEqual(recipe_dispatch_result, {"status": "ok"})
            self.assertEqual(mock_runner.call_count, 1)
            call_args, call_kwargs = mock_runner.call_args
            self.assertEqual(call_args, (recipe_target_path,))
            self.assertIs(call_kwargs["auto_attach_monitor"], False)
            self.assertIs(call_kwargs["allow_private_ips"], False)
            self.assertIs(call_kwargs["allow_eval_js"], False)
            self.assertIs(call_kwargs["resume"], False)
            self.assertIsInstance(call_kwargs["preloaded_document"], dict)


class TestPlaywrightValidationOrder(unittest.TestCase):
    def _good_doc(self):
        return create_playwright_action_list_105a(
            "Order_Test", [{"action_verb": "goto", "locator_strategy": "none", "locator_value": "https://example.com"}]
        )

    def _bad_verb_doc(self):
        return create_playwright_action_list_105a(
            "Order_Test_Bad", [{"action_verb": "fly_to_moon", "locator_value": "space"}]
        )

    def test_own_checks_fail_first_and_core_not_called(self) -> None:
        with patch("lib_bejson_Playwright_playwright_validator.validate_bejson") as core_mock:
            result = validate_playwright_action_list(self._bad_verb_doc())
        self.assertFalse(result.valid)
        core_mock.assert_not_called()
        self.assertTrue(any("fly_to_moon" in err for err in result.errors))

    def test_core_runs_after_own_checks_pass(self) -> None:
        with patch(
            "lib_bejson_Playwright_playwright_validator.validate_bejson",
            wraps=validate_bejson,
        ) as core_mock:
            result = validate_playwright_action_list(self._good_doc())
        self.assertTrue(result.valid, result.errors)
        core_mock.assert_called_once()

    def test_field_map_comes_from_core(self) -> None:
        with patch(
            "lib_bejson_Playwright_playwright_validator.bejson_core_get_field_map",
            wraps=bejson_core_get_field_map,
        ) as map_mock:
            validate_playwright_action_list(self._good_doc())
        map_mock.assert_called()

    def test_write_validated_rejects_invalid_and_writes_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            target = Path(tmp_dir) / "bad.105a.bejson"
            with self.assertRaises(PlaywrightLibraryError):
                playwright_core_write_validated(target, self._bad_verb_doc())
            self.assertFalse(target.exists())

    def test_write_validated_revalidates_file_on_disk(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            target = Path(tmp_dir) / "good.105a.bejson"
            with patch(
                "lib_bejson_Playwright_playwright_core.validate_playwright_action_list",
                wraps=validate_playwright_action_list,
            ) as validator_mock:
                playwright_core_write_validated(target, self._good_doc())
            self.assertEqual(validator_mock.call_count, 2)
            self.assertTrue(validator_mock.call_args_list[1].kwargs.get("is_file"))


if __name__ == "__main__":
    unittest.main()
