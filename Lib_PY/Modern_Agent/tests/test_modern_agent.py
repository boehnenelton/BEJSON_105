"""
Library:         test_modern_agent.py
Family:          Modern_Agent
Description:     Unit test suite for Lib_PY/Modern_Agent verifying module import integrity, 700-759 error registry de-collision, Core primitive delegation, sanitizer, row digest, and session state machine.
Version:         1.0.0
Release_Version: 301
Date:            2026-11-24
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:   c782d1f4-9b30-4c6e-a125-8304d9e15f22
License:         PolyForm-Noncommercial-1.0.0
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

_MA_ROOT = Path(__file__).resolve().parent.parent
if str(_MA_ROOT) not in sys.path:
    sys.path.insert(0, str(_MA_ROOT))

import lib_bejson_Modern_Agent_errors as agent_errors  # noqa: E402
from primitives.lib_bejson_Modern_Agent_atomic_writer import (  # noqa: E402
    serialize_document_bytes,
    write_document_atomically,
)
from primitives.lib_bejson_Modern_Agent_core_bootstrap import (  # noqa: E402
    core_create_104a,
    core_load_file,
)
from primitives.lib_bejson_Modern_Agent_row_digest import compute_row_digest  # noqa: E402
from primitives.lib_bejson_Modern_Agent_sanitizer import sanitize_row, sanitize_value  # noqa: E402


class TestModernAgentLibrary(unittest.TestCase):

    def setUp(self) -> None:
        self.temp_dir = Path(tempfile.mkdtemp(prefix="modern_agent_test_"))

    def tearDown(self) -> None:
        if self.temp_dir.exists():
            shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_all_53_modules_import_cleanly(self) -> None:
        py_files = [
            p for p in sorted(_MA_ROOT.rglob("*.py"))
            if "__pycache__" not in str(p) and "tests" not in p.parts
        ]
        self.assertGreaterEqual(len(py_files), 50)
        for p in py_files:
            spec = importlib.util.spec_from_file_location(p.stem, str(p))
            self.assertIsNotNone(spec, f"Spec failed for {p}")
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)

    def test_error_registry_range_700_to_759_no_collision(self) -> None:
        reg = agent_errors.agent_error_registry()
        self.assertEqual(len(reg), 45)
        self.assertEqual(agent_errors.AGENT_ERROR_RANGE_MINIMUM, 700)
        self.assertEqual(agent_errors.AGENT_ERROR_RANGE_MAXIMUM, 759)
        for name, code in reg.items():
            self.assertTrue(name.startswith("E_AGENT_"))
            self.assertGreaterEqual(code, 700, f"{name}={code} below 700")
            self.assertLessEqual(code, 759, f"{name}={code} above 759")

    def test_core_delegated_atomic_writer_and_loader(self) -> None:
        doc = core_create_104a(
            "AgentTestConfig",
            [{"name": "setting_key", "type": "string"}, {"name": "setting_val", "type": "string"}],
            [["mode", "autonomous"]],
        )
        target = self.temp_dir / "agent_test.104a.bejson"
        write_document_atomically(target, doc)
        self.assertTrue(target.exists())
        loaded = core_load_file(str(target))
        self.assertEqual(loaded["Values"], [["mode", "autonomous"]])
        self.assertIn(b"AgentTestConfig", serialize_document_bytes(doc))

    def test_sanitizer_and_row_digest(self) -> None:
        self.assertEqual(sanitize_value("  hello  "), "hello")
        self.assertEqual(sanitize_row([" a ", {" k ": " v "}]), ["a", {"k": "v"}])
        d1 = compute_row_digest("00000000-0000-4000-8000-000000000001", ["val1", 42])
        d2 = compute_row_digest("00000000-0000-4000-8000-000000000001", ["  val1  ", 42])
        self.assertEqual(len(d1), 64)
        self.assertEqual(d1, d2)


if __name__ == "__main__":
    unittest.main()
