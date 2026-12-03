"""
Library:         test_index.py
Family:          Index
Description:     Baseline unit tests for Lib_PY/Index error codes (690-699) and module imports.
Version:         1.0.0
Release_Version: 311
Date:            2026-11-24
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:   9d3f7529-7722-4220-ba07-3fccf6c6f7fc
License:         PolyForm-Noncommercial-1.0.0
"""
from __future__ import annotations
from pathlib import Path
import sys
import unittest

_INDEX_DIR = Path(__file__).resolve().parent.parent
for _p in (_INDEX_DIR, _INDEX_DIR.parent):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import lib_bejson_Index_errors as index_errors  # noqa: E402


class TestIndexFamily(unittest.TestCase):
    def test_error_range_690_to_699(self) -> None:
        self.assertEqual(index_errors.E_INDEX_BUILD_FAILED, 690)
        self.assertEqual(index_errors.E_INDEX_WRITE_FAILED, 693)

    def test_index_modules_import(self) -> None:
        for mod_file in sorted(_INDEX_DIR.glob("lib_bejson_Index_*.py")):
            __import__(f"Index.{mod_file.stem}")


if __name__ == "__main__":
    unittest.main()
