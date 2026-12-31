#!/usr/bin/env python3
"""
Name:            lib_bejson_cli_ext_core.py
Description:     Core leaf module for the cli_ext (lib_bejson_cli_ext_*) library family.
                 Imports and delegates all BEJSON reads, writes, locking (ResilientPIDLock),
                 atomic persistence (bejson_core_atomic_write / sf_core_atomic_write), and
                 validation directly to the compiled lib/bejson_core_bundle.py runtime.
                 Never pollutes or modifies polyglot Core bundles.
VERSION:         1.0.0
Date:            2026-12-26
Author:          Elton Boehnen - boehnenelton2024@gmail.com - boehnenelton2024.pages.dev - github.com/boehnenelton
License:         PolyForm Noncommercial 1.0.0
Library:        lib_bejson_cli_ext_core.py
Family:         CLI_Ext
Module Purpose: Core leaf module for the cli_ext (lib_bejson_cli_ext_*) library family.
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Version:        1.0.0
Format_Creator: Elton Boehnen
RELATIONAL_ID:  41d3e82e-4ec3-41ee-9a31-003c8f37a5ca
Release_Version: 350
"""

from __future__ import annotations

import ast
import base64
import hashlib
import importlib.util
import json
import logging
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence

sys.dont_write_bytecode = True


def _load_compiled_core_bundle():
    """Source compiled lib/bejson_core_bundle.py directly (zero duplicated Core primitives).

    Resolution order:
      1. CLI_BEJSON_CORE_PATH env var (explicit path to bejson_core_bundle.py)
      2. CLI_MFDB_LIB_DIR env var (directory containing bejson_core_bundle.py)
      3. Sibling tools/cli_bejson/lib/bejson_core_bundle.py
      4. Sibling tools/cli_mfdb/lib/bejson_core_bundle.py
    """
    tools_root = Path(__file__).resolve().parent.parent
    candidates: List[Path] = []
    core_override = os.environ.get("CLI_BEJSON_CORE_PATH")
    if core_override:
        candidates.append(Path(core_override).expanduser().resolve())
    lib_override = os.environ.get("CLI_MFDB_LIB_DIR")
    if lib_override:
        candidates.append(Path(lib_override).expanduser().resolve() / "bejson_core_bundle.py")
    candidates.extend([
        tools_root / "cli_bejson" / "lib" / "bejson_core_bundle.py",
        tools_root / "cli_mfdb" / "lib" / "bejson_core_bundle.py",
    ])
    for cand in candidates:
        if cand.is_file():
            spec = importlib.util.spec_from_file_location("bejson_core_bundle", str(cand))
            if spec and spec.loader:
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                return mod, cand
    raise RuntimeError(
        "Unable to locate compiled lib/bejson_core_bundle.py. "
        f"Searched: {[str(c) for c in candidates]}"
    )


bj, CORE_BUNDLE_PATH = _load_compiled_core_bundle()

VERSION = "1.0.0"

# cli_ext family error codes (660-669) - distinct from Core (1-159),
# cli_bejson_105 (670-678), cli_bejson_105a (680-689), cli_mfdb (690-699), cli_bejson (700-709)
E_EXT_INVALID_ARGUMENT = 660
E_EXT_STATE_ERROR = 661
E_EXT_NOT_FOUND = 662
E_EXT_JOURNAL_ERROR = 663
E_EXT_GRID_ERROR = 664
E_EXT_CORE_PARITY_FAILED = 665
E_EXT_GRID_DRIFT = 666

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_USAGE = 2
EXIT_VALIDATION = 30

# Canonical SHA-256 of the Release 320 Core bundle (with allow_nan=False)
REFERENCE_CORE_BUNDLE_SHA256 = "e8c41398183922aa888e4613d67c179015798b8e01da149f4736255b44178760"

# Python-only CLI extension symbols that MUST NEVER be added into polyglot Core bundles
FORBIDDEN_CORE_CLI_SYMBOLS = (
    "parse_sort_specs",
    "sort_rows_in_memory",
    "sort_records_in_memory",
    "apply_sort_persist",
    "LoadedChamberState",
    "parse_batch_payload",
    "check_core_parity",
    "GridCore",
    "grid_core",
    "grid_core_write",
)


class ExtError(RuntimeError):
    """Structured error raised by lib_bejson_cli_ext_* modules."""

    def __init__(self, message: str, *, code: int = E_EXT_INVALID_ARGUMENT, exit_code: int = EXIT_USAGE) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.exit_code = exit_code


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def strip_transient_keys(doc: Dict[str, Any]) -> Dict[str, Any]:
    """Return a shallow copy of doc with runtime _-prefixed keys removed."""
    return {k: v for k, v in doc.items() if not (isinstance(k, str) and k.startswith("_"))}


def atomic_write_json_strict(path: Path | str, payload: Any, *, indent: int = 2) -> None:
    """Delegate atomic JSON write (with allow_nan=False) directly to compiled Core."""
    del indent  # Core controls canonical serialization
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    # Pre-validate finiteness so callers receive ValueError on NaN/Infinity consistently
    json.dumps(payload, ensure_ascii=False, allow_nan=False)
    ok = bj.bejson_core_atomic_write(str(target), payload)
    if not ok:
        raise ExtError(
            f"Compiled Core bj.bejson_core_atomic_write failed for {target}.",
            code=E_EXT_STATE_ERROR,
            exit_code=EXIT_ERROR,
        )


def atomic_write_sf_strict(path: Path | str, payload: Dict[str, Any]) -> None:
    """Delegate atomic 105SF write (with allow_nan=False) directly to compiled Core."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    clean_payload = strip_transient_keys(payload)
    json.dumps(clean_payload, ensure_ascii=False, allow_nan=False)
    ok = bj.sf_core_atomic_write(str(target), clean_payload)
    if not ok:
        raise ExtError(
            f"Compiled Core bj.sf_core_atomic_write failed for {target}.",
            code=E_EXT_STATE_ERROR,
            exit_code=EXIT_ERROR,
        )


def sha256_file(path: Path | str) -> str:
    """Return hex SHA-256 digest of a file."""
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


# ---------------------------------------------------------------------------
# 1. Write-Ahead Rollback Journal (.mfdb_tx_journal.json)
# ---------------------------------------------------------------------------

def write_rollback_journal(journal_path: Path | str, touched_paths: Iterable[Path | str]) -> Path:
    """Write base64 original-bytes snapshot compatible with bj.mfdb_core_recover_journal()."""
    jpath = Path(journal_path)
    snapshot: Dict[str, str] = {}
    for p in touched_paths:
        target = Path(p).resolve()
        if target.is_file():
            snapshot[str(target)] = base64.b64encode(target.read_bytes()).decode("ascii")
    atomic_write_json_strict(jpath, snapshot)
    return jpath


def restore_rollback_journal(journal_path: Path | str) -> List[str]:
    """Restore original file bytes from a base64 rollback journal and remove the journal."""
    jpath = Path(journal_path)
    if not jpath.is_file():
        return []
    restored: List[str] = []
    try:
        data = json.loads(jpath.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ExtError(f"Corrupt rollback journal {jpath}: expected JSON object.", code=E_EXT_JOURNAL_ERROR, exit_code=EXIT_ERROR)
        for abs_fp, b64_bytes in data.items():
            raw = base64.b64decode(b64_bytes.encode("ascii"))
            dest = Path(abs_fp)
            dest.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp_name = tempfile.mkstemp(prefix=".ext_rb_", dir=str(dest.parent))
            try:
                with os.fdopen(fd, "wb") as fh:
                    fh.write(raw)
                    fh.flush()
                    os.fsync(fh.fileno())
                os.replace(tmp_name, dest)
                restored.append(abs_fp)
            except Exception:
                if os.path.exists(tmp_name):
                    os.unlink(tmp_name)
                raise
    finally:
        remove_rollback_journal(jpath)
    return restored


logger = logging.getLogger("lib_bejson_cli_ext_core")


def remove_rollback_journal(journal_path: Path | str) -> None:
    jpath = Path(journal_path)
    try:
        if jpath.exists():
            jpath.unlink()
    except OSError as exc:
        logger.warning("Failed to remove rollback journal %s: %s", jpath, exc)


# ---------------------------------------------------------------------------
# 2. Minimal CLI FSM / Loaded Chamber State Helpers
# ---------------------------------------------------------------------------

def load_chamber_state(state_path: Path | str, *, default_keys: Sequence[str] = ()) -> Dict[str, Any]:
    """Load persistent Loaded Chamber state JSON cleanly."""
    path = Path(state_path)
    base_selected = {k: None for k in default_keys}
    if not path.is_file():
        return {"selected": base_selected, "updated_at": None}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ExtError(f"Failed to read state file {path}: {exc}", code=E_EXT_STATE_ERROR, exit_code=EXIT_ERROR) from exc
    if not isinstance(data, dict):
        raise ExtError(f"State file {path} must contain a JSON object.", code=E_EXT_STATE_ERROR, exit_code=EXIT_ERROR)
    sel = data.get("selected")
    if not isinstance(sel, dict):
        sel = {}
    data["selected"] = {**base_selected, **sel}
    return data


def save_chamber_state(
    state_path: Path | str,
    state: Dict[str, Any],
    *,
    lock_timeout: int = 10,
) -> Dict[str, Any]:
    """Atomically persist Loaded Chamber state under Core bj.ResilientPIDLock with allow_nan=False."""
    payload = dict(state)
    payload["updated_at"] = _utc_now_iso()
    with bj.ResilientPIDLock(Path(state_path), timeout_seconds=lock_timeout):
        atomic_write_json_strict(state_path, payload)
    return payload


def select_chamber(state: Dict[str, Any], key: str, value: Any) -> Dict[str, Any]:
    sel = state.setdefault("selected", {})
    sel[key] = value
    return state


def clear_chamber(state: Dict[str, Any], key: Optional[str] = None) -> Dict[str, Any]:
    sel = state.setdefault("selected", {})
    if key is None or key == "all":
        for k in list(sel.keys()):
            sel[k] = None
    elif key in sel:
        sel[key] = None
    return state


# ---------------------------------------------------------------------------
# 3. Core Parity Enforcement (check_core_parity)
# ---------------------------------------------------------------------------

def find_core_cli_symbol_pollution(bundle_path: Path) -> List[str]:
    """Scan a Core bundle AST for Python-only CLI extension symbols."""
    src = bundle_path.read_text(encoding="utf-8")
    tree = ast.parse(src, filename=str(bundle_path))
    found: List[str] = []
    forbidden = set(FORBIDDEN_CORE_CLI_SYMBOLS)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.name in forbidden:
            found.append(node.name)
    return sorted(set(found))


def check_core_parity(
    tools_root: Path | str,
    *,
    expected_sha256: Optional[str] = REFERENCE_CORE_BUNDLE_SHA256,
) -> Dict[str, Any]:
    """Verify every lib/bejson_core_bundle.py under tools_root is byte-identical & unpolluted."""
    root = Path(tools_root).resolve()
    bundles = sorted(root.rglob("bejson_core_bundle.py"))
    violations: List[str] = []
    bundle_info: List[Dict[str, Any]] = []

    if not bundles:
        return {
            "ok": False,
            "error_code": E_EXT_CORE_PARITY_FAILED,
            "exit_code": EXIT_VALIDATION,
            "reference_sha256": expected_sha256,
            "bundles": [],
            "violations": [f"No bejson_core_bundle.py found under {root}"],
        }

    hashes: Dict[str, str] = {}
    for bpath in bundles:
        digest = sha256_file(bpath)
        hashes[str(bpath)] = digest
        polluted = find_core_cli_symbol_pollution(bpath)
        if polluted:
            violations.append(f"{bpath.relative_to(root)}: forbidden CLI symbol(s) in Core: {polluted}")
        if expected_sha256 and digest != expected_sha256:
            violations.append(f"{bpath.relative_to(root)}: SHA-256 mismatch ({digest[:16]} != {expected_sha256[:16]})")
        bundle_info.append({
            "path": str(bpath.relative_to(root)),
            "size": bpath.stat().st_size,
            "sha256": digest,
            "polluted_symbols": polluted,
        })

    unique_hashes = set(hashes.values())
    if len(unique_hashes) > 1:
        violations.append(f"Core bundles drifted across copies: {len(unique_hashes)} distinct SHA-256 digests.")

    ok = len(violations) == 0
    return {
        "ok": ok,
        "error_code": 0 if ok else E_EXT_CORE_PARITY_FAILED,
        "exit_code": EXIT_OK if ok else EXIT_VALIDATION,
        "reference_sha256": expected_sha256,
        "ext_sourced_core_path": str(CORE_BUNDLE_PATH),
        "ext_sourced_core_sha256": sha256_file(CORE_BUNDLE_PATH) if CORE_BUNDLE_PATH.is_file() else None,
        "bundles": bundle_info,
        "violations": violations,
    }
