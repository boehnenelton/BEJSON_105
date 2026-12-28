"""
Library:         lib_bejson_AI_Decisions_validator.py
Family:          AI_Decisions
Module Purpose:  Static governance validator for Lib_PY/AI_Decisions enforcing zero print(), no URL API keys, and error-range hygiene.
Architecture:    BEJSON 105 Additive AI Decisions Layer (Zero-Dependency Stdlib HTTPS, Read-Only AI_Core Key Reuse)
Version:         1.0.0
Release_Version: 320
Date:            2026-12-27
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   ebb71a34-d797-4c2d-83ad-76d79914bb2a
License:         PolyForm-Noncommercial-1.0.0
"""
from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import List, Optional

VERSION = "1.0.0"

ERROR_RANGE_MIN = 800
ERROR_RANGE_MAX = 829
URL_KEY_RE = re.compile(r"[?&]key=", re.IGNORECASE)


def validate_ai_decisions_family(family_dir: Optional[Path] = None) -> List[str]:
    """Run static governance checks across all production modules in Lib_PY/AI_Decisions."""
    root = Path(family_dir) if family_dir else Path(__file__).resolve().parent
    violations: List[str] = []

    for py_file in sorted(root.glob("lib_bejson_AI_Decisions_*.py")):
        src = py_file.read_text(encoding="utf-8")
        if URL_KEY_RE.search(src) and py_file.name != "lib_bejson_AI_Decisions_validator.py":
            violations.append(f"{py_file.name}: forbidden '?key=' URL pattern detected.")
        tree = ast.parse(src, filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "print":
                violations.append(f"{py_file.name}:L{node.lineno}: print() is forbidden in library modules; use logging.")

    err_file = root / "lib_bejson_AI_Decisions_errors.py"
    if err_file.is_file():
        for line in err_file.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^\s*(E_DECISION_[A-Z0-9_]+)\s*=\s*(\d+)", line)
            if m:
                code = int(m.group(2))
                if not (ERROR_RANGE_MIN <= code <= ERROR_RANGE_MAX):
                    violations.append(
                        f"lib_bejson_AI_Decisions_errors.py: {m.group(1)}={code} outside [{ERROR_RANGE_MIN}, {ERROR_RANGE_MAX}]."
                    )
    else:
        violations.append("Missing lib_bejson_AI_Decisions_errors.py.")

    return violations


Validate_AI_Decisions_Family = validate_ai_decisions_family
