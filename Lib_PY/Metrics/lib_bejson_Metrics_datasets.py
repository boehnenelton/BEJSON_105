#!/usr/bin/env python3
"""
Library:         lib_bejson_Metrics_datasets.py
Family:          Metrics
Module Purpose:  Deterministic Canonical Dataset Generators (seed=42) & Round-Trip Verifier
Architecture:    Equal-Footing Benchmark Canonical Data Layer
Version:         2.0.0
Release_Version: 320
Date:            2026-12-06
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   a08e2b6c-3d5f-4a7e-c29b-5e6f7a8b9c84
License:         PolyForm-Noncommercial-1.0.0
"""

from __future__ import annotations

import math
import random
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Final, List, Sequence, Tuple

if sys.version_info < (3, 10):
    raise RuntimeError("Python 3.10+ is required.")

_METRICS_DIR: Path = Path(__file__).resolve().parent
if str(_METRICS_DIR) not in sys.path:
    sys.path.insert(0, str(_METRICS_DIR))

from lib_bejson_Metrics_errors import E_METRICS_ENVIRONMENT_ERROR, MetricsLibraryError

DEFAULT_RANDOM_SEED: Final[int] = 42
DEFAULT_WIDE_COLUMN_COUNT: Final[int] = 50
DEFAULT_SPARSE_NULL_RATIO: Final[float] = 0.40

_CATEGORIES: Final[Tuple[str, ...]] = ("compute", "storage", "network", "security", "telemetry")
_STATUSES: Final[Tuple[str, ...]] = ("active", "pending", "archived", "degraded")


@dataclass(frozen=True)
class CanonicalDataset:
    """In-memory canonical tabular dataset shared across all benchmark format drivers."""

    profile: str
    seed: int
    row_count: int
    fields: Tuple[Tuple[str, str], ...]  # ((field_name, bejson_primitive_type), ...)
    rows: Tuple[Tuple[Any, ...], ...]    # Positional rows aligned to `fields`

    def as_dicts(self) -> List[Dict[str, Any]]:
        names = [name for name, _ in self.fields]
        return [dict(zip(names, row)) for row in self.rows]

    def canonical_payload_bytes(self) -> int:
        """Compute deterministic raw UTF-8 payload byte count of values (excluding keys/formatting)."""
        total = 0
        for row in self.rows:
            for val in row:
                if val is not None:
                    total += len(str(val).encode("utf-8"))
        return total


def generate_flat_dataset(row_count: int, seed: int = DEFAULT_RANDOM_SEED) -> CanonicalDataset:
    """Generate homogeneous 8-column tabular primitive records."""
    rng = random.Random(seed)
    base_ts = datetime(2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    fields: Tuple[Tuple[str, str], ...] = (
        ("record_id", "string"),
        ("entity_name", "string"),
        ("category_code", "string"),
        ("status_state", "string"),
        ("metric_score", "number"),
        ("event_count", "integer"),
        ("is_active", "boolean"),
        ("created_at", "string"),
    )
    rows: List[Tuple[Any, ...]] = []
    for i in range(row_count):
        ts = (base_ts + timedelta(seconds=i * 37)).strftime("%Y-%m-%dT%H:%M:%SZ")
        rows.append(
            (
                f"rec-{i:07d}",
                f"node_{rng.randint(1000, 9999)}_{i}",
                rng.choice(_CATEGORIES),
                rng.choice(_STATUSES),
                round(rng.uniform(0.0, 100.0), 4),
                rng.randint(0, 50000),
                bool(rng.getrandbits(1)),
                ts,
            )
        )
    return CanonicalDataset(
        profile="flat",
        seed=seed,
        row_count=row_count,
        fields=fields,
        rows=tuple(rows),
    )


def generate_wide_dataset(
    row_count: int,
    column_count: int = DEFAULT_WIDE_COLUMN_COUNT,
    seed: int = DEFAULT_RANDOM_SEED,
) -> CanonicalDataset:
    """Generate wide-schema tabular records (50+ realistic snake_case columns)."""
    if column_count < 10:
        raise MetricsLibraryError(
            f"Wide dataset requires >= 10 columns, got {column_count}.",
            error_code=E_METRICS_ENVIRONMENT_ERROR,
        )
    rng = random.Random(seed + 101)
    field_list: List[Tuple[str, str]] = [("record_id", "string")]
    type_cycle = ("string", "integer", "number", "boolean")
    for c in range(1, column_count):
        ftype = type_cycle[(c - 1) % len(type_cycle)]
        field_list.append((f"telemetry_col_{c:02d}_{ftype}", ftype))

    rows: List[Tuple[Any, ...]] = []
    for i in range(row_count):
        row: List[Any] = [f"wide-{i:07d}"]
        for c in range(1, column_count):
            ftype = field_list[c][1]
            if ftype == "string":
                row.append(f"val_{c:02d}_{rng.randint(100, 999)}")
            elif ftype == "integer":
                row.append(rng.randint(-10000, 100000))
            elif ftype == "number":
                row.append(round(rng.uniform(-500.0, 500.0), 3))
            else:
                row.append(bool(rng.getrandbits(1)))
        rows.append(tuple(row))

    return CanonicalDataset(
        profile=f"wide_{column_count}",
        seed=seed,
        row_count=row_count,
        fields=tuple(field_list),
        rows=tuple(rows),
    )


def generate_sparse_dataset(
    row_count: int,
    null_ratio: float = DEFAULT_SPARSE_NULL_RATIO,
    seed: int = DEFAULT_RANDOM_SEED,
) -> CanonicalDataset:
    """Generate 20-column sparse tabular records with deterministic null density."""
    rng = random.Random(seed + 202)
    field_list: List[Tuple[str, str]] = [("record_id", "string")]
    type_cycle = ("string", "integer", "number", "boolean")
    for c in range(1, 20):
        ftype = type_cycle[(c - 1) % len(type_cycle)]
        field_list.append((f"sparse_attr_{c:02d}", ftype))

    rows: List[Tuple[Any, ...]] = []
    for i in range(row_count):
        row: List[Any] = [f"sparse-{i:07d}"]
        for c in range(1, 20):
            if rng.random() < null_ratio:
                row.append(None)
                continue
            ftype = field_list[c][1]
            if ftype == "string":
                row.append(f"s_{rng.randint(10, 9999)}")
            elif ftype == "integer":
                row.append(rng.randint(1, 99999))
            elif ftype == "number":
                row.append(round(rng.uniform(0.01, 999.99), 4))
            else:
                row.append(bool(rng.getrandbits(1)))
        rows.append(tuple(row))

    return CanonicalDataset(
        profile=f"sparse_{int(round(null_ratio * 100))}",
        seed=seed,
        row_count=row_count,
        fields=tuple(field_list),
        rows=tuple(rows),
    )


def generate_adversarial_dataset(
    row_count: int = 100,
    seed: int = DEFAULT_RANDOM_SEED,
) -> CanonicalDataset:
    """Generate adversarial edge-case payloads (quotes, CRLF, emoji, RTL, null vs '', 0 vs False)."""
    rng = random.Random(seed + 303)
    fields: Tuple[Tuple[str, str], ...] = (
        ("record_id", "string"),
        ("quoted_text", "string"),
        ("unicode_payload", "string"),
        ("empty_or_null", "string"),
        ("boundary_int", "integer"),
        ("precision_float", "number"),
        ("bool_flag", "boolean"),
    )
    tricky_strings = (
        'alpha, "quoted", \\backslash\\',
        "line1\nline2\r\nline3\ttab",
        "  leading and trailing spaces  ",
        "NO",
        "true",
        "null",
        "",
    )
    unicode_samples = (
        "rocket 🚀 fire 🔥 earth 🌍",
        "مرحبا بالعالم",
        "日本語テストデータ",
        "combining e\u0301 accent",
    )
    boundary_ints = (0, 1, -1, 2**31 - 1, -(2**31), 2**53 - 1)
    precision_floats = (0.0, -0.0, 1e-6, 3.141592653589793, 9876543.210987)

    rows: List[Tuple[Any, ...]] = []
    for i in range(row_count):
        empty_or_null = None if (i % 3 == 0) else ("" if (i % 3 == 1) else "non-empty")
        rows.append(
            (
                f"adv-{i:07d}",
                tricky_strings[i % len(tricky_strings)],
                unicode_samples[i % len(unicode_samples)],
                empty_or_null,
                boundary_ints[i % len(boundary_ints)],
                precision_floats[i % len(precision_floats)],
                bool(i % 2 == 0) if rng.random() > 0.0 else False,
            )
        )
    return CanonicalDataset(
        profile="adversarial",
        seed=seed,
        row_count=row_count,
        fields=fields,
        rows=tuple(rows),
    )


def generate_dataset(
    profile: str,
    row_count: int,
    seed: int = DEFAULT_RANDOM_SEED,
) -> CanonicalDataset:
    """Dispatch canonical dataset generation by profile name."""
    if profile == "flat":
        return generate_flat_dataset(row_count=row_count, seed=seed)
    if profile == "wide_50":
        return generate_wide_dataset(row_count=row_count, column_count=50, seed=seed)
    if profile == "sparse_40":
        return generate_sparse_dataset(row_count=row_count, null_ratio=0.40, seed=seed)
    if profile == "adversarial":
        return generate_adversarial_dataset(row_count=row_count, seed=seed)
    raise MetricsLibraryError(
        f"Unsupported dataset profile '{profile}'.",
        error_code=E_METRICS_ENVIRONMENT_ERROR,
    )


def _values_strictly_equal(expected: Any, actual: Any) -> bool:
    """Strict type-aware equality (prevents True == 1, '' == None, or '42' == 42)."""
    if expected is None or actual is None:
        return expected is None and actual is None
    if isinstance(expected, bool) or isinstance(actual, bool):
        return type(expected) is type(actual) and expected == actual
    if isinstance(expected, int) and isinstance(actual, int):
        return expected == actual
    if isinstance(expected, float) and isinstance(actual, (int, float)) and not isinstance(actual, bool):
        return math.isclose(expected, float(actual), rel_tol=1e-12, abs_tol=1e-12)
    return type(expected) is type(actual) and expected == actual


def verify_canonical_roundtrip(
    expected: CanonicalDataset,
    actual_rows: Sequence[Sequence[Any]],
) -> Tuple[bool, str]:
    """
    Verify exact row-count, column-count, type, and value equivalence between
    the canonical dataset and deserialized rows before timing begins.
    """
    if len(actual_rows) != expected.row_count:
        return False, f"Row count mismatch: expected {expected.row_count}, got {len(actual_rows)}"
    col_count = len(expected.fields)
    for r_idx, (exp_row, act_row) in enumerate(zip(expected.rows, actual_rows)):
        if len(act_row) != col_count:
            return False, f"Row {r_idx} column count mismatch: expected {col_count}, got {len(act_row)}"
        for c_idx, (exp_val, act_val) in enumerate(zip(exp_row, act_row)):
            if not _values_strictly_equal(exp_val, act_val):
                fname = expected.fields[c_idx][0]
                return (
                    False,
                    f"Mismatch at row {r_idx} col '{fname}': "
                    f"expected {exp_val!r} ({type(exp_val).__name__}), "
                    f"got {act_val!r} ({type(act_val).__name__})",
                )
    return True, "OK"
