"""
Release_Version: 350
lib_bejson_Modern_Agent_engine_storage_sanitizer_boundary.py | Canonical Tier 1 BEJSON boundary sanitizer engine | 10108 | 2026-11-29 | Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton | e56e2ad2-b2ed-454f-ba2a-3517ea8bd850
Library:        lib_bejson_Modern_Agent_engine_storage_sanitizer_boundary.py
Family:         Modern_Agent
Module Purpose: lib_bejson_Modern_Agent_engine_storage_sanitizer_boundary module in Modern_Agent family.
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Date:           2026-12-30
Author:         Elton Boehnen
Format_Creator: Elton Boehnen
RELATIONAL_ID:  0f817b8d-b523-4b1d-be1b-8c74604575b0
"""
from typing import Any
from Lib_PY.Modern_Agent.primitives import lib_bejson_Modern_Agent_sanitizer as sanitizer_module
from Lib_PY.Modern_Agent.spi.lib_bejson_Modern_Agent_interfaces import EngineLifecycleMixin, SanitizerInterface

VERSION = 10108


class BejsonBoundarySanitizerEngine(EngineLifecycleMixin, SanitizerInterface):
    def __init__(self, **_ignored_options: Any):
        pass

    def sanitize_value(self, raw_value: Any) -> Any:
        return sanitizer_module.sanitize_value(raw_value)

    def sanitize_row(self, row_values: list) -> list:
        return sanitizer_module.sanitize_row(row_values)
