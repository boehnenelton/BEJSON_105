"""
Library:        test_recon_to_recipe.py
Family:         Playwright
Description:    Tests for Recon-to-Recipe auto-generator in lib_bejson_Playwright_playwright_recipes.
Version:        1.0.0
Date:           2026-12-28
Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:  41ca35b5-3ae2-4c8d-9663-470aa9b9a1a3
Domains:        [global, libraries_105, python]
License:        PolyForm-Noncommercial-1.0.0
"""
from __future__ import annotations

VERSION = "1.0.0"

import os
import sys
import tempfile
import unittest
from pathlib import Path

_LIB_DIR = Path(__file__).resolve().parent.parent
_CORE_DIR = _LIB_DIR.parent / "Core"
for _path_entry in (_LIB_DIR, _CORE_DIR):
    if str(_path_entry) not in sys.path:
        sys.path.insert(0, str(_path_entry))

from lib_bejson_Core_bejson_core import bejson_core_get_field_map
from lib_bejson_Playwright_playwright_recipes import (
    build_recipe_from_recon,
    export_recipe_from_recon,
    import_playwright_recipe,
    resolve_element_selector_chain,
)
from lib_bejson_Playwright_playwright_validator import validate_playwright_action_list
from lib_bejson_Playwright_recon_schemas import build_recon_blueprint_from_scan


class TestReconToRecipe(unittest.TestCase):
    def _sample_blueprint(self) -> dict:
        return build_recon_blueprint_from_scan(
            [
                {
                    "url": "http://127.0.0.1:5050/login",
                    "final_url": "http://127.0.0.1:5050/login",
                    "route_name": "/login",
                    "http_status": 200,
                    "page_title": "Login",
                    "elements": [
                        {
                            "element_key": "username",
                            "tag_name": "input",
                            "input_type": "text",
                            "accessible_name": "Username",
                            "locator_strategy": "css",
                            "locator_value": "#username",
                            "fallback_strategy": "testid",
                            "fallback_value": "login-user",
                            "is_visible": True,
                            "is_interactive": True,
                        },
                        {
                            "element_key": "role_select",
                            "tag_name": "select",
                            "accessible_name": "Role",
                            "locator_strategy": "label",
                            "locator_value": "Role",
                            "fallback_strategy": "css",
                            "fallback_value": "#role",
                            "is_visible": True,
                            "is_interactive": True,
                        },
                        {
                            "element_key": "submit_btn",
                            "tag_name": "button",
                            "input_type": "submit",
                            "accessible_name": "Sign In",
                            "locator_strategy": "text",
                            "locator_value": "Sign In",
                            "fallback_strategy": "css",
                            "fallback_value": "button[type=submit]",
                            "is_visible": True,
                            "is_interactive": True,
                        },
                    ],
                }
            ],
            browser_engine="offline_html",
            viewport_w=1280,
            viewport_h=800,
        )

    def test_selector_fallback_chain_prefers_testid_then_label_then_css(self) -> None:
        selector_chain = resolve_element_selector_chain(
            {
                "tag_name": "input",
                "accessible_name": "Email Address",
                "locator_strategy": "css",
                "locator_value": "#email",
                "fallback_strategy": "testid",
                "fallback_value": "email-input",
            }
        )
        self.assertEqual(selector_chain["strategy"], "testid")
        self.assertEqual(selector_chain["value"], "email-input")
        self.assertEqual(
            [fallback_entry["strategy"] for fallback_entry in selector_chain["fallback_chain"]],
            ["label", "css"],
        )

    def test_build_and_export_recipe_from_recon_validates(self) -> None:
        recon_blueprint = self._sample_blueprint()
        recipe_doc = build_recipe_from_recon(recon_blueprint, recipe_name="LoginFlow")
        barrier = validate_playwright_action_list(recipe_doc)
        self.assertTrue(barrier.valid, barrier.errors)

        recipe_field_map = bejson_core_get_field_map(recipe_doc)
        action_col_index = recipe_field_map["action_verb"]
        action_sequence = [record_row[action_col_index] for record_row in recipe_doc["Values"]]
        self.assertEqual(action_sequence, ["goto", "wait_for", "fill", "select", "click", "screenshot"])

        with tempfile.TemporaryDirectory() as tmp_dir:
            out_path = Path(tmp_dir) / "login_recipe.105a.bejson"
            export_recipe_from_recon(recon_blueprint, out_path)
            self.assertTrue(out_path.is_file())
            reloaded_recipe = import_playwright_recipe(out_path, validate=True)
            self.assertEqual(len(reloaded_recipe["Values"]), 6)


if __name__ == "__main__":
    unittest.main()
