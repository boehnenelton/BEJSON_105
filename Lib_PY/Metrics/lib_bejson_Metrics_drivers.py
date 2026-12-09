#!/usr/bin/env python3
"""
Library:         lib_bejson_Metrics_drivers.py
Family:          Metrics
Module Purpose:  Equal-Footing Format Drivers (Mode A Raw vs Mode B Validated/Atomic fsync)
Architecture:    Track-Classified Format Abstraction Layer (T1-T4)
Version:         2.0.1
Release_Version: 310
Date:            2026-12-06
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   f5d37a1b-8c0e-4f2d-b74a-0d1e2f3a4b91
License:         PolyForm-Noncommercial-1.0.0
"""

from __future__ import annotations

import csv
import io
import json
import logging
import os
import sqlite3
import sys
import tempfile
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

try:
    import tomllib
except ImportError:  # Python 3.10 fallback
    tomllib = None  # type: ignore[assignment]

try:
    import msgpack  # type: ignore[import-not-found]
except ImportError:
    msgpack = None  # type: ignore[assignment]

try:
    import yaml  # type: ignore[import-not-found]
except ImportError:
    yaml = None  # type: ignore[assignment]

try:
    import pyarrow as pa  # type: ignore[import-not-found]
    import pyarrow.parquet as pq  # type: ignore[import-not-found]
except ImportError:
    pa = None  # type: ignore[assignment]
    pq = None  # type: ignore[assignment]

if sys.version_info < (3, 10):
    raise RuntimeError("Python 3.10+ is required.")

_METRICS_DIR: Path = Path(__file__).resolve().parent
_CORE_DIR: Path = _METRICS_DIR.parent / "Core"
for _p in (_METRICS_DIR, _CORE_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from lib_bejson_Core_bejson_core import (
    bejson_core_add_record_105,
    bejson_core_atomic_write,
    bejson_core_create_104a,
    bejson_core_define_field,
    bejson_core_get_field_map,
    bejson_core_load_file,
)
from lib_bejson_Core_bejson_validator import validate_bejson
from lib_bejson_Metrics_datasets import CanonicalDataset
from lib_bejson_Metrics_errors import E_METRICS_ENVIRONMENT_ERROR, MetricsLibraryError

LOGGER_INSTANCE = logging.getLogger("lib_bejson_Metrics.drivers")


def _fsync_dir(directory: Path) -> None:
    """Flush parent directory metadata after atomic os.replace (POSIX durability parity)."""
    try:
        dir_fd = os.open(str(directory), os.O_RDONLY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
    except OSError:
        pass


def atomic_write_bytes(path: Path, payload: bytes) -> None:
    """Equivalent atomic temp-file + fsync + os.replace + dir fsync for non-BEJSON formats."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=".bench_tmp_")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(payload)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, str(path))
        _fsync_dir(path.parent)
    except Exception:
        if os.path.exists(tmp_name):
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
        raise


def validate_primitive_rows(
    fields: Sequence[Tuple[str, str]],
    rows: Sequence[Sequence[Any]],
) -> None:
    """
    Lean idiomatic Python primitive type validator matching BEJSON validator semantics,
    used for Mode B parity on schema-less formats (JSON, JSONL, MessagePack, YAML, TOML).
    """
    expected_len = len(fields)
    for r_idx, row in enumerate(rows):
        if len(row) != expected_len:
            raise ValueError(f"Row {r_idx} expected {expected_len} columns, got {len(row)}")
        for c_idx, (_, ftype) in enumerate(fields):
            val = row[c_idx]
            if val is None:
                continue
            if ftype == "string" and not isinstance(val, str):
                raise TypeError(f"Row {r_idx} col {c_idx} expected string")
            elif ftype == "integer" and (isinstance(val, bool) or not isinstance(val, int)):
                raise TypeError(f"Row {r_idx} col {c_idx} expected integer")
            elif ftype == "number" and (isinstance(val, bool) or not isinstance(val, (int, float))):
                raise TypeError(f"Row {r_idx} col {c_idx} expected number")
            elif ftype == "boolean" and not isinstance(val, bool):
                raise TypeError(f"Row {r_idx} col {c_idx} expected boolean")


@dataclass(frozen=True)
class DriverCapabilities:
    format_name: str
    file_ext: str
    track: str
    impl_tier: str
    supports_null: bool
    lossy_types: bool
    is_append_o1: bool
    is_dom_bound: bool
    native_validation: bool


class BaseFormatDriver:
    """Abstract equal-footing benchmark driver interface."""

    capabilities: DriverCapabilities

    def prepare_native(self, dataset: CanonicalDataset) -> Any:
        """Pre-construct format-native in-memory object before timed serialization."""
        return dataset

    def write_prepared_mode_a(self, prepared: Any, path: Path) -> None:
        self.write_mode_a(prepared, path)

    def write_prepared_mode_b(self, prepared: Any, dataset: CanonicalDataset, path: Path) -> None:
        self.write_mode_b(dataset, path)

    def write_mode_a(self, dataset: CanonicalDataset, path: Path) -> None:
        raise NotImplementedError

    def read_mode_a(self, path: Path, fields: Sequence[Tuple[str, str]]) -> List[List[Any]]:
        raise NotImplementedError

    def write_mode_b(self, dataset: CanonicalDataset, path: Path) -> None:
        raise NotImplementedError

    def read_mode_b(self, path: Path, fields: Sequence[Tuple[str, str]]) -> List[List[Any]]:
        raise NotImplementedError

    def lookup_by_id_warm(
        self,
        loaded_rows: Sequence[Sequence[Any]],
        target_id: str,
    ) -> Optional[Sequence[Any]]:
        for row in loaded_rows:
            if row and row[0] == target_id:
                return row
        return None

    def append_one(
        self,
        path: Path,
        fields: Sequence[Tuple[str, str]],
        new_row: Sequence[Any],
        *,
        durable_mode_b: bool,
    ) -> None:
        raise NotImplementedError


class BEJSON104aDriver(BaseFormatDriver):
    """BEJSON 104a driver backed by Lib_PY/Core (Release 310, stdlib _json)."""

    capabilities = DriverCapabilities(
        format_name="bejson_104a",
        file_ext=".104a.bejson",
        track="T1",
        impl_tier="stdlib_c",
        supports_null=True,
        lossy_types=False,
        is_append_o1=False,
        is_dom_bound=True,
        native_validation=True,
    )

    def prepare_native(self, dataset: CanonicalDataset) -> Dict[str, Any]:
        fields = [{"name": n, "type": t} for n, t in dataset.fields]
        values = [list(r) for r in dataset.rows]
        return bejson_core_create_104a(
            "BenchmarkRecord",
            fields,
            values,
            Schema_Name=f"Bench_{dataset.profile}",
        )

    def write_prepared_mode_a(self, prepared: Dict[str, Any], path: Path) -> None:
        path.write_text(json.dumps(prepared, separators=(",", ":")), encoding="utf-8")

    def write_prepared_mode_b(
        self,
        prepared: Dict[str, Any],
        dataset: CanonicalDataset,
        path: Path,
    ) -> None:
        res = validate_bejson(prepared, is_file=False)
        if not res.is_valid:
            raise ValueError(f"104a validation failed: {res.errors}")
        bejson_core_atomic_write(str(path), prepared)

    def write_mode_a(self, dataset: CanonicalDataset, path: Path) -> None:
        self.write_prepared_mode_a(self.prepare_native(dataset), path)

    def read_mode_a(self, path: Path, fields: Sequence[Tuple[str, str]]) -> List[List[Any]]:
        doc = json.loads(path.read_text(encoding="utf-8"))
        return doc["Values"]

    def write_mode_b(self, dataset: CanonicalDataset, path: Path) -> None:
        self.write_prepared_mode_b(self.prepare_native(dataset), dataset, path)

    def read_mode_b(self, path: Path, fields: Sequence[Tuple[str, str]]) -> List[List[Any]]:
        doc = bejson_core_load_file(str(path))
        if doc is None:
            raise ValueError("Failed to load 104a file")
        res = validate_bejson(doc, is_file=False)
        if not res.is_valid:
            raise ValueError(f"104a validation failed: {res.errors}")
        _ = bejson_core_get_field_map(doc)
        return doc["Values"]

    def append_one(
        self,
        path: Path,
        fields: Sequence[Tuple[str, str]],
        new_row: Sequence[Any],
        *,
        durable_mode_b: bool,
    ) -> None:
        doc = json.loads(path.read_text(encoding="utf-8"))
        doc["Values"].append(list(new_row))
        if durable_mode_b:
            res = validate_bejson(doc, is_file=False)
            if not res.is_valid:
                raise ValueError(f"104a validation failed: {res.errors}")
            bejson_core_atomic_write(str(path), doc)
        else:
            path.write_text(json.dumps(doc, separators=(",", ":")), encoding="utf-8")


class BEJSON105aDriver(BaseFormatDriver):
    """BEJSON 105a Integrity Era driver (field_uuid + record_uuid, single-pass Mode B)."""

    capabilities = DriverCapabilities(
        format_name="bejson_105a",
        file_ext=".105a.bejson",
        track="T2",
        impl_tier="stdlib_c",
        supports_null=True,
        lossy_types=False,
        is_append_o1=False,
        is_dom_bound=True,
        native_validation=True,
    )

    def prepare_native(self, dataset: CanonicalDataset) -> Dict[str, Any]:
        """
        Build canonical 105a document with field_uuid and record_uuid WITHOUT
        running per-cell validation twice (so Mode A stays Raw and Mode B validates once).
        """
        doc: Dict[str, Any] = {
            "Format": "BEJSON",
            "Format_Version": "105a",
            "Format_Creator": "Elton Boehnen",
            "Records_Type": ["BenchmarkRecord"],
            "Schema_Name": f"Bench_{dataset.profile}",
            "Fields": [],
            "Values": [],
        }
        for name, ftype in dataset.fields:
            bejson_core_define_field(doc, name, ftype)
        doc["Values"] = [[str(uuid.uuid4()), *row] for row in dataset.rows]
        return {k: v for k, v in doc.items() if not k.startswith("_")}

    def write_prepared_mode_a(self, prepared: Dict[str, Any], path: Path) -> None:
        path.write_text(json.dumps(prepared, separators=(",", ":")), encoding="utf-8")

    def write_prepared_mode_b(
        self,
        prepared: Dict[str, Any],
        dataset: CanonicalDataset,
        path: Path,
    ) -> None:
        res = validate_bejson(prepared, is_file=False)
        if not res.is_valid:
            raise ValueError(f"105a validation failed: {res.errors}")
        bejson_core_atomic_write(str(path), prepared)

    def write_mode_a(self, dataset: CanonicalDataset, path: Path) -> None:
        self.write_prepared_mode_a(self.prepare_native(dataset), path)

    def read_mode_a(self, path: Path, fields: Sequence[Tuple[str, str]]) -> List[List[Any]]:
        doc = json.loads(path.read_text(encoding="utf-8"))
        return [row[1:] for row in doc["Values"]]

    def write_mode_b(self, dataset: CanonicalDataset, path: Path) -> None:
        self.write_prepared_mode_b(self.prepare_native(dataset), dataset, path)

    def read_mode_b(self, path: Path, fields: Sequence[Tuple[str, str]]) -> List[List[Any]]:
        doc = bejson_core_load_file(str(path))
        if doc is None:
            raise ValueError("Failed to load 105a file")
        res = validate_bejson(doc, is_file=False)
        if not res.is_valid:
            raise ValueError(f"105a validation failed: {res.errors}")
        _ = bejson_core_get_field_map(doc)
        return [row[1:] for row in doc["Values"]]

    def append_one(
        self,
        path: Path,
        fields: Sequence[Tuple[str, str]],
        new_row: Sequence[Any],
        *,
        durable_mode_b: bool,
    ) -> None:
        doc = bejson_core_load_file(str(path))
        if doc is None:
            raise ValueError("Failed to load 105a file for append")
        bejson_core_add_record_105(doc, list(new_row))
        if durable_mode_b:
            res = validate_bejson(doc, is_file=False)
            if not res.is_valid:
                raise ValueError(f"105a validation failed: {res.errors}")
            bejson_core_atomic_write(str(path), doc)
        else:
            clean = {k: v for k, v in doc.items() if not k.startswith("_")}
            path.write_text(json.dumps(clean, separators=(",", ":")), encoding="utf-8")


class JSONDriver(BaseFormatDriver):
    """Standard JSON array-of-objects driver (stdlib _json)."""

    capabilities = DriverCapabilities(
        format_name="json",
        file_ext=".json",
        track="T1",
        impl_tier="stdlib_c",
        supports_null=True,
        lossy_types=False,
        is_append_o1=False,
        is_dom_bound=True,
        native_validation=False,
    )

    def prepare_native(self, dataset: CanonicalDataset) -> List[Dict[str, Any]]:
        return dataset.as_dicts()

    def write_prepared_mode_a(self, prepared: List[Dict[str, Any]], path: Path) -> None:
        path.write_text(json.dumps(prepared, separators=(",", ":")), encoding="utf-8")

    def write_prepared_mode_b(
        self,
        prepared: List[Dict[str, Any]],
        dataset: CanonicalDataset,
        path: Path,
    ) -> None:
        validate_primitive_rows(dataset.fields, dataset.rows)
        payload = json.dumps(prepared, separators=(",", ":")).encode("utf-8")
        atomic_write_bytes(path, payload)

    def write_mode_a(self, dataset: CanonicalDataset, path: Path) -> None:
        self.write_prepared_mode_a(self.prepare_native(dataset), path)

    def read_mode_a(self, path: Path, fields: Sequence[Tuple[str, str]]) -> List[List[Any]]:
        names = [n for n, _ in fields]
        objs = json.loads(path.read_text(encoding="utf-8"))
        return [[obj[n] for n in names] for obj in objs]

    def write_mode_b(self, dataset: CanonicalDataset, path: Path) -> None:
        self.write_prepared_mode_b(self.prepare_native(dataset), dataset, path)

    def read_mode_b(self, path: Path, fields: Sequence[Tuple[str, str]]) -> List[List[Any]]:
        rows = self.read_mode_a(path, fields)
        validate_primitive_rows(fields, rows)
        return rows

    def append_one(
        self,
        path: Path,
        fields: Sequence[Tuple[str, str]],
        new_row: Sequence[Any],
        *,
        durable_mode_b: bool,
    ) -> None:
        names = [n for n, _ in fields]
        objs = json.loads(path.read_text(encoding="utf-8"))
        objs.append(dict(zip(names, new_row)))
        raw = json.dumps(objs, separators=(",", ":")).encode("utf-8")
        if durable_mode_b:
            validate_primitive_rows(fields, [new_row])
            atomic_write_bytes(path, raw)
        else:
            path.write_bytes(raw)


class JSONLDriver(BaseFormatDriver):
    """Newline-delimited JSON (JSONL) driver (O(1) native append)."""

    capabilities = DriverCapabilities(
        format_name="jsonl",
        file_ext=".jsonl",
        track="T1",
        impl_tier="stdlib_c",
        supports_null=True,
        lossy_types=False,
        is_append_o1=True,
        is_dom_bound=False,
        native_validation=False,
    )

    def prepare_native(self, dataset: CanonicalDataset) -> List[Dict[str, Any]]:
        return dataset.as_dicts()

    @staticmethod
    def _encode_objs(objs: Sequence[Dict[str, Any]]) -> bytes:
        lines = [json.dumps(obj, separators=(",", ":")) for obj in objs]
        return ("\n".join(lines) + "\n").encode("utf-8")

    def write_prepared_mode_a(self, prepared: List[Dict[str, Any]], path: Path) -> None:
        path.write_bytes(self._encode_objs(prepared))

    def write_prepared_mode_b(
        self,
        prepared: List[Dict[str, Any]],
        dataset: CanonicalDataset,
        path: Path,
    ) -> None:
        validate_primitive_rows(dataset.fields, dataset.rows)
        atomic_write_bytes(path, self._encode_objs(prepared))

    def write_mode_a(self, dataset: CanonicalDataset, path: Path) -> None:
        self.write_prepared_mode_a(self.prepare_native(dataset), path)

    def read_mode_a(self, path: Path, fields: Sequence[Tuple[str, str]]) -> List[List[Any]]:
        names = [n for n, _ in fields]
        rows: List[List[Any]] = []
        with path.open("r", encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    obj = json.loads(line)
                    rows.append([obj[n] for n in names])
        return rows

    def write_mode_b(self, dataset: CanonicalDataset, path: Path) -> None:
        self.write_prepared_mode_b(self.prepare_native(dataset), dataset, path)

    def read_mode_b(self, path: Path, fields: Sequence[Tuple[str, str]]) -> List[List[Any]]:
        rows = self.read_mode_a(path, fields)
        validate_primitive_rows(fields, rows)
        return rows

    def append_one(
        self,
        path: Path,
        fields: Sequence[Tuple[str, str]],
        new_row: Sequence[Any],
        *,
        durable_mode_b: bool,
    ) -> None:
        names = [n for n, _ in fields]
        if durable_mode_b:
            validate_primitive_rows(fields, [new_row])
        line = json.dumps(dict(zip(names, new_row)), separators=(",", ":")) + "\n"
        with path.open("a", encoding="utf-8") as fh:
            fh.write(line)
            if durable_mode_b:
                fh.flush()
                os.fsync(fh.fileno())


class CSVDriver(BaseFormatDriver):
    """RFC-4180 CSV driver (stdlib _csv; string-only raw representation)."""

    capabilities = DriverCapabilities(
        format_name="csv",
        file_ext=".csv",
        track="T1",
        impl_tier="stdlib_c",
        supports_null=False,
        lossy_types=True,
        is_append_o1=True,
        is_dom_bound=False,
        native_validation=False,
    )

    def _cast_row(self, raw_row: Sequence[str], fields: Sequence[Tuple[str, str]]) -> List[Any]:
        out: List[Any] = []
        for val, (_, ftype) in zip(raw_row, fields):
            if val == "":
                out.append(None if ftype != "string" else "")
            elif ftype == "integer":
                out.append(int(val))
            elif ftype == "number":
                out.append(float(val))
            elif ftype == "boolean":
                out.append(val == "True")
            else:
                out.append(val)
        return out

    def write_mode_a(self, dataset: CanonicalDataset, path: Path) -> None:
        with path.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow([n for n, _ in dataset.fields])
            for row in dataset.rows:
                writer.writerow(["" if v is None else v for v in row])

    def read_mode_a(self, path: Path, fields: Sequence[Tuple[str, str]]) -> List[List[Any]]:
        rows: List[List[Any]] = []
        with path.open("r", encoding="utf-8", newline="") as fh:
            reader = csv.reader(fh)
            _ = next(reader, None)
            for raw_row in reader:
                rows.append(self._cast_row(raw_row, fields))
        return rows

    def write_mode_b(self, dataset: CanonicalDataset, path: Path) -> None:
        validate_primitive_rows(dataset.fields, dataset.rows)
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow([n for n, _ in dataset.fields])
        for row in dataset.rows:
            writer.writerow(["" if v is None else v for v in row])
        atomic_write_bytes(path, buf.getvalue().encode("utf-8"))

    def read_mode_b(self, path: Path, fields: Sequence[Tuple[str, str]]) -> List[List[Any]]:
        rows = self.read_mode_a(path, fields)
        validate_primitive_rows(fields, rows)
        return rows

    def append_one(
        self,
        path: Path,
        fields: Sequence[Tuple[str, str]],
        new_row: Sequence[Any],
        *,
        durable_mode_b: bool,
    ) -> None:
        if durable_mode_b:
            validate_primitive_rows(fields, [new_row])
        with path.open("a", encoding="utf-8", newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow(["" if v is None else v for v in new_row])
            if durable_mode_b:
                fh.flush()
                os.fsync(fh.fileno())


class SQLiteDriver(BaseFormatDriver):
    """Embedded SQLite 3 driver (Track T4, stdlib _sqlite3)."""

    capabilities = DriverCapabilities(
        format_name="sqlite",
        file_ext=".sqlite3",
        track="T4",
        impl_tier="stdlib_c",
        supports_null=True,
        lossy_types=False,
        is_append_o1=True,
        is_dom_bound=False,
        native_validation=True,
    )

    @staticmethod
    def _sql_type(ftype: str) -> str:
        if ftype == "integer":
            return "INTEGER"
        if ftype == "number":
            return "REAL"
        if ftype == "boolean":
            return "INTEGER"
        return "TEXT"

    def _write_impl(
        self,
        dataset: CanonicalDataset,
        path: Path,
        synchronous: str,
        *,
        run_vacuum: bool = False,
    ) -> None:
        if path.exists():
            path.unlink()
        conn = sqlite3.connect(str(path))
        try:
            conn.execute(f"PRAGMA synchronous={synchronous}")
            cols = []
            for idx, (name, ftype) in enumerate(dataset.fields):
                pk = " PRIMARY KEY" if idx == 0 else ""
                cols.append(f'"{name}" {self._sql_type(ftype)}{pk}')
            conn.execute(f"CREATE TABLE records ({', '.join(cols)})")
            placeholders = ", ".join(["?"] * len(dataset.fields))
            encoded_rows = [
                tuple(int(v) if isinstance(v, bool) else v for v in row)
                for row in dataset.rows
            ]
            with conn:
                conn.executemany(f"INSERT INTO records VALUES ({placeholders})", encoded_rows)
            if run_vacuum:
                conn.execute("VACUUM")
        finally:
            conn.close()

    def write_mode_a(self, dataset: CanonicalDataset, path: Path) -> None:
        self._write_impl(dataset, path, synchronous="OFF", run_vacuum=False)

    def write_mode_b(self, dataset: CanonicalDataset, path: Path) -> None:
        validate_primitive_rows(dataset.fields, dataset.rows)
        self._write_impl(dataset, path, synchronous="FULL", run_vacuum=False)

    def write_for_storage(self, dataset: CanonicalDataset, path: Path) -> None:
        """Write SQLite database and execute VACUUM prior to STR-01 disk measurement."""
        self._write_impl(dataset, path, synchronous="FULL", run_vacuum=True)

    def _read_impl(self, path: Path, fields: Sequence[Tuple[str, str]]) -> List[List[Any]]:
        bool_indices = [i for i, (_, t) in enumerate(fields) if t == "boolean"]
        conn = sqlite3.connect(str(path))
        try:
            cur = conn.execute("SELECT * FROM records")
            rows: List[List[Any]] = []
            for r in cur.fetchall():
                lst = list(r)
                for bi in bool_indices:
                    if lst[bi] is not None:
                        lst[bi] = bool(lst[bi])
                rows.append(lst)
            return rows
        finally:
            conn.close()

    def read_mode_a(self, path: Path, fields: Sequence[Tuple[str, str]]) -> List[List[Any]]:
        return self._read_impl(path, fields)

    def read_mode_b(self, path: Path, fields: Sequence[Tuple[str, str]]) -> List[List[Any]]:
        rows = self._read_impl(path, fields)
        validate_primitive_rows(fields, rows)
        return rows

    def open_connection(self, path: Path) -> sqlite3.Connection:
        """Open a reusable connection for warm indexed lookups (eliminating connect() churn)."""
        return sqlite3.connect(str(path))

    @staticmethod
    def lookup_by_id_on_conn(
        conn: sqlite3.Connection,
        pk_col: str,
        target_id: str,
    ) -> Optional[List[Any]]:
        """Execute primary-key B-tree lookup on an already-open SQLite connection."""
        row = conn.execute(
            f'SELECT * FROM records WHERE "{pk_col}" = ?',
            (target_id,),
        ).fetchone()
        return list(row) if row is not None else None

    def append_one(
        self,
        path: Path,
        fields: Sequence[Tuple[str, str]],
        new_row: Sequence[Any],
        *,
        durable_mode_b: bool,
    ) -> None:
        if durable_mode_b:
            validate_primitive_rows(fields, [new_row])
        conn = sqlite3.connect(str(path))
        try:
            conn.execute(f"PRAGMA synchronous={'FULL' if durable_mode_b else 'OFF'}")
            placeholders = ", ".join(["?"] * len(fields))
            encoded = tuple(int(v) if isinstance(v, bool) else v for v in new_row)
            with conn:
                conn.execute(f"INSERT INTO records VALUES ({placeholders})", encoded)
        finally:
            conn.close()


class TOMLDriver(BaseFormatDriver):
    """TOML driver using Python 3.11+ stdlib tomllib (no native null support)."""

    capabilities = DriverCapabilities(
        format_name="toml",
        file_ext=".toml",
        track="T1",
        impl_tier="stdlib_pure",
        supports_null=False,
        lossy_types=False,
        is_append_o1=False,
        is_dom_bound=True,
        native_validation=False,
    )

    @staticmethod
    def _encode_toml_value(val: Any) -> str:
        if isinstance(val, bool):
            return "true" if val else "false"
        if isinstance(val, int):
            return str(val)
        if isinstance(val, float):
            return repr(val)
        # ensure_ascii=False avoids illegal UTF-16 surrogate pairs in TOML 1.0
        return json.dumps(str(val), ensure_ascii=False)

    def _encode_dataset(self, dataset: CanonicalDataset) -> bytes:
        lines: List[str] = []
        names = [n for n, _ in dataset.fields]
        for row in dataset.rows:
            lines.append("[[records]]")
            for k, v in zip(names, row):
                if v is None:
                    continue
                lines.append(f"{k} = {self._encode_toml_value(v)}")
        return ("\n".join(lines) + "\n").encode("utf-8")

    def write_mode_a(self, dataset: CanonicalDataset, path: Path) -> None:
        path.write_bytes(self._encode_dataset(dataset))

    def read_mode_a(self, path: Path, fields: Sequence[Tuple[str, str]]) -> List[List[Any]]:
        if tomllib is None:
            raise MetricsLibraryError(
                "tomllib is unavailable on Python < 3.11.",
                error_code=E_METRICS_ENVIRONMENT_ERROR,
            )
        names = [n for n, _ in fields]
        parsed = tomllib.loads(path.read_text(encoding="utf-8"))
        recs = parsed.get("records", [])
        return [[rec.get(n, None) for n in names] for rec in recs]

    def write_mode_b(self, dataset: CanonicalDataset, path: Path) -> None:
        validate_primitive_rows(dataset.fields, dataset.rows)
        atomic_write_bytes(path, self._encode_dataset(dataset))

    def read_mode_b(self, path: Path, fields: Sequence[Tuple[str, str]]) -> List[List[Any]]:
        rows = self.read_mode_a(path, fields)
        validate_primitive_rows(fields, rows)
        return rows

    def append_one(
        self,
        path: Path,
        fields: Sequence[Tuple[str, str]],
        new_row: Sequence[Any],
        *,
        durable_mode_b: bool,
    ) -> None:
        if durable_mode_b:
            validate_primitive_rows(fields, [new_row])
        names = [n for n, _ in fields]
        block = ["[[records]]"]
        for k, v in zip(names, new_row):
            if v is not None:
                block.append(f"{k} = {self._encode_toml_value(v)}")
        payload = ("\n".join(block) + "\n").encode("utf-8")
        if durable_mode_b:
            existing = path.read_bytes() if path.exists() else b""
            atomic_write_bytes(path, existing + payload)
        else:
            with path.open("ab") as fh:
                fh.write(payload)


class MessagePackDriver(BaseFormatDriver):
    """Optional MessagePack binary driver (Track T3, third-party C extension)."""

    capabilities = DriverCapabilities(
        format_name="msgpack",
        file_ext=".msgpack",
        track="T3",
        impl_tier="third_party_c_rust",
        supports_null=True,
        lossy_types=False,
        is_append_o1=False,
        is_dom_bound=True,
        native_validation=False,
    )

    def prepare_native(self, dataset: CanonicalDataset) -> List[Dict[str, Any]]:
        return dataset.as_dicts()

    def write_prepared_mode_a(self, prepared: List[Dict[str, Any]], path: Path) -> None:
        path.write_bytes(msgpack.packb(prepared, use_bin_type=True))

    def write_prepared_mode_b(
        self,
        prepared: List[Dict[str, Any]],
        dataset: CanonicalDataset,
        path: Path,
    ) -> None:
        validate_primitive_rows(dataset.fields, dataset.rows)
        atomic_write_bytes(path, msgpack.packb(prepared, use_bin_type=True))

    def write_mode_a(self, dataset: CanonicalDataset, path: Path) -> None:
        self.write_prepared_mode_a(self.prepare_native(dataset), path)

    def read_mode_a(self, path: Path, fields: Sequence[Tuple[str, str]]) -> List[List[Any]]:
        names = [n for n, _ in fields]
        objs = msgpack.unpackb(path.read_bytes(), raw=False)
        return [[obj[n] for n in names] for obj in objs]

    def write_mode_b(self, dataset: CanonicalDataset, path: Path) -> None:
        self.write_prepared_mode_b(self.prepare_native(dataset), dataset, path)

    def read_mode_b(self, path: Path, fields: Sequence[Tuple[str, str]]) -> List[List[Any]]:
        rows = self.read_mode_a(path, fields)
        validate_primitive_rows(fields, rows)
        return rows

    def append_one(
        self,
        path: Path,
        fields: Sequence[Tuple[str, str]],
        new_row: Sequence[Any],
        *,
        durable_mode_b: bool,
    ) -> None:
        names = [n for n, _ in fields]
        objs = msgpack.unpackb(path.read_bytes(), raw=False)
        objs.append(dict(zip(names, new_row)))
        raw = msgpack.packb(objs, use_bin_type=True)
        if durable_mode_b:
            validate_primitive_rows(fields, [new_row])
            atomic_write_bytes(path, raw)
        else:
            path.write_bytes(raw)


class YAMLDriver(BaseFormatDriver):
    """Optional YAML driver (Track T1, CSafeLoader vs SafeLoader disclosed in impl_tier)."""

    def __init__(self) -> None:
        has_c = bool(yaml is not None and hasattr(yaml, "CSafeLoader"))
        self.capabilities = DriverCapabilities(
            format_name="yaml",
            file_ext=".yaml",
            track="T1",
            impl_tier="third_party_c_rust" if has_c else "third_party_pure",
            supports_null=True,
            lossy_types=False,
            is_append_o1=False,
            is_dom_bound=True,
            native_validation=False,
        )
        self._loader = yaml.CSafeLoader if has_c else yaml.SafeLoader
        self._dumper = yaml.CSafeDumper if (yaml is not None and hasattr(yaml, "CSafeDumper")) else yaml.SafeDumper

    def prepare_native(self, dataset: CanonicalDataset) -> List[Dict[str, Any]]:
        return dataset.as_dicts()

    def write_prepared_mode_a(self, prepared: List[Dict[str, Any]], path: Path) -> None:
        text = yaml.dump(prepared, Dumper=self._dumper, sort_keys=False, allow_unicode=True)
        path.write_text(text, encoding="utf-8")

    def write_prepared_mode_b(
        self,
        prepared: List[Dict[str, Any]],
        dataset: CanonicalDataset,
        path: Path,
    ) -> None:
        validate_primitive_rows(dataset.fields, dataset.rows)
        text = yaml.dump(prepared, Dumper=self._dumper, sort_keys=False, allow_unicode=True)
        atomic_write_bytes(path, text.encode("utf-8"))

    def write_mode_a(self, dataset: CanonicalDataset, path: Path) -> None:
        self.write_prepared_mode_a(self.prepare_native(dataset), path)

    def read_mode_a(self, path: Path, fields: Sequence[Tuple[str, str]]) -> List[List[Any]]:
        names = [n for n, _ in fields]
        objs = yaml.load(path.read_text(encoding="utf-8"), Loader=self._loader) or []
        return [[obj[n] for n in names] for obj in objs]

    def write_mode_b(self, dataset: CanonicalDataset, path: Path) -> None:
        self.write_prepared_mode_b(self.prepare_native(dataset), dataset, path)

    def read_mode_b(self, path: Path, fields: Sequence[Tuple[str, str]]) -> List[List[Any]]:
        rows = self.read_mode_a(path, fields)
        validate_primitive_rows(fields, rows)
        return rows

    def append_one(
        self,
        path: Path,
        fields: Sequence[Tuple[str, str]],
        new_row: Sequence[Any],
        *,
        durable_mode_b: bool,
    ) -> None:
        names = [n for n, _ in fields]
        objs = yaml.load(path.read_text(encoding="utf-8"), Loader=self._loader) or []
        objs.append(dict(zip(names, new_row)))
        text = yaml.dump(objs, Dumper=self._dumper, sort_keys=False, allow_unicode=True)
        if durable_mode_b:
            validate_primitive_rows(fields, [new_row])
            atomic_write_bytes(path, text.encode("utf-8"))
        else:
            path.write_text(text, encoding="utf-8")


class ParquetDriver(BaseFormatDriver):
    """Optional Apache Parquet columnar driver via pyarrow (Track T3)."""

    capabilities = DriverCapabilities(
        format_name="parquet",
        file_ext=".parquet",
        track="T3",
        impl_tier="third_party_c_rust",
        supports_null=True,
        lossy_types=False,
        is_append_o1=False,
        is_dom_bound=False,
        native_validation=True,
    )

    def prepare_native(self, dataset: CanonicalDataset) -> Any:
        cols: Dict[str, List[Any]] = {}
        for c_idx, (name, _) in enumerate(dataset.fields):
            cols[name] = [row[c_idx] for row in dataset.rows]
        return pa.table(cols)

    def write_prepared_mode_a(self, prepared: Any, path: Path) -> None:
        pq.write_table(prepared, str(path), compression="NONE")

    def write_prepared_mode_b(
        self,
        prepared: Any,
        dataset: CanonicalDataset,
        path: Path,
    ) -> None:
        validate_primitive_rows(dataset.fields, dataset.rows)
        buf = pa.BufferOutputStream()
        pq.write_table(prepared, buf, compression="NONE")
        atomic_write_bytes(path, buf.getvalue().to_pybytes())

    def write_mode_a(self, dataset: CanonicalDataset, path: Path) -> None:
        self.write_prepared_mode_a(self.prepare_native(dataset), path)

    def read_mode_a(self, path: Path, fields: Sequence[Tuple[str, str]]) -> List[List[Any]]:
        table = pq.read_table(str(path))
        col_lists = [table[name].to_pylist() for name, _ in fields]
        return [list(r) for r in zip(*col_lists)]

    def write_mode_b(self, dataset: CanonicalDataset, path: Path) -> None:
        self.write_prepared_mode_b(self.prepare_native(dataset), dataset, path)

    def read_mode_b(self, path: Path, fields: Sequence[Tuple[str, str]]) -> List[List[Any]]:
        rows = self.read_mode_a(path, fields)
        validate_primitive_rows(fields, rows)
        return rows

    def append_one(
        self,
        path: Path,
        fields: Sequence[Tuple[str, str]],
        new_row: Sequence[Any],
        *,
        durable_mode_b: bool,
    ) -> None:
        rows = self.read_mode_a(path, fields)
        rows.append(list(new_row))
        cols = {name: [r[i] for r in rows] for i, (name, _) in enumerate(fields)}
        table = pa.table(cols)
        if durable_mode_b:
            validate_primitive_rows(fields, [new_row])
            buf = pa.BufferOutputStream()
            pq.write_table(table, buf, compression="NONE")
            atomic_write_bytes(path, buf.getvalue().to_pybytes())
        else:
            pq.write_table(table, str(path), compression="NONE")


def get_detected_optional_drivers() -> List[str]:
    """Return names of optional third-party format drivers currently available in this environment."""
    detected: List[str] = []
    if msgpack is not None:
        detected.append("msgpack")
    if yaml is not None:
        detected.append("yaml")
    if pa is not None and pq is not None:
        detected.append("parquet")
    return sorted(detected)


def get_available_drivers(
    requested: Optional[Sequence[str]] = None,
) -> Dict[str, BaseFormatDriver]:
    """
    Build the registry of available equal-footing format drivers.
    Always includes stdlib drivers; auto-registers installed optional third-party drivers.
    """
    registry: Dict[str, BaseFormatDriver] = {
        "bejson_104a": BEJSON104aDriver(),
        "bejson_105a": BEJSON105aDriver(),
        "json": JSONDriver(),
        "jsonl": JSONLDriver(),
        "csv": CSVDriver(),
        "sqlite": SQLiteDriver(),
    }
    if tomllib is not None:
        registry["toml"] = TOMLDriver()
    if msgpack is not None:
        registry["msgpack"] = MessagePackDriver()
    if yaml is not None:
        registry["yaml"] = YAMLDriver()
    if pa is not None and pq is not None:
        registry["parquet"] = ParquetDriver()

    if requested is None:
        return registry

    selected: Dict[str, BaseFormatDriver] = {}
    for name in requested:
        if name not in registry:
            raise MetricsLibraryError(
                f"Requested format driver '{name}' is not available. Installed: {sorted(registry.keys())}",
                error_code=E_METRICS_ENVIRONMENT_ERROR,
            )
        selected[name] = registry[name]
    return selected
