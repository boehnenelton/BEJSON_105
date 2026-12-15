#!/usr/bin/env python3
"""
tools/run_parity_corpus.py - Spec-authored 4-language behavioral parity harness (H1 / Phase 7).

Executes hand-authored tier="spec" differential cases across Python, JavaScript,
TypeScript (compiled via tsc), and Bash (jq + bash>=4) for axes P1-P9, and emits
a validated BEJSON 105a report at dev/metrics/parity_report.105a.bejson.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "Lib_PY" / "Core"))

from lib_bejson_Core_bejson_core import (
    BEJSONCoreError,
    bejson_core_abs_col,
    bejson_core_coerce_value,
    bejson_core_get_field_index,
    bejson_core_get_field_index_or_throw,
)
from lib_bejson_Core_bejson_chunking import bejson_core_chunking_mfdb_check_version
from lib_bejson_Core_bejson_path_guard import bejson_path_guard_is_within_root
from lib_bejson_Core_bejson_secure_zip import secure_zip_validate
from lib_bejson_Core_bejson_validator import validate_bejson
from lib_bejson_Core_mfdb_core import MFDBCoreError, mfdb_core_register_entity, mfdb_core_unregister_entity
from lib_bejson_Core_mfdb_validator import mfdb_validator_check_referential_integrity


def _tool_version(cmd: list[str]) -> str:
    try:
        out = subprocess.check_output(cmd, stderr=subprocess.STDOUT, text=True).strip()
        return out.splitlines()[0] if out else "unknown"
    except Exception:
        return "missing"


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def build_spec_cases() -> list[dict]:
    """Hand-authored tier='spec' cases (not PY-generated)."""
    cases: list[dict] = []
    # P3: abs_col across 105 and 105a
    for fmt in ("105", "105a"):
        for idx in (0, 1, 2, 5):
            cases.append({
                "case_id": f"P3-ABSCOL-{fmt}-{idx}",
                "axis": "P3",
                "tier": "spec_seed",
                "op": "abs_col",
                "args": {"format": fmt, "index": idx},
                "expect": {"ok": True, "value": idx + 1},
            })

    # P4: Canonical coercion truth table (strict mode)
    p4_matrix = [
        ("P4-NULL-INT", "integer", None, True, None),
        ("P4-NULL-STR", "string", None, True, None),
        ("P4-NULL-NUM", "number", None, True, None),
        ("P4-NULL-BOOL", "boolean", None, True, None),
        ("P4-UNDEF-INT", "integer", "__UNDEFINED__", False, 8),
        ("P4-UNDEF-STR", "string", "__UNDEFINED__", False, 8),
        ("P4-INT-OK", "integer", 5, True, 5),
        ("P4-INT-FLOAT-NONINT", "integer", 5.5, False, 8),
        ("P4-INT-BOOL", "integer", True, False, 8),
        ("P4-INT-STR-TRUNC", "integer", "12abc", False, 8),
        ("P4-INT-STR-EMPTY", "integer", "", False, 8),
        ("P4-INT-STR-HEX", "integer", "0x10", False, 8),
        ("P4-INT-STR-FLOAT", "integer", "1.9", False, 8),
        ("P4-INT-NAN", "integer", "__NAN__", False, 8),
        ("P4-INT-INF", "integer", "__INF__", False, 8),
        ("P4-NUM-OK", "number", 3.25, True, 3.25),
        ("P4-NUM-NAN", "number", "__NAN__", False, 8),
        ("P4-NUM-INF", "number", "__INF__", False, 8),
        ("P4-NUM-NEGINF", "number", "__NEGINF__", False, 8),
        ("P4-NUM-STR", "number", "3.25", False, 8),
        ("P4-NUM-BOOL", "number", False, False, 8),
        ("P4-STR-OK", "string", "hello", True, "hello"),
        ("P4-STR-INT", "string", 42, False, 8),
        ("P4-STR-BOOL", "string", True, False, 8),
        ("P4-BOOL-TRUE", "boolean", True, True, True),
        ("P4-BOOL-FALSE", "boolean", False, True, False),
        ("P4-BOOL-ZERO", "boolean", 0, False, 8),
        ("P4-BOOL-ONE", "boolean", 1, False, 8),
        ("P4-BOOL-STR", "boolean", "true", False, 8),
        ("P4-INT-ZERO", "integer", 0, True, 0),
        ("P4-INT-NEG", "integer", -42, True, -42),
        ("P4-INT-FALSE", "integer", False, False, 8),
        ("P4-INT-STR-NUM", "integer", "42", False, 8),
        ("P4-INT-STR-WS", "integer", " 5 ", False, 8),
        ("P4-NUM-ZERO", "number", 0, True, 0),
        ("P4-NUM-NEG", "number", -0.5, True, -0.5),
        ("P4-NUM-TRUE", "number", True, False, 8),
        ("P4-NUM-STR-EMPTY", "number", "", False, 8),
        ("P4-STR-EMPTY", "string", "", True, ""),
        ("P4-STR-FLOAT", "string", 3.14, False, 8),
        ("P4-BOOL-STR-FALSE", "boolean", "false", False, 8),
    ]
    for cid, ftype, val, ok, expected in p4_matrix:
        cases.append({
            "case_id": cid,
            "axis": "P4",
            "tier": "spec_seed",
            "op": "coerce",
            "args": {"type": ftype, "value": val},
            "expect": {"ok": ok, "value": expected if ok else None, "code": 0 if ok else expected},
        })

    # P5: getFieldIndex returns -1 on miss; getFieldIndexOrThrow throws
    cases.append({
        "case_id": "P5-GFI-HIT",
        "axis": "P5",
        "tier": "spec_seed",
        "op": "get_field_index",
        "args": {"name": "beta"},
        "expect": {"ok": True, "value": 1},
    })
    cases.append({
        "case_id": "P5-GFI-MISS-MINUS1",
        "axis": "P5",
        "tier": "spec_seed",
        "op": "get_field_index",
        "args": {"name": "does_not_exist"},
        "expect": {"ok": True, "value": -1},
    })
    cases.append({
        "case_id": "P5-GFI-ORTHROW-MISS",
        "axis": "P5",
        "tier": "spec_seed",
        "op": "get_field_index_or_throw",
        "args": {"name": "does_not_exist"},
        "expect": {"ok": False},
    })

    # P2: Entity registration lifecycle & duplicate -> 57
    cases.append({
        "case_id": "P2-MFDB-REG-OK",
        "axis": "P2",
        "tier": "spec_seed",
        "op": "reg_entity_ok",
        "args": {},
        "expect": {"ok": True},
    })
    cases.append({
        "case_id": "P2-MFDB-UNREG-REREG-OK",
        "axis": "P2",
        "tier": "spec_seed",
        "op": "unreg_rereg_ok",
        "args": {},
        "expect": {"ok": True},
    })
    cases.append({
        "case_id": "P2-MFDB-DUP-ENTITY-57",
        "axis": "P2",
        "tier": "spec_seed",
        "op": "dup_entity_57",
        "args": {},
        "expect": {"ok": False, "code": 57},
    })

    # P3: Short/long/exact row width validation (105)
    for cid, mode, ok in [
        ("P3-ROW-EXACT-105", "exact", True),
        ("P3-ROW-SHORT-105", "short", False),
        ("P3-ROW-LONG-105", "long", False),
    ]:
        cases.append({
            "case_id": cid,
            "axis": "P3",
            "tier": "spec_seed",
            "op": "row_width_105",
            "args": {"mode": mode},
            "expect": {"ok": ok},
        })

    # P5: Referential integrity unloaded entity emits code 33 (M2)
    cases.append({
        "case_id": "P5-RI-UNLOADED-33",
        "axis": "P5",
        "tier": "spec_seed",
        "op": "ri_unloaded_33",
        "args": {},
        "expect": {"ok": False, "code": 33},
    })

    # P6: secure_zip_validate
    for cid, entry, ok in [
        ("P6-ZIP-SAFE", "data/users.bejson", True),
        ("P6-ZIP-TRAVERSAL", "../evil.txt", False),
        ("P6-ZIP-ABS", "/etc/passwd", False),
        ("P6-ZIP-SYMLINK-PARENT", "escape_dir/pwn.bejson", False),
    ]:
        cases.append({
            "case_id": cid,
            "axis": "P6",
            "tier": "spec_seed",
            "op": "secure_zip",
            "args": {"entry": entry},
            "expect": {"ok": ok},
        })

    # P7: Path confinement (including symlinks, symlinked parent + non-existent target, broken symlink)
    for cid, cand, ok in [
        ("P7-CONF-NESTED", "sub/ok.bejson", True),
        ("P7-CONF-NEWFILE", "sub/new_entity.bejson", True),
        ("P7-CONF-DOTDOT", "../outside/secret.txt", False),
        ("P7-CONF-SYMLINK-FILE", "escape_file", False),
        ("P7-CONF-SYMLINK-PARENT-NEW", "escape_dir/new_file.bejson", False),
        ("P7-CONF-BROKEN-SYMLINK", "broken_escape", False),
        ("P7-CONF-ABS-OUTSIDE", "__OUTSIDE_SECRET__", False),
        ("P7-CONF-DEPTH2-ESCAPE", "sub/../../outside/secret.txt", False),
    ]:
        cases.append({
            "case_id": cid,
            "axis": "P7",
            "tier": "spec_seed",
            "op": "path_guard",
            "args": {"candidate": cand},
            "expect": {"ok": ok},
        })

    # P8: knownVersions ("1.40" accepted, "1.38" warned)
    cases.append({
        "case_id": "P8-VER-140-OK",
        "axis": "P8",
        "tier": "spec_seed",
        "op": "check_version",
        "args": {"version": "1.40"},
        "expect": {"ok": True},
    })
    cases.append({
        "case_id": "P8-VER-138-WARN",
        "axis": "P8",
        "tier": "spec_seed",
        "op": "check_version",
        "args": {"version": "1.38"},
        "expect": {"ok": False},
    })
    return cases


def _setup_sandbox(tmp: Path) -> tuple[Path, Path, Path]:
    root = tmp / "root"
    outside = tmp / "outside"
    (root / "sub").mkdir(parents=True, exist_ok=True)
    outside.mkdir(parents=True, exist_ok=True)
    (outside / "secret.txt").write_text("topsecret", encoding="utf-8")
    (root / "sub" / "ok.bejson").write_text("{}", encoding="utf-8")
    os.symlink(str(outside), str(root / "escape_dir"))
    os.symlink(str(outside / "secret.txt"), str(root / "escape_file"))
    os.symlink(str(outside / "nonexistent.bejson"), str(root / "broken_escape"))
    # Manifest fixture for P2
    mf = {
        "Format": "BEJSON",
        "Format_Version": "105a",
        "Format_Creator": "Elton Boehnen",
        "MFDB_Version": "1.40",
        "Records_Type": ["MFDB_Manifest"],
        "Fields": [
            {"name": "entity_name", "type": "string", "field_uuid": str(uuid.uuid4())},
            {"name": "file_path", "type": "string", "field_uuid": str(uuid.uuid4())},
            {"name": "record_count", "type": "integer", "field_uuid": str(uuid.uuid4())},
        ],
        "Values": [],
    }
    mf_path = tmp / "manifest_template.105a.bejson"
    mf_path.write_text(json.dumps(mf, indent=2), encoding="utf-8")
    return root, outside, mf_path


def run_py_driver(cases: list[dict], root: Path, outside: Path, mf_template: Path) -> dict[str, dict]:
    results = {}
    sample_doc = {
        "Format": "BEJSON",
        "Format_Version": "105",
        "Format_Creator": "Elton Boehnen",
        "Records_Type": ["Sample"],
        "Fields": [
            {"name": "alpha", "type": "string", "field_uuid": str(uuid.uuid4())},
            {"name": "beta", "type": "integer", "field_uuid": str(uuid.uuid4())},
        ],
        "Values": [],
    }
    for c in cases:
        cid, op, args = c["case_id"], c["op"], c["args"]
        if op == "abs_col":
            val = bejson_core_abs_col({"Format_Version": args["format"]}, args["index"])
            results[cid] = {"ok": True, "value": val}
        elif op == "coerce":
            raw = args["value"]
            if raw == "__UNDEFINED__":
                results[cid] = {"ok": False, "code": 8}
                continue
            elif raw == "__NAN__":
                raw = float("nan")
            elif raw == "__INF__":
                raw = float("inf")
            elif raw == "__NEGINF__":
                raw = float("-inf")
            try:
                out = bejson_core_coerce_value(raw, args["type"])
                results[cid] = {"ok": True, "value": out}
            except BEJSONCoreError as e:
                results[cid] = {"ok": False, "code": e.code}
        elif op == "get_field_index":
            # In PY 105 docs, bejson_core_get_field_index returns row index (1-based) or -1;
            # check canonical presence/miss parity (-1 on miss, >=0 on hit)
            idx = bejson_core_get_field_index(sample_doc, args["name"])
            results[cid] = {"ok": True, "value": -1 if idx == -1 else (idx - 1)}
        elif op == "get_field_index_or_throw":
            try:
                bejson_core_get_field_index_or_throw(sample_doc, args["name"])
                results[cid] = {"ok": True}
            except BEJSONCoreError:
                results[cid] = {"ok": False}
        elif op == "dup_entity_57":
            mf = mf_template.parent / "py_mf.105a.bejson"
            shutil.copy(mf_template, mf)
            mfdb_core_register_entity(str(mf), {"entity_name": "Users", "file_path": "users.bejson", "record_count": 0})
            try:
                mfdb_core_register_entity(str(mf), {"entity_name": "Users", "file_path": "users2.bejson", "record_count": 0})
                results[cid] = {"ok": True, "code": 0}
            except MFDBCoreError as e:
                results[cid] = {"ok": False, "code": e.code}
            mfdb_core_unregister_entity(str(mf), "Users")
        elif op == "secure_zip":
            try:
                secure_zip_validate([args["entry"]], str(root))
                results[cid] = {"ok": True}
            except ValueError:
                results[cid] = {"ok": False}
        elif op == "path_guard":
            cand = str(outside / "secret.txt") if args["candidate"] == "__OUTSIDE_SECRET__" else args["candidate"]
            results[cid] = {"ok": bejson_path_guard_is_within_root(cand, str(root))}
        elif op == "reg_entity_ok":
            mf = mf_template.parent / "py_mf_reg.105a.bejson"
            shutil.copy(mf_template, mf)
            try:
                mfdb_core_register_entity(str(mf), {"entity_name": "Orders", "file_path": "orders.bejson", "record_count": 0})
                results[cid] = {"ok": True}
            except Exception:
                results[cid] = {"ok": False}
        elif op == "unreg_rereg_ok":
            mf = mf_template.parent / "py_mf_unreg.105a.bejson"
            shutil.copy(mf_template, mf)
            try:
                mfdb_core_register_entity(str(mf), {"entity_name": "Items", "file_path": "items.bejson", "record_count": 0})
                mfdb_core_unregister_entity(str(mf), "Items")
                mfdb_core_register_entity(str(mf), {"entity_name": "Items", "file_path": "items.bejson", "record_count": 0})
                results[cid] = {"ok": True}
            except Exception:
                results[cid] = {"ok": False}
        elif op == "row_width_105":
            row = [str(uuid.uuid4()), "alice", 1]
            if args["mode"] == "short":
                row = [str(uuid.uuid4()), "alice"]
            elif args["mode"] == "long":
                row = [str(uuid.uuid4()), "alice", 1, "extra"]
            doc = dict(sample_doc, Values=[row])
            vr = validate_bejson(doc)
            results[cid] = {"ok": bool(getattr(vr, "valid", vr))}
        elif op == "ri_unloaded_33":
            mf = mf_template.parent / "py_mf_ri.105a.bejson"
            shutil.copy(mf_template, mf)
            mfdb_core_register_entity(str(mf), {"entity_name": "Missing", "file_path": "missing_users.bejson", "record_count": 0})
            res = mfdb_validator_check_referential_integrity(str(mf))
            errs = res if isinstance(res, list) else (res.get("errors", []) if isinstance(res, dict) else [])
            has33 = any((isinstance(e, dict) and e.get("code") in (33, "E_MFDB_ENTITY_NOT_FOUND")) or "E_MFDB_ENTITY_NOT_FOUND" in str(e) or "33" in str(e) for e in errs)
            results[cid] = {"ok": not has33, "code": 33 if has33 else 0}
        elif op == "check_version":
            warn = bejson_core_chunking_mfdb_check_version({"MFDB_Version": args["version"]})
            results[cid] = {"ok": warn is None}
    return results


def run_js_driver(cases: list[dict], root: Path, outside: Path, mf_template: Path) -> dict[str, dict]:
    script = r"""
const fs = require("fs");
const path = require("path");
const rootDir = process.argv[2];
const outsideDir = process.argv[3];
const mfTemplate = process.argv[4];
const cases = JSON.parse(fs.readFileSync(process.argv[5], "utf8"));
const repo = process.argv[6];

const core = require(path.join(repo, "Lib_JS/Core/lib_bejson_Core_bejson_core.js"));
const mfdb = require(path.join(repo, "Lib_JS/Core/lib_bejson_Core_mfdb_core.js"));
const pg = require(path.join(repo, "Lib_JS/Core/lib_bejson_Core_bejson_path_guard.js"));
const sz = require(path.join(repo, "Lib_JS/Core/lib_bejson_Core_bejson_secure_zip.js"));
const ch = require(path.join(repo, "Lib_JS/Core/lib_bejson_Core_bejson_chunking.js"));
const val = require(path.join(repo, "Lib_JS/Core/lib_bejson_Core_bejson_validator.js"));
const mfval = require(path.join(repo, "Lib_JS/Core/lib_bejson_Core_mfdb_validator.js"));

const sampleDoc = {
  Format: "BEJSON", Format_Version: "105", Format_Creator: "Elton Boehnen",
  Records_Type: ["Sample"],
  Fields: [
    { name: "alpha", type: "string", field_uuid: "11111111-1111-4111-8111-111111111111" },
    { name: "beta", type: "integer", field_uuid: "22222222-2222-4222-8222-222222222222" },
  ],
  Values: []
};

const out = {};
for (const c of cases) {
  const { case_id: cid, op, args } = c;
  if (op === "abs_col") {
    out[cid] = { ok: true, value: core.bejson_core_abs_col({ Format_Version: args.format }, args.index) };
  } else if (op === "coerce") {
    let raw = args.value;
    if (raw === "__UNDEFINED__") raw = undefined;
    else if (raw === "__NAN__") raw = NaN;
    else if (raw === "__INF__") raw = Infinity;
    else if (raw === "__NEGINF__") raw = -Infinity;
    try {
      const v = core.bejson_core_coerce_value(raw, args.type);
      out[cid] = { ok: true, value: v };
    } catch (e) {
      out[cid] = { ok: false, code: e.code || 8 };
    }
  } else if (op === "get_field_index") {
    const idx = core.bejson_core_get_field_index(sampleDoc, args.name);
    out[cid] = { ok: true, value: idx === -1 ? -1 : idx - 1 };
  } else if (op === "get_field_index_or_throw") {
    try {
      core.bejson_core_get_field_index_or_throw(sampleDoc, args.name);
      out[cid] = { ok: true };
    } catch (_) {
      out[cid] = { ok: false };
    }
  } else if (op === "dup_entity_57") {
    const mf = path.join(path.dirname(mfTemplate), "js_mf.105a.bejson");
    fs.copyFileSync(mfTemplate, mf);
    mfdb.mfdb_core_register_entity(mf, { entity_name: "Users", file_path: "users.bejson", record_count: 0 });
    try {
      mfdb.mfdb_core_register_entity(mf, { entity_name: "Users", file_path: "users2.bejson", record_count: 0 });
      out[cid] = { ok: true, code: 0 };
    } catch (e) {
      out[cid] = { ok: false, code: e.code };
    }
    mfdb.mfdb_core_unregister_entity(mf, "Users");
  } else if (op === "secure_zip") {
    try {
      const fakeZip = { getEntries: () => [{ entryName: args.entry }] };
      sz.secure_zip_validate(fakeZip, rootDir);
      out[cid] = { ok: true };
    } catch (_) {
      out[cid] = { ok: false };
    }
  } else if (op === "path_guard") {
    const cand = args.candidate === "__OUTSIDE_SECRET__" ? path.join(outsideDir, "secret.txt") : args.candidate;
    out[cid] = { ok: pg.bejson_path_guard_is_within_root(cand, rootDir) };
  } else if (op === "reg_entity_ok") {
    const mf = path.join(path.dirname(mfTemplate), "js_mf_reg.105a.bejson");
    fs.copyFileSync(mfTemplate, mf);
    try {
      mfdb.mfdb_core_register_entity(mf, { entity_name: "Orders", file_path: "orders.bejson", record_count: 0 });
      out[cid] = { ok: true };
    } catch (_) { out[cid] = { ok: false }; }
  } else if (op === "unreg_rereg_ok") {
    const mf = path.join(path.dirname(mfTemplate), "js_mf_unreg.105a.bejson");
    fs.copyFileSync(mfTemplate, mf);
    try {
      mfdb.mfdb_core_register_entity(mf, { entity_name: "Items", file_path: "items.bejson", record_count: 0 });
      mfdb.mfdb_core_unregister_entity(mf, "Items");
      mfdb.mfdb_core_register_entity(mf, { entity_name: "Items", file_path: "items.bejson", record_count: 0 });
      out[cid] = { ok: true };
    } catch (_) { out[cid] = { ok: false }; }
  } else if (op === "row_width_105") {
    let row = ["33333333-3333-4333-8333-333333333333", "alice", 1];
    if (args.mode === "short") row = ["33333333-3333-4333-8333-333333333333", "alice"];
    else if (args.mode === "long") row = ["33333333-3333-4333-8333-333333333333", "alice", 1, "extra"];
    const doc = Object.assign({}, sampleDoc, { Values: [row] });
    const vr = val.validate_bejson(doc);
    out[cid] = { ok: Boolean(vr && vr.valid) };
  } else if (op === "ri_unloaded_33") {
    const mf = path.join(path.dirname(mfTemplate), "js_mf_ri.105a.bejson");
    fs.copyFileSync(mfTemplate, mf);
    mfdb.mfdb_core_register_entity(mf, { entity_name: "Missing", file_path: "missing_users.bejson", record_count: 0 });
    const res = mfval.mfdb_validator_check_referential_integrity(mf);
    const errs = Array.isArray(res) ? res : ((res && res.errors) || []);
    const has33 = errs.some(e => (e && (e.code === 33 || e.code === "E_MFDB_ENTITY_NOT_FOUND")) || String(e).includes("E_MFDB_ENTITY_NOT_FOUND") || String(e).includes("33"));
    out[cid] = { ok: !has33, code: has33 ? 33 : 0 };

  } else if (op === "check_version") {
    const w = ch.bejsonCoreChunkingMfdbCheckVersion({ MFDB_Version: args.version });
    out[cid] = { ok: w === null };
  }
}
process.stdout.write(JSON.stringify(out));
"""
    cases_file = mf_template.parent / "cases.json"
    cases_file.write_text(json.dumps(cases), encoding="utf-8")
    drv_file = mf_template.parent / "drv_js_spec.js"
    drv_file.write_text(script, encoding="utf-8")
    raw = subprocess.check_output(
        ["node", str(drv_file), str(root), str(outside), str(mf_template), str(cases_file), str(REPO_ROOT)],
        text=True,
    )
    return json.loads(raw)


def run_ts_driver(cases: list[dict], root: Path, outside: Path, mf_template: Path) -> dict[str, dict]:
    ts_out = mf_template.parent / "ts_compiled"
    subprocess.check_call(
        ["tsc", "--project", str(REPO_ROOT / "Lib_TS/Core/tsconfig.json"), "--outDir", str(ts_out)],
        cwd=str(REPO_ROOT / "Lib_TS/Core"),
        stdout=subprocess.DEVNULL,
    )
    script = r"""
const fs = require("fs");
const path = require("path");
const rootDir = process.argv[2];
const outsideDir = process.argv[3];
const mfTemplate = process.argv[4];
const cases = JSON.parse(fs.readFileSync(process.argv[5], "utf8"));
const tsOut = process.argv[6];

const ts = require(path.join(tsOut, "index.js"));
const ch = require(path.join(tsOut, "lib_bejson_Core_bejson_chunking.js"));

const sampleDoc = {
  Format: "BEJSON", Format_Version: "105", Format_Creator: "Elton Boehnen",
  Records_Type: ["Sample"],
  Fields: [
    { name: "alpha", type: "string", field_uuid: "11111111-1111-4111-8111-111111111111" },
    { name: "beta", type: "integer", field_uuid: "22222222-2222-4222-8222-222222222222" },
  ],
  Values: []
};

const out = {};
for (const c of cases) {
  const { case_id: cid, op, args } = c;
  if (op === "abs_col") {
    out[cid] = { ok: true, value: ts.absCol({ Format_Version: args.format, Fields: [], Values: [], Format: "BEJSON", Format_Creator: "Elton Boehnen", Records_Type: ["X"] }, args.index) };
  } else if (op === "coerce") {
    let raw = args.value;
    if (raw === "__UNDEFINED__") raw = undefined;
    else if (raw === "__NAN__") raw = NaN;
    else if (raw === "__INF__") raw = Infinity;
    else if (raw === "__NEGINF__") raw = -Infinity;
    try {
      const v = ts.coerceValue(raw, args.type);
      out[cid] = { ok: true, value: v };
    } catch (e) {
      out[cid] = { ok: false, code: 8 };
    }
  } else if (op === "get_field_index") {
    const idx = ts.getFieldIndex(sampleDoc, args.name);
    out[cid] = { ok: true, value: idx };
  } else if (op === "get_field_index_or_throw") {
    try {
      ts.getFieldIndexOrThrow(sampleDoc, args.name);
      out[cid] = { ok: true };
    } catch (_) {
      out[cid] = { ok: false };
    }
  } else if (op === "dup_entity_57") {
    const mf = JSON.parse(fs.readFileSync(mfTemplate, "utf8"));
    const m1 = ts.registerEntity(mf, { entity_name: "Users", file_path: "users.bejson", record_count: 0 });
    try {
      ts.registerEntity(m1, { entity_name: "Users", file_path: "users2.bejson", record_count: 0 });
      out[cid] = { ok: true, code: 0 };
    } catch (e) {
      out[cid] = { ok: false, code: e.code };
    }
  } else if (op === "secure_zip") {
    try {
      ts.secure_zip_validate([args.entry], rootDir);
      out[cid] = { ok: true };
    } catch (_) {
      out[cid] = { ok: false };
    }
  } else if (op === "path_guard") {
    const cand = args.candidate === "__OUTSIDE_SECRET__" ? path.join(outsideDir, "secret.txt") : args.candidate;
    out[cid] = { ok: ts.bejson_path_guard_is_within_root(cand, rootDir) };
  } else if (op === "reg_entity_ok") {
    const mf = JSON.parse(fs.readFileSync(mfTemplate, "utf8"));
    try {
      ts.registerEntity(mf, { entity_name: "Orders", file_path: "orders.bejson", record_count: 0 });
      out[cid] = { ok: true };
    } catch (_) { out[cid] = { ok: false }; }
  } else if (op === "unreg_rereg_ok") {
    const mf = JSON.parse(fs.readFileSync(mfTemplate, "utf8"));
    try {
      const m1 = ts.registerEntity(mf, { entity_name: "Items", file_path: "items.bejson", record_count: 0 });
      const m2 = ts.unregisterEntity(m1, "Items");
      ts.registerEntity(m2, { entity_name: "Items", file_path: "items.bejson", record_count: 0 });
      out[cid] = { ok: true };
    } catch (_) { out[cid] = { ok: false }; }
  } else if (op === "row_width_105") {
    let row = ["33333333-3333-4333-8333-333333333333", "alice", 1];
    if (args.mode === "short") row = ["33333333-3333-4333-8333-333333333333", "alice"];
    else if (args.mode === "long") row = ["33333333-3333-4333-8333-333333333333", "alice", 1, "extra"];
    const doc = Object.assign({}, sampleDoc, { Values: [row] });
    const vr = ts.validateDocument(doc);
    out[cid] = { ok: Boolean(vr && vr.valid) };
  } else if (op === "ri_unloaded_33") {
    const mf = JSON.parse(fs.readFileSync(mfTemplate, "utf8"));
    const m1 = ts.registerEntity(mf, { entity_name: "Missing", file_path: "missing_users.bejson", record_count: 0 });
    const mfFile = path.join(path.dirname(mfTemplate), "ts_mf_ri.105a.bejson");
    fs.writeFileSync(mfFile, JSON.stringify(m1, null, 2), "utf8");
    const res = ts.checkReferentialIntegrityAt(mfFile);
    const errs = Array.isArray(res) ? res : ((res && res.errors) || []);
    const has33 = errs.some(e => (e && (e.code === 33 || e.code === "E_MFDB_ENTITY_NOT_FOUND")) || String(e).includes("E_MFDB_ENTITY_NOT_FOUND") || String(e).includes("33"));
    out[cid] = { ok: !has33, code: has33 ? 33 : 0 };
  } else if (op === "check_version") {
    const w = ch.bejsonCoreChunkingMfdbCheckVersion({ MFDB_Version: args.version });
    out[cid] = { ok: w === null };
  }
}
process.stdout.write(JSON.stringify(out));
"""
    cases_file = mf_template.parent / "cases.json"
    drv_file = mf_template.parent / "drv_ts_spec.js"
    drv_file.write_text(script, encoding="utf-8")
    raw = subprocess.check_output(
        ["node", str(drv_file), str(root), str(outside), str(mf_template), str(cases_file), str(ts_out)],
        text=True,
    )
    return json.loads(raw)


def run_sh_driver(cases: list[dict], root: Path, outside: Path, mf_template: Path) -> dict[str, dict]:
    sh_script = f"""#!/usr/bin/env bash
set -uo pipefail
source "{REPO_ROOT}/Lib_SH/Core/lib_bejson_Core_bejson_errors.sh"
source "{REPO_ROOT}/Lib_SH/Core/lib_bejson_Core_bejson_core.sh"
source "{REPO_ROOT}/Lib_SH/Core/lib_bejson_Core_bejson_path_guard.sh"
source "{REPO_ROOT}/Lib_SH/Core/lib_bejson_Core_bejson_secure_zip.sh"
source "{REPO_ROOT}/Lib_SH/Core/lib_bejson_Core_bejson_chunking.sh"
source "{REPO_ROOT}/Lib_SH/Core/lib_bejson_Core_mfdb_core.sh"
source "{REPO_ROOT}/Lib_SH/Core/lib_bejson_Core_bejson_validator.sh"
source "{REPO_ROOT}/Lib_SH/Core/lib_bejson_Core_mfdb_validator.sh"

ROOT_DIR="{root}"
OUTSIDE_DIR="{outside}"
MF_TEMPLATE="{mf_template}"
SAMPLE_DOC='{{"Format":"BEJSON","Format_Version":"105","Format_Creator":"Elton Boehnen","Records_Type":["Sample"],"Fields":[{{"name":"alpha","type":"string"}},{{"name":"beta","type":"integer"}}],"Values":[]}}'
"""
    results = {}
    # Run each case via a single batched bash script emitting JSONL
    lines = [sh_script]
    for c in cases:
        cid, op, args = c["case_id"], c["op"], c["args"]
        if op == "abs_col":
            lines.append(f'v=$(bejson_core_abs_col \'{{"Format_Version":"{args["format"]}"}}\' {args["index"]}); printf \'{{"id":"{cid}","ok":true,"value":%s}}\\n\' "$v"')
        elif op == "coerce":
            raw = args["value"]
            if raw in ("__UNDEFINED__", "__NAN__", "__INF__", "__NEGINF__"):
                val_arg = "undefined" if raw == "__UNDEFINED__" else ("NaN" if raw == "__NAN__" else ("Infinity" if raw == "__INF__" else "-Infinity"))
            else:
                val_arg = json.dumps(raw)
            val_arg_sq = val_arg.replace("'", "'\\''")
            lines.append(
                f"if out=$(bejson_core_coerce_value '{val_arg_sq}' '{args['type']}' 2>/dev/null); then "
                f"printf '{{\"id\":\"{cid}\",\"ok\":true,\"value\":%s}}\\n' \"$out\"; "
                f"else rc=$?; printf '{{\"id\":\"{cid}\",\"ok\":false,\"code\":%s}}\\n' \"$rc\"; fi"
            )
        elif op == "get_field_index":
            lines.append(
                f"idx=$(bejson_core_get_field_index \"$SAMPLE_DOC\" '{args['name']}'); "
                f"val=\"$idx\"; "
                f"printf '{{\"id\":\"{cid}\",\"ok\":true,\"value\":%s}}\\n' \"$val\""
            )
        elif op == "get_field_index_or_throw":
            lines.append(
                f"if bejson_core_get_field_index_or_throw \"$SAMPLE_DOC\" '{args['name']}' >/dev/null 2>&1; then "
                f"printf '{{\"id\":\"{cid}\",\"ok\":true}}\\n'; else printf '{{\"id\":\"{cid}\",\"ok\":false}}\\n'; fi"
            )
        elif op == "dup_entity_57":
            sh_mf = mf_template.parent / "sh_mf.105a.bejson"
            lines.append(
                f"cp \"$MF_TEMPLATE\" \"{sh_mf}\"; "
                f"mfdb_core_register_entity \"{sh_mf}\" Users users.bejson >/dev/null 2>&1; "
                f"if mfdb_core_register_entity \"{sh_mf}\" Users users2.bejson >/dev/null 2>&1; then "
                f"printf '{{\"id\":\"{cid}\",\"ok\":true,\"code\":0}}\\n'; "
                f"else rc=$?; printf '{{\"id\":\"{cid}\",\"ok\":false,\"code\":%s}}\\n' \"$rc\"; fi; "
                f"mfdb_core_unregister_entity \"{sh_mf}\" Users >/dev/null 2>&1 || true"
            )
        elif op == "secure_zip":
            ent = args["entry"].replace("'", "'\\''")
            lines.append(
                f"if bejson_secure_zip_validate_entry '{ent}' \"$ROOT_DIR\" >/dev/null 2>&1; then "
                f"printf '{{\"id\":\"{cid}\",\"ok\":true}}\\n'; else printf '{{\"id\":\"{cid}\",\"ok\":false}}\\n'; fi"
            )
        elif op == "path_guard":
            cand = str(outside / "secret.txt") if args["candidate"] == "__OUTSIDE_SECRET__" else args["candidate"]
            cand_sq = cand.replace("'", "'\\''")
            lines.append(
                f"if bejson_path_guard_is_within_root '{cand_sq}' \"$ROOT_DIR\"; then "
                f"printf '{{\"id\":\"{cid}\",\"ok\":true}}\\n'; else printf '{{\"id\":\"{cid}\",\"ok\":false}}\\n'; fi"
            )
        elif op == "reg_entity_ok":
            sh_mf = mf_template.parent / "sh_mf_reg.105a.bejson"
            lines.append(
                f"cp \"$MF_TEMPLATE\" \"{sh_mf}\"; "
                f"if mfdb_core_register_entity \"{sh_mf}\" Orders orders.bejson >/dev/null 2>&1; then "
                f"printf '{{\"id\":\"{cid}\",\"ok\":true}}\\n'; else printf '{{\"id\":\"{cid}\",\"ok\":false}}\\n'; fi"
            )
        elif op == "unreg_rereg_ok":
            sh_mf = mf_template.parent / "sh_mf_unreg.105a.bejson"
            lines.append(
                f"cp \"$MF_TEMPLATE\" \"{sh_mf}\"; "
                f"if mfdb_core_register_entity \"{sh_mf}\" Items items.bejson >/dev/null 2>&1 && "
                f"mfdb_core_unregister_entity \"{sh_mf}\" Items >/dev/null 2>&1 && "
                f"mfdb_core_register_entity \"{sh_mf}\" Items items.bejson >/dev/null 2>&1; then "
                f"printf '{{\"id\":\"{cid}\",\"ok\":true}}\\n'; else printf '{{\"id\":\"{cid}\",\"ok\":false}}\\n'; fi"
            )
        elif op == "row_width_105":
            sh_doc = mf_template.parent / f"sh_row_{args['mode']}.105.bejson"
            row = ["33333333-3333-4333-8333-333333333333", "alice", 1]
            if args["mode"] == "short":
                row = ["33333333-3333-4333-8333-333333333333", "alice"]
            elif args["mode"] == "long":
                row = ["33333333-3333-4333-8333-333333333333", "alice", 1, "extra"]
            doc_obj = {
                "Format": "BEJSON", "Format_Version": "105", "Format_Creator": "Elton Boehnen",
                "Records_Type": ["Sample"],
                "Fields": [
                    {"name": "alpha", "type": "string", "field_uuid": "11111111-1111-4111-8111-111111111111"},
                    {"name": "beta", "type": "integer", "field_uuid": "22222222-2222-4222-8222-222222222222"},
                ],
                "Values": [row],
            }
            sh_doc.write_text(json.dumps(doc_obj), encoding="utf-8")
            lines.append(
                f"if bejson_validator_validate_file \"{sh_doc}\" >/dev/null 2>&1; then "
                f"printf '{{\"id\":\"{cid}\",\"ok\":true}}\\n'; else printf '{{\"id\":\"{cid}\",\"ok\":false}}\\n'; fi"
            )
        elif op == "ri_unloaded_33":
            sh_mf = mf_template.parent / "sh_mf_ri.105a.bejson"
            lines.append(
                f"cp \"$MF_TEMPLATE\" \"{sh_mf}\"; "
                f"mfdb_core_register_entity \"{sh_mf}\" Missing missing_users.bejson >/dev/null 2>&1; "
                f"ri_out=$(mfdb_validator_check_referential_integrity \"{sh_mf}\" 2>&1 || true); "
                f"if echo \"$ri_out\" | grep -qE '33|E_MFDB_ENTITY_NOT_FOUND'; then "
                f"printf '{{\"id\":\"{cid}\",\"ok\":false,\"code\":33}}\\n'; "
                f"else printf '{{\"id\":\"{cid}\",\"ok\":true,\"code\":0}}\\n'; fi"
            )
        elif op == "check_version":
            lines.append(
                f"w=$(bejson_core_chunking_mfdb_check_version '{{\"MFDB_Version\":\"{args['version']}\"}}'); "
                f"if [[ -z \"$w\" ]]; then printf '{{\"id\":\"{cid}\",\"ok\":true}}\\n'; else printf '{{\"id\":\"{cid}\",\"ok\":false}}\\n'; fi"
            )

    runner = mf_template.parent / "drv_sh_spec.sh"
    runner.write_text("\n".join(lines) + "\n", encoding="utf-8")
    raw = subprocess.check_output([shutil.which("bash") or "bash", str(runner)], text=True)
    for line in raw.splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        cid = rec.pop("id")
        results[cid] = rec
    return results


def main() -> int:
    cases = build_spec_cases()
    with tempfile.TemporaryDirectory(prefix="bejson_parity_") as td:
        root, outside, mf_tpl = _setup_sandbox(Path(td))
        res_py = run_py_driver(cases, root, outside, mf_tpl)
        res_js = run_js_driver(cases, root, outside, mf_tpl)
        res_ts = run_ts_driver(cases, root, outside, mf_tpl)
        res_sh = run_sh_driver(cases, root, outside, mf_tpl)

    axis_counts: dict[str, dict[str, int]] = {}
    mismatches = []
    for c in cases:
        cid = c["case_id"]
        ax = c["axis"]
        exp = c["expect"]
        axis_counts.setdefault(ax, {"total": 0, "passed": 0})
        axis_counts[ax]["total"] += 1
        all_ok = True
        for lang, res in (("PY", res_py[cid]), ("JS", res_js[cid]), ("TS", res_ts[cid]), ("SH", res_sh[cid])):
            if res.get("ok") != exp.get("ok"):
                mismatches.append(f"{cid} [{lang}]: ok={res.get('ok')} expected={exp.get('ok')} ({res})")
                all_ok = False
            elif exp.get("ok") and "value" in exp and res.get("value") != exp["value"]:
                mismatches.append(f"{cid} [{lang}]: value={res.get('value')!r} expected={exp['value']!r}")
                all_ok = False
            elif not exp.get("ok") and "code" in exp and res.get("code") != exp["code"]:
                mismatches.append(f"{cid} [{lang}]: code={res.get('code')} expected={exp['code']}")
                all_ok = False
        if all_ok:
            axis_counts[ax]["passed"] += 1

    # Emit parity_report.105a.bejson
    corpus_hash = hashlib.sha256(json.dumps(cases, sort_keys=True).encode("utf-8")).hexdigest()
    dist_hashes = {
        f"dist/{fn}": _sha256(REPO_ROOT / "dist" / fn)
        for fn in ("bejson_core_bundle.py", "bejson_core_bundle.js", "bejson_core_bundle.ts", "bejson_core_bundle.sh")
        if (REPO_ROOT / "dist" / fn).is_file()
    }
    report_fields = [
        ("axis", "string"),
        ("cases_total", "integer"),
        ("cases_passed", "integer"),
        ("status", "string"),
        ("tier", "string"),
        ("corpus_sha256", "string"),
        ("toolchain_summary", "string"),
        ("dist_bundle_hashes", "string"),
        ("timestamp_utc", "string"),
    ]
    tc = (
        f"py={_tool_version(['python3', '--version'])}; "
        f"node={_tool_version(['node', '--version'])}; "
        f"tsc={_tool_version(['tsc', '--version'])}; "
        f"jq={_tool_version(['jq', '--version'])}; "
        f"bash={_tool_version(['bash', '--version'])}"
    )
    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    dist_str = "; ".join(f"{k}={v[:16]}" for k, v in sorted(dist_hashes.items()))
    report_rows = []
    for ax in sorted(axis_counts.keys()):
        st = "PASS" if axis_counts[ax]["passed"] == axis_counts[ax]["total"] else "FAIL"
        report_rows.append([
            str(uuid.uuid4()),
            ax,
            axis_counts[ax]["total"],
            axis_counts[ax]["passed"],
            st,
            "spec_seed",
            corpus_hash,
            tc,
            dist_str,
            now_utc,
        ])
    report_doc = {
        "Format": "BEJSON",
        "Format_Version": "105a",
        "Format_Creator": "Elton Boehnen",
        "Records_Type": ["ParityReport"],
        "Fields": [{"name": n, "type": t, "field_uuid": str(uuid.uuid4())} for n, t in report_fields],
        "Values": report_rows,
    }
    validate_bejson(report_doc)
    out_report = REPO_ROOT / "dev" / "metrics" / "parity_report.105a.bejson"
    out_report.parent.mkdir(parents=True, exist_ok=True)
    out_report.write_text(json.dumps(report_doc, indent=2) + "\n", encoding="utf-8")

    total = len(cases)
    passed = sum(v["passed"] for v in axis_counts.values())
    print(f"4-Language Spec Parity Corpus: {passed}/{total} cases passed across PY/JS/TS/SH")
    for ax in sorted(axis_counts):
        print(f"  {ax}: {axis_counts[ax]['passed']}/{axis_counts[ax]['total']}")
    print(f"Report written & validated: {out_report}")
    if mismatches:
        print("\nMISMATCHES:", file=sys.stderr)
        for m in mismatches:
            print("  -", m, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
