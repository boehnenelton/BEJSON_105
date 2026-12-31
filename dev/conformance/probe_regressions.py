"""
Library:        probe_regressions.py
Family:         Conformance
Module Purpose: Regression harness for the 2026-12-30 audit probe cases plus legacy 104/104a/MFDB 1.31.
Architecture:   Executes shared BEJSON probe fixtures across Python, JavaScript, and Bash validators.
Version:        1.0.0
Date:           2026-12-30
Author:         Elton Boehnen
Contact:        boehnenelton2024@gmail.com | boehnenelton2024.pages.dev | github.com/boehnenelton
Format_Creator: Elton Boehnen
RELATIONAL_ID:  9e4c1a7b-2d3f-4b8e-9a1c-7f6e5d4c3b2a
Release_Version: 350
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "Lib_PY" / "Core"))

from lib_bejson_Core_bejson_validator import validate_bejson
from lib_bejson_Core_mfdb_core import mfdb_core_create_database
from lib_bejson_Core_mfdb_validator import validate_mfdb_database

U1 = "11111111-1111-4111-8111-111111111111"
U2 = "22222222-2222-4222-8222-222222222222"
U_V1 = "11111111-1111-1111-8111-111111111111"


def _base_105() -> dict:
    return {
        "Format": "BEJSON",
        "Format_Version": "105",
        "Format_Creator": "Elton Boehnen",
        "Records_Type": ["Item"],
        "Fields": [{"name": "title", "type": "string", "field_uuid": U1}],
        "Values": [[U2, "hello"]],
    }


CASES: list[tuple[str, dict, bool]] = [
    ("bad_record_uuid_E82", {**_base_105(), "Values": [["x", "hello"]]}, False),
    ("v1_field_uuid_E80", {**_base_105(), "Fields": [{"name": "title", "type": "string", "field_uuid": U_V1}]}, False),
    ("bad_records_type_E87", {**_base_105(), "Records_Type": ["1 bad"]}, False),
    ("bad_header_105a", {
        "Format": "BEJSON", "Format_Version": "105a", "Format_Creator": "Elton Boehnen",
        "bad_header": "x", "Records_Type": ["Cfg"],
        "Fields": [{"name": "k", "type": "string", "field_uuid": U1}],
        "Values": [[U2, "v"]],
    }, False),
    ("underscore_field_E10", {**_base_105(), "Fields": [{"name": "_a", "type": "string", "field_uuid": U1}]}, False),
    ("record_uuid_field_E10", {**_base_105(), "Fields": [{"name": "record_uuid", "type": "string", "field_uuid": U1}]}, False),
    ("valid_105", _base_105(), True),
    ("valid_104", {
        "Format": "BEJSON", "Format_Version": "104", "Format_Creator": "Elton Boehnen",
        "Records_Type": ["Item"],
        "Fields": [{"name": "title", "type": "string"}],
        "Values": [["hello"]],
    }, True),
    ("valid_104a", {
        "Format": "BEJSON", "Format_Version": "104a", "Format_Creator": "Elton Boehnen",
        "Schema_Version": "1.0.0", "Records_Type": ["Cfg"],
        "Fields": [{"name": "k", "type": "string"}],
        "Values": [["v"]],
    }, True),
]


def main() -> int:
    failed = 0
    # Python
    for name, doc, expect in CASES:
        res = validate_bejson(json.dumps(doc))
        if res.valid != expect:
            print(f"FAIL PY {name}: got {res.valid}, expected {expect} ({res.errors[:1]})")
            failed += 1

    with tempfile.TemporaryDirectory() as td:
        mp = mfdb_core_create_database(
            td, "LegacyDB",
            [{"name": "User", "fields": [{"name": "user_id", "type": "string"}]}],
            mfdb_version="1.31",
        )
        mr = validate_mfdb_database(mp)
        if not mr.valid:
            print(f"FAIL PY mfdb_1_31: {mr.errors}")
            failed += 1

    # JavaScript
    js_script = (
        f"const v = require({json.dumps(str(ROOT / 'Lib_JS' / 'Core' / 'lib_bejson_Core_bejson_validator.js'))});\n"
        f"const cases = {json.dumps(CASES)};\n"
        "let fail = 0;\n"
        "for (const [name, doc, expect] of cases) {\n"
        "  let ok = true;\n"
        "  try { v.bejson_validator_validate_string(JSON.stringify(doc)); } catch (_) { ok = false; }\n"
        "  if (ok !== expect) { console.log('FAIL JS ' + name + ': got ' + ok + ', expected ' + expect); fail++; }\n"
        "}\n"
        "process.exit(fail ? 1 : 0);\n"
    )
    js_proc = subprocess.run(["node", "-e", js_script], capture_output=True, text=True)
    if js_proc.returncode != 0:
        print(js_proc.stdout.strip(), js_proc.stderr.strip())
        failed += 1

    # Bash
    with tempfile.TemporaryDirectory() as td:
        sh_errors = ROOT / "Lib_SH" / "Core" / "lib_bejson_Core_bejson_errors.sh"
        sh_val = ROOT / "Lib_SH" / "Core" / "lib_bejson_Core_bejson_validator.sh"
        for name, doc, expect in CASES:
            fp = Path(td) / f"{name}.bejson"
            fp.write_text(json.dumps(doc), encoding="utf-8")
            cmd = f"source {sh_errors} && source {sh_val} && bejson_validator_validate_file {fp}"
            proc = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True)
            got = proc.returncode == 0
            if got != expect:
                print(f"FAIL SH {name}: got {got}, expected {expect} ({proc.stderr.strip()})")
                failed += 1

    total = len(CASES) * 3 + 1
    if failed:
        print(f"probe_regressions: {failed} failure(s) out of {total} checks")
        return 1
    print(f"probe_regressions: ALL {total} checks passed (PY, JS, SH + MFDB 1.31)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
