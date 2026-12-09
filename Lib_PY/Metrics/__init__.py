#!/usr/bin/env python3
"""
Library:         __init__.py (Metrics)
Family:          Metrics
Module Purpose:  Public Facade for BEJSON 105 Equal-Footing Benchmarking Family (v2.2.0)
Architecture:    BEJSON 105a Integrity Era Modular Library Family (Tiers 1-3 Complete)
Version:         2.2.0
Release_Version: 310
Date:            2026-12-06
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   9d7b3e1f-8a0c-4d2b-f74e-0b1c2d3e4f01
License:         PolyForm-Noncommercial-1.0.0
"""

from __future__ import annotations

import sys
from pathlib import Path

_METRICS_DIR: Path = Path(__file__).resolve().parent
if str(_METRICS_DIR) not in sys.path:
    sys.path.insert(0, str(_METRICS_DIR))

from lib_bejson_Metrics_cli import main as metrics_cli_main
from lib_bejson_Metrics_datasets import (
    DEFAULT_RANDOM_SEED,
    CanonicalDataset,
    generate_adversarial_dataset,
    generate_dataset,
    generate_flat_dataset,
    generate_sparse_dataset,
    generate_wide_dataset,
    verify_canonical_roundtrip,
)
from lib_bejson_Metrics_drivers import (
    BEJSON104aDriver,
    BEJSON105aDriver,
    BaseFormatDriver,
    CSVDriver,
    DriverCapabilities,
    JSONDriver,
    JSONLDriver,
    SQLiteDriver,
    TOMLDriver,
    get_available_drivers,
    get_detected_optional_drivers,
)
from lib_bejson_Metrics_errors import (
    E_METRICS_ENVIRONMENT_ERROR,
    E_METRICS_EXECUTION_FAILED,
    E_METRICS_FAIRNESS_VIOLATION,
    E_METRICS_LOCK_TIMEOUT,
    E_METRICS_SCHEMA_INVALID,
    ERR_METRICS_SUCCESS,
    MetricsLibraryError,
)
from lib_bejson_Metrics_harness import run_tier1_baseline_suite
from lib_bejson_Metrics_renderer import (
    render_benchmark_report_html,
    render_distribution_bar_svg,
    render_report_from_files,
)
from lib_bejson_Metrics_schemas import (
    BENCHMARK_RESULT_FIELD_SPECS,
    BENCHMARK_RESULT_RECORD_TYPE,
    RUN_METADATA_FIELD_SPECS,
    RUN_METADATA_RECORD_TYPE,
    create_benchmark_results_document,
    create_run_metadata_document,
)
from lib_bejson_Metrics_stats import (
    collect_environment_metadata,
    compute_distribution_stats,
)
from lib_bejson_Metrics_tier2 import run_tier2_production_suite
from lib_bejson_Metrics_tier3 import run_tier3_stress_suite
from lib_bejson_Metrics_tokens import (
    count_tokens_cl100k_regex,
    get_available_tokenizers,
    run_token_efficiency_suite,
)
from lib_bejson_Metrics_validator import (
    evaluate_validity_gates,
    validate_metadata_document,
    validate_results_document,
    validate_results_file,
)

__all__ = [
    "ERR_METRICS_SUCCESS",
    "E_METRICS_SCHEMA_INVALID",
    "E_METRICS_FAIRNESS_VIOLATION",
    "E_METRICS_ENVIRONMENT_ERROR",
    "E_METRICS_EXECUTION_FAILED",
    "E_METRICS_LOCK_TIMEOUT",
    "MetricsLibraryError",
    "RUN_METADATA_RECORD_TYPE",
    "RUN_METADATA_FIELD_SPECS",
    "BENCHMARK_RESULT_RECORD_TYPE",
    "BENCHMARK_RESULT_FIELD_SPECS",
    "create_run_metadata_document",
    "create_benchmark_results_document",
    "evaluate_validity_gates",
    "validate_metadata_document",
    "validate_results_document",
    "validate_results_file",
    "DEFAULT_RANDOM_SEED",
    "CanonicalDataset",
    "generate_flat_dataset",
    "generate_wide_dataset",
    "generate_sparse_dataset",
    "generate_adversarial_dataset",
    "generate_dataset",
    "verify_canonical_roundtrip",
    "compute_distribution_stats",
    "collect_environment_metadata",
    "DriverCapabilities",
    "BaseFormatDriver",
    "BEJSON104aDriver",
    "BEJSON105aDriver",
    "JSONDriver",
    "JSONLDriver",
    "CSVDriver",
    "SQLiteDriver",
    "TOMLDriver",
    "get_available_drivers",
    "get_detected_optional_drivers",
    "run_tier1_baseline_suite",
    "run_tier2_production_suite",
    "run_tier3_stress_suite",
    "count_tokens_cl100k_regex",
    "get_available_tokenizers",
    "run_token_efficiency_suite",
    "render_distribution_bar_svg",
    "render_benchmark_report_html",
    "render_report_from_files",
    "metrics_cli_main",
]
