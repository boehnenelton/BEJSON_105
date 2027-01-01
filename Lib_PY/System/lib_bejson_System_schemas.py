#!/usr/bin/env python3
"""
Library:         lib_bejson_System_schemas.py
Family:          System
Module Purpose:  Canonical BEJSON 105a schema builders for System_State and System_Metric.
Architecture:    BEJSON Integrity Era (105a primitives-only, minted field_uuid, implicit row[0] record_uuid)
Format_Scope:    105a
Version:         2
Date:            2027-01-01
Author:          Elton Boehnen - boehnenelton2024@gmail.com - boehnenelton2024.pages.dev - github.com/boehnenelton
Format_Creator:  Elton Boehnen
License:         PolyForm Noncommercial 1.0.0
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

if sys.version_info < (3, 10):
    raise RuntimeError("Python 3.10+ is required.")

SCRIPT_NAME = "lib_bejson_System_schemas.py"
PROJECT_NAME = "libraries_105_Lib_PY_System"
SCRIPT_VERSION = 2
SCRIPT_PATH = Path(__file__).resolve().parent
PROJECT_PATH = Path(
    os.environ.get("BEJSON_PROJECT_PATH", str(SCRIPT_PATH.parent.parent))
)

_CORE_DIR = SCRIPT_PATH.parent / "Core"
if str(_CORE_DIR) not in sys.path:
    sys.path.insert(0, str(_CORE_DIR))

from lib_bejson_Core_bejson_core import (  # noqa: E402
    bejson_core_create_105a,
    bejson_core_define_field,
)

SYSTEM_STATE_FIELDS: tuple[tuple[str, str], ...] = (
    ("State_Key", "string"),
    ("State_Scope", "string"),
    ("State_Value", "string"),
    ("State_Value_Type", "string"),
    ("Updated_Utc", "string"),
    ("Is_Active", "boolean"),
    ("Source_Name", "string"),
)

SYSTEM_METRIC_FIELDS: tuple[tuple[str, str], ...] = (
    ("Metric_Name", "string"),
    ("Metric_Category", "string"),
    ("Metric_Value_Number", "number"),
    ("Metric_Value_Text", "string"),
    ("Metric_Unit", "string"),
    ("Interface_Name", "string"),
    ("Recorded_Utc", "string"),
    ("Is_Metered", "boolean"),
)

VALID_STATE_VALUE_TYPES: frozenset[str] = frozenset(
    {"string", "integer", "number", "boolean"}
)


def System_Schema_Get_Required_Fields(
    Record_Type: str,
) -> tuple[tuple[str, str], ...]:
    if Record_Type == "System_State":
        return SYSTEM_STATE_FIELDS
    if Record_Type == "System_Metric":
        return SYSTEM_METRIC_FIELDS
    raise ValueError(f"Unknown System schema record type: {Record_Type}")


def _Build_105a_Doc(Record_Type: str) -> dict[str, Any]:
    Field_Specs = System_Schema_Get_Required_Fields(Record_Type)
    Doc_Dict = bejson_core_create_105a(Record_Type, [], [])
    for Field_Name, Field_Type in Field_Specs:
        bejson_core_define_field(Doc_Dict, Field_Name, Field_Type)
    return Doc_Dict


def System_Schema_Create_State_Doc() -> dict[str, Any]:
    return _Build_105a_Doc("System_State")


def System_Schema_Create_Metrics_Doc() -> dict[str, Any]:
    return _Build_105a_Doc("System_Metric")
