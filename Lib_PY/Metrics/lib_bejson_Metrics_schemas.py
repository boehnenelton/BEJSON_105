#!/usr/bin/env python3
"""
Library:         lib_bejson_Metrics_schemas.py
Family:          Metrics
Module Purpose:  Canonical BEJSON 105a Schema Factories for Fair Benchmark Metadata & Results
Architecture:    BEJSON 105a Integrity Era Schema Layer
Version:         2.0.0
Release_Version: 320
Date:            2026-12-06
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   7d5b9e3f-0a2c-4d4b-9f6e-2b3c4d5e6f81
License:         PolyForm-Noncommercial-1.0.0
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, Final, List, Tuple

if sys.version_info < (3, 10):
    raise RuntimeError("Python 3.10+ is required.")

_CORE_DIR: Path = Path(__file__).resolve().parent.parent / "Core"
if str(_CORE_DIR) not in sys.path:
    sys.path.insert(0, str(_CORE_DIR))

from lib_bejson_Core_bejson_core import bejson_core_define_field

RUN_METADATA_RECORD_TYPE: Final[str] = "BenchmarkRunMetadata"
BENCHMARK_RESULT_RECORD_TYPE: Final[str] = "BenchmarkResultRecord"

VALID_TRACKS: Final[Tuple[str, ...]] = ("T1", "T2", "T3", "T4")
VALID_IMPL_TIERS: Final[Tuple[str, ...]] = (
    "stdlib_c",
    "stdlib_pure",
    "third_party_c_rust",
    "third_party_pure",
)
VALID_MODES: Final[Tuple[str, ...]] = (
    "mode_a_raw",
    "mode_b_validated",
    "mode_storage",
    "mode_memory",
    "mode_token",
)
VALID_STATUSES: Final[Tuple[str, ...]] = ("PASS", "WARN_VARIANCE", "INVALID", "SKIPPED")

RUN_METADATA_FIELD_SPECS: Final[List[Tuple[str, str]]] = [
    ("run_id", "string"),
    ("timestamp_utc", "string"),
    ("os_name", "string"),
    ("kernel_version", "string"),
    ("arch", "string"),
    ("cpu_model", "string"),
    ("cpu_cores_logical", "integer"),
    ("cpu_freq_start_mhz", "number"),
    ("cpu_freq_end_mhz", "number"),
    ("ram_total_mb", "number"),
    ("is_termux", "boolean"),
    ("filesystem_type", "string"),
    ("mount_device_id", "integer"),
    ("python_version", "string"),
    ("python_implementation", "string"),
    ("libraries_105_release", "integer"),
    ("bejson_core_version", "string"),
    ("sqlite3_version", "string"),
    ("optional_drivers_csv", "string"),
    ("random_seed", "integer"),
    ("warmup_runs", "integer"),
    ("trial_runs", "integer"),
    ("row_scales_csv", "string"),
    ("execution_order_strategy", "string"),
    ("cache_mode", "string"),
    ("gc_mode", "string"),
]

BENCHMARK_RESULT_FIELD_SPECS: Final[List[Tuple[str, str]]] = [
    ("run_id", "string"),
    ("test_id", "string"),
    ("timestamp_utc", "string"),
    ("format_name", "string"),
    ("track", "string"),
    ("impl_tier", "string"),
    ("mode", "string"),
    ("scale_rows", "integer"),
    ("dataset_profile", "string"),
    ("metric_name", "string"),
    ("metric_unit", "string"),
    ("p50", "number"),
    ("iqr", "number"),
    ("p95", "number"),
    ("p99", "number"),
    ("min_val", "number"),
    ("max_val", "number"),
    ("cv_iqr_ratio", "number"),
    ("roundtrip_verified", "boolean"),
    ("validity_status", "string"),
    ("notes", "string"),
]


def _create_105a_skeleton(
    schema_name: str,
    record_type: str,
    field_specs: List[Tuple[str, str]],
) -> Dict[str, Any]:
    """Build a compliant BEJSON 105a document with Core-stamped field_uuid definitions."""
    doc: Dict[str, Any] = {
        "Format": "BEJSON",
        "Format_Version": "105a",
        "Format_Creator": "Elton Boehnen",
        "Records_Type": [record_type],
        "Schema_Name": schema_name,
        "Schema_Version": "2.0.0",
        "Fields": [],
        "Values": [],
    }
    for field_name, field_type in field_specs:
        bejson_core_define_field(doc, field_name, field_type)
    return doc


def create_run_metadata_document(
    schema_name: str = "FairBenchmarkRunMetadata",
) -> Dict[str, Any]:
    """Create a canonical BEJSON 105a run-environment metadata ledger."""
    return _create_105a_skeleton(
        schema_name=schema_name,
        record_type=RUN_METADATA_RECORD_TYPE,
        field_specs=RUN_METADATA_FIELD_SPECS,
    )


def create_benchmark_results_document(
    schema_name: str = "FairBenchmarkResultLedger",
) -> Dict[str, Any]:
    """Create a canonical BEJSON 105a benchmark distribution result ledger."""
    return _create_105a_skeleton(
        schema_name=schema_name,
        record_type=BENCHMARK_RESULT_RECORD_TYPE,
        field_specs=BENCHMARK_RESULT_FIELD_SPECS,
    )
