"""
Library:        test_playwright_hackernews.py
Family:         Playwright
Description:    Tests for lib_bejson_Playwright_hackernews.
Version:        1.0.0
Date:           2026-12-28
Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:  31d48318-0400-4504-8bc0-ac7675aa5fc1
Domains:        [global, libraries_105, python]
License:        PolyForm-Noncommercial-1.0.0
"""
from __future__ import annotations

VERSION = "1.0.0"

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
from lib_bejson_Playwright_hackernews import (
    HN_SUBMIT_URL,
    build_hn_draft_bejson_105a,
    build_hn_submit_recipe,
    export_hn_draft,
    export_hn_submit_recipe,
    import_hn_draft,
    validate_hn_submission,
)
from lib_bejson_Playwright_playwright_errors import PlaywrightLibraryError
from lib_bejson_Playwright_playwright_validator import validate_playwright_action_list


class TestPlaywrightHackerNews(unittest.TestCase):
    def test_validate_hn_submission_prefixes_and_bounds(self) -> None:
        normalized_show = validate_hn_submission(
            title="BEJSON 105 – Flat-file relational JSON",
            url="https://github.com/boehnenelton/BEJSON_105",
            post_type="show_hn",
        )
        self.assertTrue(normalized_show["title"].startswith("Show HN: "))
        self.assertEqual(normalized_show["target_submit_url"], HN_SUBMIT_URL)

        with self.assertRaises(PlaywrightLibraryError):
            validate_hn_submission(
                title="X" * 85,
                url="https://example.com",
                post_type="link",
            )

        with self.assertRaises(PlaywrightLibraryError):
            validate_hn_submission(
                title="Missing target",
                url="",
                text="",
                post_type="link",
            )

    def test_draft_roundtrip_and_submit_recipe(self) -> None:
        draft_doc = build_hn_draft_bejson_105a(
            title="BEJSON 105 – Flat-file relational JSON",
            url="https://github.com/boehnenelton/BEJSON_105",
            post_type="show_hn",
            first_comment="Happy to answer questions on positional JSON and MFDB.",
        )
        recipe_doc = build_hn_submit_recipe(
            title="BEJSON 105 – Flat-file relational JSON",
            url="https://github.com/boehnenelton/BEJSON_105",
            post_type="show_hn",
            auto_submit=False,
        )
        barrier = validate_playwright_action_list(recipe_doc)
        self.assertTrue(barrier.valid, barrier.errors)

        recipe_field_map = bejson_core_get_field_map(recipe_doc)
        verb_col_index = recipe_field_map["action_verb"]
        action_verbs = [record_row[verb_col_index] for record_row in recipe_doc["Values"]]
        self.assertEqual(action_verbs, ["goto", "wait_for", "fill", "fill"])

        with tempfile.TemporaryDirectory() as tmp_dir:
            draft_path = Path(tmp_dir) / "hn_draft.105a.bejson"
            recipe_path = Path(tmp_dir) / "hn_recipe.105a.bejson"
            export_hn_draft(draft_doc, draft_path)
            loaded_draft = import_hn_draft(draft_path)
            self.assertEqual(loaded_draft["url"], "https://github.com/boehnenelton/BEJSON_105")
            export_hn_submit_recipe(
                recipe_path,
                title=loaded_draft["title"],
                url=loaded_draft["url"],
                post_type=loaded_draft["post_type"],
            )
            self.assertTrue(recipe_path.is_file())


if __name__ == "__main__":
    unittest.main()
