"""
Library:         test_ebook.py
Family:          EBook
Description:     Baseline unit tests for Lib_PY/EBook error codes (480-489), schema definitions, and validator.
Version:         1.0.0
Release_Version: 311
Date:            2026-11-24
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:   e410e0f8-4f88-4d29-b9d6-a653b3c545c7
License:         PolyForm-Noncommercial-1.0.0
"""
from __future__ import annotations
from pathlib import Path
import sys
import unittest

_EBOOK_DIR = Path(__file__).resolve().parent.parent
if str(_EBOOK_DIR) not in sys.path:
    sys.path.insert(0, str(_EBOOK_DIR))

import lib_bejson_EBook_bejson_errors as ebook_errors  # noqa: E402


class TestEBookFamily(unittest.TestCase):
    def test_error_range_480_to_489(self) -> None:
        self.assertEqual(ebook_errors.E_EBOOK_VALIDATION_FAILED, 480)
        self.assertEqual(ebook_errors.E_EBOOK_ROUTING_FAILED, 489)
        err = ebook_errors.EBookError("test failure", ebook_errors.E_EBOOK_MANIFEST_INVALID)
        self.assertEqual(err.code, 481)

    def test_ebook_modules_import(self) -> None:
        for mod_file in sorted(_EBOOK_DIR.glob("lib_bejson_EBook_*.py")):
            __import__(mod_file.stem)


if __name__ == "__main__":
    unittest.main()
