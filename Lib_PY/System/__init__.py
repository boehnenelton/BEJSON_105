#!/usr/bin/env python3
"""
Library:         __init__.py
Family:          System (Lib_PY/System)
Version:         1
Date:            2027-01-01
Author:          Elton Boehnen - boehnenelton2024@gmail.com - boehnenelton2024.pages.dev - github.com/boehnenelton
Format_Creator:  Elton Boehnen
License:         PolyForm Noncommercial 1.0.0
Purpose:         Package exports for Lib_PY/System (BEJSON 105a System_State and System_Metric).
"""

from __future__ import annotations

from pathlib import Path

SCRIPT_NAME = "__init__.py"
PROJECT_NAME = "libraries_105_Lib_PY_System"
SCRIPT_VERSION = 1
SCRIPT_PATH = Path(__file__).resolve().parent
PROJECT_PATH = SCRIPT_PATH.parent.parent

from .lib_bejson_System_core import (  # noqa: E402
    System_Core_Capture_Network_Snapshot,
    System_Core_Detect_Network,
    System_Core_Estimate_Transcript_Bytes,
    System_Core_Get_Latest_Metric,
    System_Core_Get_State,
    System_Core_Init_Metrics_File,
    System_Core_Init_State_File,
    System_Core_Parse_Netstats_Uid_Output,
    System_Core_Read_Adb_Netstats_Uid,
    System_Core_Record_Adb_Bandwidth,
    System_Core_Record_Metric,
    System_Core_Record_Transcript_Bandwidth,
    System_Core_Set_State,
    System_Core_Sum_Metric,
    System_Core_Tombstone_State,
)
from .lib_bejson_System_schemas import (  # noqa: E402
    SYSTEM_METRIC_FIELDS,
    SYSTEM_STATE_FIELDS,
    System_Schema_Create_Metrics_Doc,
    System_Schema_Create_State_Doc,
    System_Schema_Get_Required_Fields,
)
from .lib_bejson_System_validator import (  # noqa: E402
    System_Validator_Validate_File,
    System_Validator_Validate_Metrics_File,
    System_Validator_Validate_State_File,
)

__all__ = [
    "SYSTEM_STATE_FIELDS",
    "SYSTEM_METRIC_FIELDS",
    "System_Schema_Create_State_Doc",
    "System_Schema_Create_Metrics_Doc",
    "System_Schema_Get_Required_Fields",
    "System_Core_Init_State_File",
    "System_Core_Init_Metrics_File",
    "System_Core_Set_State",
    "System_Core_Get_State",
    "System_Core_Tombstone_State",
    "System_Core_Record_Metric",
    "System_Core_Get_Latest_Metric",
    "System_Core_Sum_Metric",
    "System_Core_Detect_Network",
    "System_Core_Capture_Network_Snapshot",
    "System_Core_Estimate_Transcript_Bytes",
    "System_Core_Record_Transcript_Bandwidth",
    "System_Core_Parse_Netstats_Uid_Output",
    "System_Core_Read_Adb_Netstats_Uid",
    "System_Core_Record_Adb_Bandwidth",
    "System_Validator_Validate_State_File",
    "System_Validator_Validate_Metrics_File",
    "System_Validator_Validate_File",
]
