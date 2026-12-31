#!/usr/bin/env python3
"""
Name:            lib_bejson_cli_ext_grid.py
Description:     In-memory (x, y) <-> UUID grid cache, validation, and atomic cell
                 write module for the cli_ext (lib_bejson_cli_ext_*) library family.
                 Delegates all Core I/O, locking, validation, and atomic persistence
                 strictly through lib_bejson_cli_ext_core.
VERSION:         1.0.0
Date:            2026-12-26
Author:          Elton Boehnen - boehnenelton2024@gmail.com - boehnenelton2024.pages.dev - github.com/boehnenelton
License:         PolyForm Noncommercial 1.0.0
Library:        lib_bejson_cli_ext_grid.py
Family:         CLI_Ext
Module Purpose: In-memory (x, y) <-> UUID grid cache, validation, and atomic cell
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Version:        1.0.0
Format_Creator: Elton Boehnen
RELATIONAL_ID:  a2e8d47d-e0e5-4f76-8122-b3588e589efe
Release_Version: 350
"""

from __future__ import annotations

import copy
import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

sys.dont_write_bytecode = True

from . import lib_bejson_cli_ext_core as ext_core  # noqa: E402

_POL002_TYPES = frozenset({"string", "integer", "number", "boolean"})


@dataclass(frozen=True)
class GridAxisField:
    """Single X-axis column entry in an in-memory GridCore cache (1-based)."""

    x: int
    field_uuid: str
    name: str
    field_type: str
    col_index: int


@dataclass
class GridCore:
    """Ephemeral in-memory (x, y) <-> UUID dual-index grid cache.

    Never persisted to disk and never attaches _bejson_* keys to the document.
    Coordinate contract (1-based):
      - x = 1..F  -> declared data field (x = 0 is immutable record_uuid)
      - y = 1..R  -> record row
    """

    format_version: str
    entity: Optional[str]
    fields_by_x: Dict[int, GridAxisField]
    x_by_field_uuid: Dict[str, int]
    records_by_y: Dict[int, str]
    y_by_record_uuid: Dict[str, int]
    row_index_by_record_uuid: Dict[str, int]
    source_sha256: Optional[str] = None

    @property
    def width(self) -> int:
        return len(self.fields_by_x)

    @property
    def height(self) -> int:
        return len(self.records_by_y)

    def resolve_cell(self, x: int, y: int, *, for_write: bool = False) -> Tuple[str, str, int, int, str]:
        """Resolve 1-based (x, y) -> (record_uuid, field_uuid, row_idx, col_idx, field_type)."""
        if not isinstance(x, int) or isinstance(x, bool) or not isinstance(y, int) or isinstance(y, bool):
            raise ext_core.ExtError(
                f"Grid coordinates must be integers, got ({x!r}, {y!r}).",
                code=ext_core.E_EXT_GRID_ERROR,
                exit_code=ext_core.EXIT_USAGE,
            )
        if x == 0:
            if for_write:
                raise ext_core.ExtError(
                    "Grid column x=0 is immutable record_uuid and cannot be overwritten.",
                    code=ext_core.E_EXT_GRID_ERROR,
                    exit_code=ext_core.EXIT_USAGE,
                )
            if y not in self.records_by_y:
                raise ext_core.ExtError(
                    f"Grid row y={y} out of bounds (valid: 1..{self.height}).",
                    code=ext_core.E_EXT_GRID_ERROR,
                    exit_code=ext_core.EXIT_USAGE,
                )
            rec_uuid = self.records_by_y[y]
            return rec_uuid, "record_uuid", self.row_index_by_record_uuid[rec_uuid], 0, "string"

        field_entry = self.fields_by_x.get(x)
        if field_entry is None:
            raise ext_core.ExtError(
                f"Grid column x={x} out of bounds (valid: 1..{self.width}).",
                code=ext_core.E_EXT_GRID_ERROR,
                exit_code=ext_core.EXIT_USAGE,
            )
        rec_uuid = self.records_by_y.get(y)
        if rec_uuid is None:
            raise ext_core.ExtError(
                f"Grid row y={y} out of bounds (valid: 1..{self.height}).",
                code=ext_core.E_EXT_GRID_ERROR,
                exit_code=ext_core.EXIT_USAGE,
            )
        return (
            rec_uuid,
            field_entry.field_uuid,
            self.row_index_by_record_uuid[rec_uuid],
            field_entry.col_index,
            field_entry.field_type,
        )

    def resolve_by_uuids(self, record_uuid: str, field_uuid: str) -> Tuple[int, int, str]:
        """Resolve (record_uuid, field_uuid) -> (row_idx, col_idx, field_type)."""
        row_idx = self.row_index_by_record_uuid.get(record_uuid)
        if row_idx is None:
            raise ext_core.ExtError(
                f"record_uuid {record_uuid!r} not found in GridCore cache.",
                code=ext_core.E_EXT_NOT_FOUND,
                exit_code=ext_core.EXIT_ERROR,
            )
        x = self.x_by_field_uuid.get(field_uuid)
        if x is None:
            raise ext_core.ExtError(
                f"field_uuid {field_uuid!r} not found in GridCore cache.",
                code=ext_core.E_EXT_NOT_FOUND,
                exit_code=ext_core.EXIT_ERROR,
            )
        field_entry = self.fields_by_x[x]
        return row_idx, field_entry.col_index, field_entry.field_type

    def to_summary_dict(self) -> Dict[str, Any]:
        """Compact agent-friendly summary of the in-memory GridCore cache."""
        return {
            "format_version": self.format_version,
            "entity": self.entity,
            "width": self.width,
            "height": self.height,
            "source_sha256": self.source_sha256,
            "fields": [
                {
                    "x": entry.x,
                    "name": entry.name,
                    "type": entry.field_type,
                    "field_uuid": entry.field_uuid,
                }
                for entry in self.fields_by_x.values()
            ],
        }


def _extract_entity_keys(doc: Dict[str, Any], entity: Optional[str]) -> Tuple[str, str, Optional[str]]:
    """Return (fields_key, values_key, resolved_entity) for 105/105a/105SF."""
    fmt = doc.get("Format_Version")
    if fmt == "105SF":
        if not entity:
            raise ext_core.ExtError(
                "Format 105SF requires entity name for grid_core.",
                code=ext_core.E_EXT_GRID_ERROR,
                exit_code=ext_core.EXIT_USAGE,
            )
        fkey = f"Fields_{entity}"
        vkey = f"Values_{entity}"
        if fkey not in doc or vkey not in doc:
            raise ext_core.ExtError(
                f"Entity {entity!r} not found in 105SF document.",
                code=ext_core.E_EXT_NOT_FOUND,
                exit_code=ext_core.EXIT_ERROR,
            )
        return fkey, vkey, entity
    if fmt in ("105", "105a"):
        return "Fields", "Values", None
    raise ext_core.ExtError(
        f"Unsupported Format_Version {fmt!r} for grid_core (expected 105, 105a, or 105SF).",
        code=ext_core.E_EXT_GRID_ERROR,
        exit_code=ext_core.EXIT_VALIDATION,
    )


def grid_core(
    doc: Dict[str, Any],
    *,
    entity: Optional[str] = None,
    source_sha256: Optional[str] = None,
) -> GridCore:
    """Build an ephemeral in-memory (x, y) <-> UUID GridCore cache from a BEJSON document."""
    fmt = str(doc.get("Format_Version", ""))
    fkey, vkey, resolved_entity = _extract_entity_keys(doc, entity)
    fields = doc.get(fkey)
    values = doc.get(vkey)
    if not isinstance(fields, list) or not isinstance(values, list):
        raise ext_core.ExtError(
            f"Document {fkey}/{vkey} must be lists.",
            code=ext_core.E_EXT_GRID_ERROR,
            exit_code=ext_core.EXIT_VALIDATION,
        )

    fields_by_x: Dict[int, GridAxisField] = {}
    x_by_field_uuid: Dict[str, int] = {}
    for idx, fobj in enumerate(fields, start=1):
        if not isinstance(fobj, dict):
            raise ext_core.ExtError(
                f"Field entry at x={idx} must be an object.",
                code=ext_core.E_EXT_GRID_ERROR,
                exit_code=ext_core.EXIT_VALIDATION,
            )
        fuid = fobj.get("field_uuid")
        fname = fobj.get("name")
        ftype = fobj.get("type")
        if not fuid or not fname or not ftype:
            raise ext_core.ExtError(
                f"Field entry at x={idx} missing mandatory field_uuid/name/type.",
                code=ext_core.E_EXT_GRID_ERROR,
                exit_code=ext_core.EXIT_VALIDATION,
            )
        if fuid in x_by_field_uuid:
            raise ext_core.ExtError(
                f"Duplicate field_uuid {fuid!r} encountered while building GridCore.",
                code=ext_core.E_EXT_GRID_ERROR,
                exit_code=ext_core.EXIT_VALIDATION,
            )
        fields_by_x[idx] = GridAxisField(
            x=idx,
            field_uuid=str(fuid),
            name=str(fname),
            field_type=str(ftype),
            col_index=idx,
        )
        x_by_field_uuid[str(fuid)] = idx

    records_by_y: Dict[int, str] = {}
    y_by_record_uuid: Dict[str, int] = {}
    row_index_by_record_uuid: Dict[str, int] = {}
    for ridx, row in enumerate(values):
        if not isinstance(row, list) or not row:
            raise ext_core.ExtError(
                f"Row at index {ridx} must be a non-empty list with record_uuid at row[0].",
                code=ext_core.E_EXT_GRID_ERROR,
                exit_code=ext_core.EXIT_VALIDATION,
            )
        ruid = str(row[0])
        if ruid in y_by_record_uuid:
            raise ext_core.ExtError(
                f"Duplicate record_uuid {ruid!r} encountered while building GridCore.",
                code=ext_core.E_EXT_GRID_ERROR,
                exit_code=ext_core.EXIT_VALIDATION,
            )
        y = ridx + 1
        records_by_y[y] = ruid
        y_by_record_uuid[ruid] = y
        row_index_by_record_uuid[ruid] = ridx

    return GridCore(
        format_version=fmt,
        entity=resolved_entity,
        fields_by_x=fields_by_x,
        x_by_field_uuid=x_by_field_uuid,
        records_by_y=records_by_y,
        y_by_record_uuid=y_by_record_uuid,
        row_index_by_record_uuid=row_index_by_record_uuid,
        source_sha256=source_sha256,
    )


def _validate_grid_cell_value(value: Any, ftype: str, fmt: str, x: int, y: int) -> Any:
    """Enforce strict P4 coercion (DECISION-01) and POL-002 on a single cell value."""
    if value is None:
        return None
    if fmt == "105a" and ftype not in _POL002_TYPES:
        raise ext_core.ExtError(
            f"POL-002 violation at ({x}, {y}): type {ftype!r} forbidden in Format 105a.",
            code=ext_core.E_EXT_GRID_ERROR,
            exit_code=ext_core.EXIT_VALIDATION,
        )
    if ftype in ("integer", "number") and isinstance(value, bool):
        raise ext_core.ExtError(
            f"Boolean rejected for numeric field at ({x}, {y}) (type={ftype}).",
            code=ext_core.E_EXT_GRID_ERROR,
            exit_code=ext_core.EXIT_VALIDATION,
        )
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        raise ext_core.ExtError(
            f"Non-finite float rejected at ({x}, {y}).",
            code=ext_core.E_EXT_GRID_ERROR,
            exit_code=ext_core.EXIT_VALIDATION,
        )
    if ftype == "integer":
        if not isinstance(value, int) or isinstance(value, bool):
            raise ext_core.ExtError(
                f"Expected integer at ({x}, {y}), got {type(value).__name__}.",
                code=ext_core.E_EXT_GRID_ERROR,
                exit_code=ext_core.EXIT_VALIDATION,
            )
        return value
    if ftype == "number":
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            raise ext_core.ExtError(
                f"Expected number at ({x}, {y}), got {type(value).__name__}.",
                code=ext_core.E_EXT_GRID_ERROR,
                exit_code=ext_core.EXIT_VALIDATION,
            )
        return value
    if ftype == "boolean":
        if not isinstance(value, bool):
            raise ext_core.ExtError(
                f"Expected boolean at ({x}, {y}), got {type(value).__name__}.",
                code=ext_core.E_EXT_GRID_ERROR,
                exit_code=ext_core.EXIT_VALIDATION,
            )
        return value
    if ftype == "string":
        if not isinstance(value, str):
            raise ext_core.ExtError(
                f"Expected string at ({x}, {y}), got {type(value).__name__}.",
                code=ext_core.E_EXT_GRID_ERROR,
                exit_code=ext_core.EXIT_VALIDATION,
            )
        return value
    if ftype == "array":
        if not isinstance(value, list):
            raise ext_core.ExtError(
                f"Expected array at ({x}, {y}), got {type(value).__name__}.",
                code=ext_core.E_EXT_GRID_ERROR,
                exit_code=ext_core.EXIT_VALIDATION,
            )
        json.dumps(value, ensure_ascii=False, allow_nan=False)
        return value
    if ftype == "object":
        if not isinstance(value, dict):
            raise ext_core.ExtError(
                f"Expected object at ({x}, {y}), got {type(value).__name__}.",
                code=ext_core.E_EXT_GRID_ERROR,
                exit_code=ext_core.EXIT_VALIDATION,
            )
        json.dumps(value, ensure_ascii=False, allow_nan=False)
        return value
    raise ext_core.ExtError(
        f"Unsupported field type {ftype!r} at ({x}, {y}).",
        code=ext_core.E_EXT_GRID_ERROR,
        exit_code=ext_core.EXIT_VALIDATION,
    )


def grid_core_validate_in_memory(doc: Dict[str, Any], *, entity: Optional[str] = None) -> Dict[str, Any]:
    """Validate a BEJSON 105/105a/105SF document strictly in memory via compiled Core."""
    clean_doc = ext_core.strip_transient_keys(doc)
    fmt = str(clean_doc.get("Format_Version", ""))
    try:
        serialized = json.dumps(clean_doc, ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError) as exc:
        return {
            "ok": False,
            "format_version": fmt,
            "entity": entity,
            "error_code": ext_core.E_EXT_GRID_ERROR,
            "errors": [f"Non-finite or unserializable JSON: {exc}"],
        }

    if fmt == "105SF":
        res = ext_core.bj.validate_sf_document(clean_doc)
        ok = bool(res.is_valid)
        return {
            "ok": ok,
            "format_version": fmt,
            "entity": entity,
            "error_code": 0 if ok else getattr(res, "error_code", ext_core.E_EXT_GRID_ERROR),
            "errors": [str(e) for e in getattr(res, "errors", [])],
        }
    if fmt in ("105", "105a"):
        res = ext_core.bj.validate_bejson(serialized, is_file=False)
        ok = bool(res.is_valid)
        return {
            "ok": ok,
            "format_version": fmt,
            "entity": None,
            "error_code": 0 if ok else getattr(res, "error_code", ext_core.E_EXT_GRID_ERROR),
            "errors": [str(e) for e in getattr(res, "errors", [])],
        }
    return {
        "ok": False,
        "format_version": fmt,
        "entity": entity,
        "error_code": ext_core.E_EXT_GRID_ERROR,
        "errors": [f"Unsupported Format_Version {fmt!r}."],
    }


def _normalize_replace_entry(entry: Any) -> Tuple[int, int, Any]:
    if isinstance(entry, dict):
        return entry["x"], entry["y"], entry["value"]
    if isinstance(entry, (tuple, list)) and len(entry) == 3:
        return entry[0], entry[1], entry[2]
    raise ext_core.ExtError(
        f"Invalid replacement entry {entry!r}; expected (x, y, value) or {{'x','y','value'}}.",
        code=ext_core.E_EXT_GRID_ERROR,
        exit_code=ext_core.EXIT_USAGE,
    )


def _normalize_copy_entry(entry: Any) -> Tuple[int, int, int, int]:
    if isinstance(entry, dict):
        return entry["src_x"], entry["src_y"], entry["dst_x"], entry["dst_y"]
    if isinstance(entry, (tuple, list)) and len(entry) == 4:
        return entry[0], entry[1], entry[2], entry[3]
    raise ext_core.ExtError(
        f"Invalid copy entry {entry!r}; expected (src_x, src_y, dst_x, dst_y) or dict.",
        code=ext_core.E_EXT_GRID_ERROR,
        exit_code=ext_core.EXIT_USAGE,
    )


def grid_core_write(
    file_path: Path | str,
    *,
    replacements: Optional[Sequence[Any]] = None,
    copies: Optional[Sequence[Any]] = None,
    entity: Optional[str] = None,
    dry_run: bool = False,
    expect_sha256: Optional[str] = None,
    lock_timeout: int = 10,
    journal_path: Optional[Path | str] = None,
) -> Dict[str, Any]:
    """Atomic in-memory grid_core write: index -> snapshot buffer -> validate -> commit.

    All operations run strictly inside one Core ResilientPIDLock with zero sidecar grid
    cache files and zero modifications to compiled Core bundles.
    """
    target = Path(file_path)
    if not target.is_file():
        raise ext_core.ExtError(
            f"Target file not found: {target}",
            code=ext_core.E_EXT_NOT_FOUND,
            exit_code=ext_core.EXIT_ERROR,
        )

    repl_list = [_normalize_replace_entry(e) for e in (replacements or ())]
    copy_list = [_normalize_copy_entry(e) for e in (copies or ())]

    with ext_core.bj.ResilientPIDLock(target, timeout_seconds=lock_timeout):
        live_sha256 = ext_core.sha256_file(target)
        if expect_sha256 and live_sha256 != expect_sha256:
            raise ext_core.ExtError(
                f"SHA-256 drift detected for {target}: expected {expect_sha256[:16]}, got {live_sha256[:16]}.",
                code=ext_core.E_EXT_GRID_DRIFT,
                exit_code=ext_core.EXIT_VALIDATION,
            )

        raw_doc = json.loads(target.read_text(encoding="utf-8"))
        fmt = str(raw_doc.get("Format_Version", ""))
        _fkey, vkey, resolved_entity = _extract_entity_keys(raw_doc, entity)
        grid = grid_core(raw_doc, entity=resolved_entity, source_sha256=live_sha256)
        clean_doc = ext_core.strip_transient_keys(copy.deepcopy(raw_doc))
        values = clean_doc[vkey]

        # Phase 1: Snapshot ALL source cells into an isolated read buffer first (prevents aliasing)
        buffered_copies: List[Tuple[int, int, str, str, int, int, str, Any]] = []
        for sx, sy, dx, dy in copy_list:
            _s_ruid, _s_fuid, s_ridx, s_cidx, _s_ftype = grid.resolve_cell(sx, sy, for_write=False)
            src_val = copy.deepcopy(values[s_ridx][s_cidx])
            d_ruid, d_fuid, d_ridx, d_cidx, d_ftype = grid.resolve_cell(dx, dy, for_write=True)
            buffered_copies.append((dx, dy, d_ruid, d_fuid, d_ridx, d_cidx, d_ftype, src_val))

        # Phase 2: Resolve all literal replacements
        staged_ops: List[Tuple[int, int, str, str, int, int, str, Any]] = list(buffered_copies)
        for dx, dy, val in repl_list:
            d_ruid, d_fuid, d_ridx, d_cidx, d_ftype = grid.resolve_cell(dx, dy, for_write=True)
            staged_ops.append((dx, dy, d_ruid, d_fuid, d_ridx, d_cidx, d_ftype, copy.deepcopy(val)))

        # Phase 3: Validate every replacement value and apply to cloned in-memory matrix
        changes: List[Dict[str, Any]] = []
        for dx, dy, d_ruid, d_fuid, d_ridx, d_cidx, d_ftype, new_val in staged_ops:
            validated_val = _validate_grid_cell_value(new_val, d_ftype, fmt, dx, dy)
            before_val = values[d_ridx][d_cidx]
            values[d_ridx][d_cidx] = validated_val
            changes.append({
                "x": dx,
                "y": dy,
                "record_uuid": d_ruid,
                "field_uuid": d_fuid,
                "before": before_val,
                "after": validated_val,
            })

        # Phase 4: Full in-memory Core validation before touching disk
        validation = grid_core_validate_in_memory(clean_doc, entity=resolved_entity)
        if not validation["ok"]:
            raise ext_core.ExtError(
                f"In-memory validation failed: {validation['errors']}",
                code=ext_core.E_EXT_GRID_ERROR,
                exit_code=ext_core.EXIT_VALIDATION,
            )

        if dry_run:
            return {
                "ok": True,
                "persisted": False,
                "dry_run": True,
                "source_sha256": live_sha256,
                "grid": grid.to_summary_dict(),
                "change_count": len(changes),
                "changes": changes,
                "validation": validation,
            }

        # Phase 5: Single atomic write via compiled Core with rollback journal
        jpath = Path(journal_path) if journal_path else Path(f"{target.resolve()}.mfdb_tx_journal.json")
        ext_core.write_rollback_journal(jpath, [target])
        try:
            if fmt == "105SF":
                ext_core.atomic_write_sf_strict(target, clean_doc)
            else:
                ext_core.atomic_write_json_strict(target, clean_doc)
        except Exception as exc:
            if jpath.is_file():
                ext_core.restore_rollback_journal(jpath)
            raise ext_core.ExtError(
                f"grid_core_write failed and rolled back: {exc}",
                code=ext_core.E_EXT_JOURNAL_ERROR,
                exit_code=ext_core.EXIT_ERROR,
            ) from exc
        else:
            ext_core.remove_rollback_journal(jpath)

        after_sha256 = ext_core.sha256_file(target)
        return {
            "ok": True,
            "persisted": True,
            "dry_run": False,
            "source_sha256": live_sha256,
            "after_sha256": after_sha256,
            "grid": grid.to_summary_dict(),
            "change_count": len(changes),
            "changes": changes,
            "validation": validation,
        }
