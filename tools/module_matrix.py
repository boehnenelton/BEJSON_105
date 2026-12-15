#!/usr/bin/env python3
"""
tools/module_matrix.py - Generates the live 4-language Core module presence matrix from disk
and verifies every module is either present in all 4 languages or explicitly excluded with
owner + expiry in dev/conformance/parity_contract.105a.bejson.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

REQUIRED_CORE_MODULES = [
    "bejson_core",
    "bejson_errors",
    "bejson_validator",
    "bejson_env",
    "bejson_path_guard",
    "bejson_state",
    "bejson_secure_zip",
    "bejson_chunking",
    "bejson_schema",
    "mfdb_core",
    "mfdb_validator",
    "legacy_core",
    "legacy_validator",
    "bejson_parse",
]

EXT = {"PY": ".py", "JS": ".js", "TS": ".ts", "SH": ".sh"}


def load_contract_exclusions() -> dict[str, dict]:
    p = REPO_ROOT / "dev" / "conformance" / "parity_contract.105a.bejson"
    if not p.is_file():
        return {}
    doc = json.loads(p.read_text(encoding="utf-8"))
    fnames = [f["name"] for f in doc["Fields"]]
    exclusions = {}
    for row in doc["Values"]:
        rec = dict(zip(fnames, row[1:]))
        if rec.get("axis") == "P6" and rec.get("in_scope") is False:
            op = rec.get("operation", "")
            mod = op.replace("module_", "")
            exclusions[mod] = rec
    return exclusions


def build_matrix() -> tuple[list[dict], list[str]]:
    exclusions = load_contract_exclusions()
    rows = []
    violations = []
    for mod in REQUIRED_CORE_MODULES:
        presence = {}
        for lang, ext in EXT.items():
            d = REPO_ROOT / f"Lib_{lang}" / "Core"
            files = [fn for fn in os.listdir(d) if mod in fn and fn.endswith(ext)]
            presence[lang] = bool(files)
        missing = [lang for lang, ok in presence.items() if not ok]
        if not missing:
            status = "PARITY_4WAY"
        elif mod in exclusions and exclusions[mod].get("exclusion_owner") and exclusions[mod].get("exclusion_expiry"):
            status = f"EXCLUDED({exclusions[mod]['exclusion_expiry']})"
        else:
            status = f"GAP({','.join(missing)})"
            violations.append(f"{mod}: missing in {missing} with no valid contract exclusion (owner+expiry)")
        rows.append({"module": mod, **presence, "status": status})
    return rows, violations


def main() -> int:
    rows, violations = build_matrix()
    print(f"{'module':20s} | PY | JS | TS | SH | contract_status")
    print("-" * 68)
    for r in rows:
        print(
            f"{r['module']:20s} | {'Y ' if r['PY'] else '- '} | {'Y ' if r['JS'] else '- '} | "
            f"{'Y ' if r['TS'] else '- '} | {'Y ' if r['SH'] else '- '} | {r['status']}"
        )
    if violations:
        print("\nVIOLATIONS:", file=sys.stderr)
        for v in violations:
            print("  -", v, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
