"""
Library:         lib_bejson_Index_errors.py
Family:          Index
Description:     Canonical error-code registry (690-699) for the Index 105 library family.
Version:         1.0.0
Release_Version: 350
Date:            2026-11-24
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:   78bbbf4e-0f47-4773-9907-71825b2a012e
License:         PolyForm-Noncommercial-1.0.0
Module Purpose: Canonical error-code registry (690-699) for the Index 105 library family.
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Format_Creator: Elton Boehnen
"""
from __future__ import annotations
from typing import Dict

VERSION = "1.0.0"

E_INDEX_BUILD_FAILED = 690  # Index construction or directory scan failed
E_INDEX_QUERY_INVALID = 691  # Index lookup query or filter expression invalid
E_INDEX_SCHEMA_MISMATCH = 692  # Index document failed BEJSON schema validation
E_INDEX_WRITE_FAILED = 693  # Atomic persistence of index store failed

ERROR_NAMES: Dict[int, str] = {
    690: "E_INDEX_BUILD_FAILED",
    691: "E_INDEX_QUERY_INVALID",
    692: "E_INDEX_SCHEMA_MISMATCH",
    693: "E_INDEX_WRITE_FAILED",
}
