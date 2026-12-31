"""
Release_Version: 350
sanitizer.py | Boundary-layer sanitizer (Policy 10.9): strip surrounding whitespace on keys and string values | 10102 | 2026-11-10 | Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton | e56e2ad2-b2ed-454f-ba2a-3517ea8bd850
Library:        lib_bejson_Modern_Agent_sanitizer.py
Family:         Modern_Agent
Module Purpose: lib_bejson_Modern_Agent_sanitizer module in Modern_Agent family.
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Date:           2026-12-30
Author:         Elton Boehnen
Format_Creator: Elton Boehnen
RELATIONAL_ID:  d55241b7-c20b-4e01-b832-197853e68d56
"""
from typing import Any

VERSION = 10102


def sanitize_value(raw_value: Any) -> Any:
    """Strip leading/trailing whitespace from strings; recurse into lists and dicts."""
    if isinstance(raw_value, str):
        return raw_value.strip()
    if isinstance(raw_value, list):
        return [sanitize_value(item) for item in raw_value]
    if isinstance(raw_value, dict):
        return {sanitize_value(key): sanitize_value(item) for key, item in raw_value.items()}
    return raw_value


def sanitize_row(row_values: list) -> list:
    return [sanitize_value(cell_value) for cell_value in row_values]
