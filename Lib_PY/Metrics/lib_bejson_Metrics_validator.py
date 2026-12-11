#!/usr/bin/env python3
"""
Library:         lib_bejson_Metrics_validator.py
Family:          Metrics
Module Purpose:  BEJSON 105a Ledger Validator & Mandatory Equal-Footing Fairness Gates
Architecture:    Layer-2 Integrity & Benchmark Validity Gatekeeper
Version:         2.0.0
Release_Version: 320
Date:            2026-12-06
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   9f7d1a5b-2c4e-4f6d-b18a-4d5e6f7a8b83
License:         PolyForm-Noncommercial-1.0.0
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Any, Dict, Final, List, Optional, Tuple

if sys.version_info < (3, 10):
    raise RuntimeError("Python 3.10+ is required.")

_METRICS_DIR: Path = Path(__file__).resolve().parent
_CORE_DIR: Path = _METRICS_DIR.parent / "Core"
for _p in (_METRICS_DIR, _CORE_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from lib_bejson_Core_bejson_core import bejson_core_get_field_map, bejson_core_load_file
from lib_bejson_Core_bejson_validator import validate_bejson
from lib_bejson_Metrics_errors import (
    E_METRICS_ENVIRONMENT_ERROR,
    E_METRICS_FAIRNESS_VIOLATION,
    E_METRICS_SCHEMA_INVALID,
    MetricsLibraryError,
)
from lib_bejson_Metrics_schemas import (
    BENCHMARK_RESULT_FIELD_SPECS,
    RUN_METADATA_FIELD_SPECS,
    VALID_IMPL_TIERS,
    VALID_MODES,
    VALID_STATUSES,
    VALID_TRACKS,
)

LOGGER_INSTANCE = logging.getLogger("lib_bejson_Metrics.validator")

CV_THRESHOLD_X86_64: Final[float] = 0.15
CV_THRESHOLD_ARM64_TERMUX: Final[float] = 0.25
CPU_FREQ_DROP_MAX_RATIO: Final[float] = 0.20

_NON_NEGATIVE_RESULT_FIELDS: Final[Tuple[str, ...]] = (
    "scale_rows",
    "p50",
    "iqr",
    "p95",
    "p99",
    "min_val",
    "max_val",
    "cv_iqr_ratio",
)


def evaluate_validity_gates(
    *,
    test_id: str,
    roundtrip_verified: bool,
    lossy_allowed: bool,
    mode: str,
    parity_enforced: bool,
    cv_iqr_ratio: float,
    is_termux_or_arm64: bool,
    cpu_freq_start_mhz: float = 0.0,
    cpu_freq_end_mhz: float = 0.0,
    mount_device_ids: Optional[List[int]] = None,
    ran_in_isolated_subprocess: bool = True,
) -> Tuple[str, List[str]]:
    """
    Evaluate the 5 mandatory benchmark validity gates.
    Returns (validity_status, reasons) where validity_status is 'PASS', 'WARN_VARIANCE', or 'INVALID'.
    """
    invalid_reasons: List[str] = []
    warn_reasons: List[str] = []

    # Gate 1: Round-Trip Equivalence Gate
    if not roundtrip_verified and not lossy_allowed:
        invalid_reasons.append("GATE_1_ROUNDTRIP_FAILED")

    # Gate 2: Parity Mode Violation Gate
    if mode == "mode_b_validated" and not parity_enforced:
        invalid_reasons.append("GATE_2_PARITY_VIOLATION")

    # Gate 3: Variance & Thermal Throttling Gate
    cv_limit = CV_THRESHOLD_ARM64_TERMUX if is_termux_or_arm64 else CV_THRESHOLD_X86_64
    if cv_iqr_ratio > cv_limit:
        warn_reasons.append(f"GATE_3_HIGH_VARIANCE({cv_iqr_ratio:.3f}>{cv_limit:.2f})")
    if cpu_freq_start_mhz > 0.0 and cpu_freq_end_mhz > 0.0:
        drop_ratio = (cpu_freq_start_mhz - cpu_freq_end_mhz) / cpu_freq_start_mhz
        if drop_ratio > CPU_FREQ_DROP_MAX_RATIO:
            invalid_reasons.append(f"GATE_3_CPU_THROTTLE_DROP({drop_ratio:.2%}>20%)")

    # Gate 4: Disk & Filesystem Consistency Gate
    if mount_device_ids is not None and len(set(mount_device_ids)) > 1:
        invalid_reasons.append("GATE_4_CROSS_MOUNT_INCONSISTENCY")

    # Gate 5: Process Isolation Gate (MEM-01 / MEM-02)
    if test_id in ("MEM-01", "MEM-02") and not ran_in_isolated_subprocess:
        invalid_reasons.append("GATE_5_SHARED_PROCESS_MEMORY_CONTAMINATION")

    if invalid_reasons:
        return "INVALID", invalid_reasons + warn_reasons
    if warn_reasons:
        return "WARN_VARIANCE", warn_reasons
    return "PASS", []


def validate_results_document(doc: Dict[str, Any]) -> Dict[str, Any]:
    """Validate a BEJSON 105a BenchmarkResultLedger document and enforce domain invariants."""
    core_res = validate_bejson(doc, is_file=False)
    if not core_res.is_valid:
        raise MetricsLibraryError(
            f"BEJSON 105a core validation failed: {core_res.errors}",
            error_code=E_METRICS_SCHEMA_INVALID,
        )
    if doc.get("Format_Version") != "105a":
        raise MetricsLibraryError(
            f"Expected Format_Version '105a', found '{doc.get('Format_Version')}'.",
            error_code=E_METRICS_SCHEMA_INVALID,
        )

    fmap = bejson_core_get_field_map(doc)
    required_names = [name for name, _ in BENCHMARK_RESULT_FIELD_SPECS]
    missing = [name for name in required_names if name not in fmap]
    if missing:
        raise MetricsLibraryError(
            f"BenchmarkResultLedger missing required fields: {missing}",
            error_code=E_METRICS_SCHEMA_INVALID,
        )

    invalid_count = 0
    warn_count = 0
    for idx, row in enumerate(doc.get("Values", [])):
        for num_field in _NON_NEGATIVE_RESULT_FIELDS:
            val = row[fmap[num_field]]
            if val is not None and float(val) < 0.0:
                raise MetricsLibraryError(
                    f"Row {idx} field '{num_field}' has negative value {val}.",
                    error_code=E_METRICS_FAIRNESS_VIOLATION,
                    gate_name="NON_NEGATIVE_BOUND",
                )

        p50 = float(row[fmap["p50"]])
        min_v = float(row[fmap["min_val"]])
        max_v = float(row[fmap["max_val"]])
        if not (min_v <= p50 <= max_v):
            raise MetricsLibraryError(
                f"Row {idx} violates ordering invariant min({min_v}) <= p50({p50}) <= max({max_v}).",
                error_code=E_METRICS_FAIRNESS_VIOLATION,
                gate_name="DISTRIBUTION_ORDERING",
            )

        track = row[fmap["track"]]
        impl_tier = row[fmap["impl_tier"]]
        mode = row[fmap["mode"]]
        status = row[fmap["validity_status"]]
        if track not in VALID_TRACKS:
            raise MetricsLibraryError(
                f"Row {idx} has unknown track '{track}'.",
                error_code=E_METRICS_SCHEMA_INVALID,
            )
        if impl_tier not in VALID_IMPL_TIERS:
            raise MetricsLibraryError(
                f"Row {idx} has unknown impl_tier '{impl_tier}'.",
                error_code=E_METRICS_SCHEMA_INVALID,
            )
        if mode not in VALID_MODES:
            raise MetricsLibraryError(
                f"Row {idx} has unknown mode '{mode}'.",
                error_code=E_METRICS_SCHEMA_INVALID,
            )
        if status not in VALID_STATUSES:
            raise MetricsLibraryError(
                f"Row {idx} has unknown validity_status '{status}'.",
                error_code=E_METRICS_SCHEMA_INVALID,
            )
        if status == "INVALID":
            invalid_count += 1
        elif status == "WARN_VARIANCE":
            warn_count += 1

    return {
        "valid": True,
        "record_count": len(doc.get("Values", [])),
        "invalid_rows": invalid_count,
        "warn_rows": warn_count,
    }


def validate_metadata_document(doc: Dict[str, Any]) -> Dict[str, Any]:
    """Validate a BEJSON 105a BenchmarkRunMetadata document."""
    core_res = validate_bejson(doc, is_file=False)
    if not core_res.is_valid:
        raise MetricsLibraryError(
            f"Run metadata BEJSON 105a core validation failed: {core_res.errors}",
            error_code=E_METRICS_SCHEMA_INVALID,
        )
    fmap = bejson_core_get_field_map(doc)
    missing = [name for name, _ in RUN_METADATA_FIELD_SPECS if name not in fmap]
    if missing:
        raise MetricsLibraryError(
            f"BenchmarkRunMetadata missing required fields: {missing}",
            error_code=E_METRICS_SCHEMA_INVALID,
        )
    return {"valid": True, "record_count": len(doc.get("Values", []))}


def validate_results_file(path: Path) -> Dict[str, Any]:
    """Load and validate a persisted BEJSON 105a benchmark_results file."""
    if not path.is_file():
        raise MetricsLibraryError(
            f"Metrics results file not found: {path}",
            error_code=E_METRICS_ENVIRONMENT_ERROR,
        )
    doc = bejson_core_load_file(str(path))
    if doc is None:
        raise MetricsLibraryError(
            f"Failed to parse BEJSON file: {path}",
            error_code=E_METRICS_SCHEMA_INVALID,
        )
    return validate_results_document(doc)
