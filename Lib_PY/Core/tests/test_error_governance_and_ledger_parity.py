"""
Library:         test_error_governance_and_ledger_parity.py
Family:          Core
Module Purpose:  Regression suite verifying BEJSON/data/errors.bejson and families.bejson stay synchronized with all live family directories and source error registries on disk (zero unregistered families, zero fabricated constant names, zero numeric collisions).
Version:         1.0.0
Release_Version: 300
Date:            2026-11-22
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   b92d4e11-8c3f-4a7b-9d12-3f80a1c5e490
License:         PolyForm-Noncommercial-1.0.0
"""

from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
_CORE_DIR = _REPO_ROOT / "Lib_PY" / "Core"
if str(_CORE_DIR) not in sys.path:
    sys.path.insert(0, str(_CORE_DIR))

from lib_bejson_Core_mfdb_validator import validate_mfdb_database  # noqa: E402


def _extract_source_error_constants(file_path: Path, include_exit: bool = False) -> list[tuple[int, str]]:
    text = file_path.read_text(encoding="utf-8")
    items: list[tuple[int, str]] = []
    for line in text.splitlines():
        match = re.match(
            r"^\s*(?:const|let|var|export\s+const)?\s*([A-Z][A-Z0-9_]+)\s*(?::\s*[^=]+)?\s*=\s*(\d+)\b",
            line,
        )
        if match:
            const_name, code_str = match.group(1), match.group(2)
            if const_name in ("VERSION", "RELEASE_VERSION"):
                continue
            if not include_exit and const_name.startswith("EXIT_"):
                continue
            items.append((int(code_str), const_name))
    return sorted(items, key=lambda pair: pair[0])


class ErrorGovernanceAndLedgerParityTests(unittest.TestCase):
    def test_mfdb_ledger_valid(self) -> None:
        manifest_path = _REPO_ROOT / "BEJSON" / "104a.mfdb.bejson"
        verdict = validate_mfdb_database(str(manifest_path), strict_fk=True)
        self.assertTrue(verdict.valid, f"MFDB ledger invalid: {verdict.errors}")

    def test_all_disk_families_registered_in_families_bejson(self) -> None:
        families_path = _REPO_ROOT / "BEJSON" / "data" / "families.bejson"
        doc = json.loads(families_path.read_text(encoding="utf-8"))
        registered = {(row[0], row[1]) for row in doc["Values"]}

        lang_dirs = [("PY", "Lib_PY"), ("JS", "Lib_JS"), ("TS", "Lib_TS"), ("SH", "Lib_SH")]
        for lang_code, dir_name in lang_dirs:
            base = _REPO_ROOT / dir_name
            if not base.is_dir():
                continue
            for child in sorted(base.iterdir()):
                if not child.is_dir() or child.name.startswith((".", "__")):
                    continue
                self.assertIn(
                    (child.name, lang_code),
                    registered,
                    f"Disk family {dir_name}/{child.name} is missing from BEJSON/data/families.bejson",
                )

    def test_non_core_error_registries_match_source_exact_names_and_numbers(self) -> None:
        errors_path = _REPO_ROOT / "BEJSON" / "data" / "errors.bejson"
        doc = json.loads(errors_path.read_text(encoding="utf-8"))

        by_family_lang: dict[tuple[str, str], dict[int, str]] = {}
        for code_num, code_name, family, lang, _label in doc["Values"]:
            by_family_lang.setdefault((family, lang), {})[int(code_num)] = str(code_name)

        sources = [
            ("AI_Core", "PY", "Lib_PY/AI_Core/lib_bejson_AI_Core_errors.py", False),
            ("Standards", "PY", "Lib_PY/Standards/lib_bejson_Standards_errors.py", False),
            ("BEHTML", "PY", "Lib_PY/BEHTML/lib_bejson_BEHTML_bejson_errors.py", False),
            ("Job", "PY", "Lib_PY/Job/lib_bejson_Job_bejson_errors.py", False),
            ("EBook", "PY", "Lib_PY/EBook/lib_bejson_EBook_bejson_errors.py", False),
            ("Graphics", "PY", "Lib_PY/Graphics/lib_bejson_Graphics_graphics_errors.py", False),
            ("Gaming_Editors", "PY", "Lib_PY/Gaming_Editors/lib_bejson_Gaming_Editors_errors.py", False),
            ("Gaming_Editors", "JS", "Lib_JS/Gaming_Editors/lib_bejson_Gaming_Editors_errors.js", False),
            ("Metrics", "PY", "Lib_PY/Metrics/lib_bejson_Metrics_metrics_errors.py", False),
            ("Browser", "PY", "Lib_PY/Browser/lib_bejson_Browser_browser_errors.py", False),
            ("Canvas", "PY", "Lib_PY/Canvas/lib_bejson_Canvas_errors.py", False),
            ("Canvas", "JS", "Lib_JS/Canvas/lib_bejson_Canvas_errors.js", False),
            ("Canvas_Flow", "JS", "Lib_JS/Canvas_Flow/lib_bejson_Canvas_Flow_errors.js", False),
            ("Automation", "PY", "Lib_PY/Automation/lib_bejson_Automation_automation_errors.py", True),
        ]

        for family, lang, rel_path, inc_exit in sources:
            src_items = dict(_extract_source_error_constants(_REPO_ROOT / rel_path, include_exit=inc_exit))
            ledger_items = by_family_lang.get((family, lang), {})
            self.assertEqual(
                src_items,
                ledger_items,
                f"Ledger mismatch for {family}/{lang} against {rel_path}",
            )

    def test_zero_cross_family_numeric_collisions_above_zero(self) -> None:
        errors_path = _REPO_ROOT / "BEJSON" / "data" / "errors.bejson"
        doc = json.loads(errors_path.read_text(encoding="utf-8"))

        code_owners: dict[int, str] = {}
        for code_num, _code_name, family, _lang, _label in doc["Values"]:
            num = int(code_num)
            if num <= 0 or family == "Automation":
                continue
            owner = code_owners.get(num)
            if owner is not None:
                self.assertEqual(
                    owner,
                    family,
                    f"Error code {num} is claimed by both '{owner}' and '{family}'",
                )
            else:
                code_owners[num] = family


if __name__ == "__main__":
    unittest.main()
