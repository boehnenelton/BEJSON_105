#!/usr/bin/env python3
"""
Library:         lib_bejson_Metrics_errors.py
Family:          Metrics
Module Purpose:  Centralized Family Error Code Registry (Allocated Range: 580 - 584)
Architecture:    BEJSON Error Registry Standard (Policy §7.5)
Version:         2.0.0
Release_Version: 320
Date:            2026-12-06
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
Format_Creator:  Elton Boehnen
RELATIONAL_ID:   6c4a8d2e-9f1b-4c3a-8e5d-1a2b3c4d5e80
License:         PolyForm-Noncommercial-1.0.0
"""

from __future__ import annotations

import sys
from typing import Dict, Final, Optional

if sys.version_info < (3, 10):
    raise RuntimeError("Python 3.10+ is required.")

# Policy §7.5: Allocated Metrics Family Error Range (580 - 584)
ERR_METRICS_SUCCESS: Final[int] = 0
E_METRICS_SCHEMA_INVALID: Final[int] = 580
E_METRICS_FAIRNESS_VIOLATION: Final[int] = 581
E_METRICS_ENVIRONMENT_ERROR: Final[int] = 582
E_METRICS_EXECUTION_FAILED: Final[int] = 583
E_METRICS_LOCK_TIMEOUT: Final[int] = 584

# Backward-compatible aliases mapped strictly within 580 - 584
E_METRICS_NEGATIVE_VALUE: Final[int] = E_METRICS_FAIRNESS_VIOLATION
E_METRICS_MISSING_SOURCE: Final[int] = E_METRICS_ENVIRONMENT_ERROR
E_METRICS_RENDER_FAILED: Final[int] = E_METRICS_EXECUTION_FAILED

METRICS_ERROR_RANGE: Final[tuple[int, int]] = (580, 584)

ERROR_DESCRIPTIONS: Final[Dict[int, str]] = {
    ERR_METRICS_SUCCESS: "Operation completed successfully.",
    E_METRICS_SCHEMA_INVALID: "BEJSON 105a metrics ledger failed structural or schema validation.",
    E_METRICS_FAIRNESS_VIOLATION: "Benchmark run violated a mandatory equal-footing fairness or bound gate.",
    E_METRICS_ENVIRONMENT_ERROR: "Required runtime source, format driver, or environment precondition is unavailable.",
    E_METRICS_EXECUTION_FAILED: "Benchmark trial execution, subprocess worker, or report generation failed.",
    E_METRICS_LOCK_TIMEOUT: "Timed out acquiring ResilientPIDLock or failed atomic 105a persistence.",
}


class MetricsLibraryError(Exception):
    """Structured domain exception carrying canonical Metrics error codes (580-584)."""

    def __init__(
        self,
        message: str,
        error_code: int = E_METRICS_SCHEMA_INVALID,
        gate_name: Optional[str] = None,
    ) -> None:
        if error_code != ERR_METRICS_SUCCESS and not (
            METRICS_ERROR_RANGE[0] <= error_code <= METRICS_ERROR_RANGE[1]
        ):
            raise ValueError(
                f"Metrics error code {error_code} outside allocated range "
                f"{METRICS_ERROR_RANGE[0]}-{METRICS_ERROR_RANGE[1]}."
            )
        self.error_code: int = error_code
        self.gate_name: Optional[str] = gate_name
        self.description: str = ERROR_DESCRIPTIONS.get(error_code, "Unknown Metrics error.")
        self.message: str = message
        prefix = f"[{self.error_code}]"
        if gate_name:
            prefix = f"[{self.error_code}:{gate_name}]"
        super().__init__(f"{prefix} {message}")
