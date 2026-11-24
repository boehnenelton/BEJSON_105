"""
Library:         lib_bejson_modern_agent_sanitizer.py
Family:          Modern_Agent
Description:     Boundary-layer sanitizer (Policy 10.9): strip surrounding whitespace on keys and string values
Version:         10104
Release_Version: 301
Date:            2026-11-24
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:   ef6d1d10-23f0-4499-8e48-05b9181ac7e4
License:         PolyForm-Noncommercial-1.0.0
"""
import sys as _sys
from pathlib import Path as _Path
_MA_ROOT = str(_Path(__file__).resolve().parents[1])
if _MA_ROOT not in _sys.path:
    _sys.path.insert(0, _MA_ROOT)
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
