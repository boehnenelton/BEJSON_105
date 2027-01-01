#!/usr/bin/env python3
"""
Library:         lib_bejson_System_validator.py
Family:          System
Module Purpose:  Domain validator for System_State and System_Metric BEJSON 105a documents.
Architecture:    Delegates base BEJSON 105a validation to Lib_PY/Core before enforcing System invariants.
Format_Scope:    105a
Version:         3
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

SCRIPT_NAME = "lib_bejson_System_validator.py"
PROJECT_NAME = "libraries_105_Lib_PY_System"
SCRIPT_VERSION = 3
SCRIPT_PATH = Path(__file__).resolve().parent
PROJECT_PATH = Path(
    os.environ.get("BEJSON_PROJECT_PATH", str(SCRIPT_PATH.parent.parent))
)

_CORE_DIR = SCRIPT_PATH.parent / "Core"
for _Search_Dir in (SCRIPT_PATH, _CORE_DIR):
    if str(_Search_Dir) not in sys.path:
        sys.path.insert(0, str(_Search_Dir))

from lib_bejson_Core_bejson_core import (  # noqa: E402
    bejson_core_get_field_map,
    bejson_core_load_file,
)
from lib_bejson_Core_bejson_validator import (  # noqa: E402
    validate_bejson,
)
from lib_bejson_System_schemas import (  # noqa: E402
    VALID_STATE_VALUE_TYPES,
    System_Schema_Get_Required_Fields,
)


def _Validate_Base_And_Fields(
    File_Path: str | Path,
    Expected_Record_Type: str,
) -> tuple[bool, list[str], dict[str, Any]]:
    Target_Path = str(File_Path)
    if not Path(Target_Path).is_file():
        return (False, [f"File not found: {Target_Path}"], {})

    Base_Res = validate_bejson(Target_Path, is_file=True)
    if not Base_Res.valid:
        return (False, [str(Err) for Err in Base_Res.errors], {})

    Doc_Dict = bejson_core_load_file(Target_Path)
    if Doc_Dict is None:
        return (False, [f"Unable to load BEJSON document: {Target_Path}"], {})

    Errors_List: list[str] = []
    if Doc_Dict.get("Format_Version") != "105a":
        Errors_List.append(
            f"{Expected_Record_Type} requires Format_Version 105a, got {Doc_Dict.get('Format_Version')!r}."
        )
    Records_Type = Doc_Dict.get("Records_Type") or []
    if not Records_Type or Records_Type[0] != Expected_Record_Type:
        Errors_List.append(
            f"Expected Records_Type {Expected_Record_Type!r}, got {Records_Type!r}."
        )

    Declared_Types = {
        Field_Obj.get("name"): Field_Obj.get("type")
        for Field_Obj in Doc_Dict.get("Fields", [])
        if isinstance(Field_Obj, dict)
    }
    for Field_Name, Expected_Type in System_Schema_Get_Required_Fields(
        Expected_Record_Type
    ):
        Actual_Type = Declared_Types.get(Field_Name)
        if Actual_Type is None:
            Errors_List.append(
                f"Missing required field {Field_Name!r} in {Expected_Record_Type}."
            )
        elif Actual_Type != Expected_Type:
            Errors_List.append(
                f"Field {Field_Name!r} expects type {Expected_Type!r}, got {Actual_Type!r}."
            )

    return (len(Errors_List) == 0, Errors_List, Doc_Dict)


def _Abs_Col_Map(Doc_Dict: dict[str, Any]) -> dict[str, int]:
    return bejson_core_get_field_map(Doc_Dict)


def System_Validator_Validate_State_File(
    File_Path: str | Path,
) -> tuple[bool, list[str]]:
    Is_Ok, Errors_List, Doc_Dict = _Validate_Base_And_Fields(
        File_Path, "System_State"
    )
    if not Is_Ok:
        return (False, Errors_List)

    Col_Map = _Abs_Col_Map(Doc_Dict)
    Seen_Active: set[tuple[str, str]] = set()
    for Row_Data in Doc_Dict.get("Values", []):
        Row_Uuid = Row_Data[0]
        State_Key = Row_Data[Col_Map["State_Key"]]
        State_Scope = Row_Data[Col_Map["State_Scope"]]
        Value_Type = Row_Data[Col_Map["State_Value_Type"]]
        Is_Active = Row_Data[Col_Map["Is_Active"]]

        if not isinstance(State_Key, str) or not State_Key:
            Errors_List.append(f"Empty or non-string State_Key in row {Row_Uuid}")
        if Value_Type not in VALID_STATE_VALUE_TYPES:
            Errors_List.append(
                f"Invalid State_Value_Type {Value_Type!r} in row {Row_Uuid}"
            )
        if Is_Active is True:
            Pair_Key = (str(State_Scope), str(State_Key))
            if Pair_Key in Seen_Active:
                Errors_List.append(
                    f"Duplicate active State_Scope::State_Key: {State_Scope}::{State_Key}"
                )
            Seen_Active.add(Pair_Key)

    return (len(Errors_List) == 0, Errors_List)


def System_Validator_Validate_Metrics_File(
    File_Path: str | Path,
) -> tuple[bool, list[str]]:
    Is_Ok, Errors_List, Doc_Dict = _Validate_Base_And_Fields(
        File_Path, "System_Metric"
    )
    if not Is_Ok:
        return (False, Errors_List)

    Col_Map = _Abs_Col_Map(Doc_Dict)
    for Row_Data in Doc_Dict.get("Values", []):
        Row_Uuid = Row_Data[0]
        Metric_Name = Row_Data[Col_Map["Metric_Name"]]
        Metric_Num = Row_Data[Col_Map["Metric_Value_Number"]]
        Is_Metered = Row_Data[Col_Map["Is_Metered"]]

        if not isinstance(Metric_Name, str) or not Metric_Name:
            Errors_List.append(f"Empty or non-string Metric_Name in row {Row_Uuid}")
        if isinstance(Metric_Num, bool) or not isinstance(Metric_Num, (int, float)):
            Errors_List.append(
                f"Non-numeric Metric_Value_Number in row {Row_Uuid}"
            )
        if not isinstance(Is_Metered, bool):
            Errors_List.append(f"Non-boolean Is_Metered in row {Row_Uuid}")

    return (len(Errors_List) == 0, Errors_List)


def System_Validator_Validate_File(
    File_Path: str | Path,
) -> tuple[bool, list[str]]:
    Target_Path = str(File_Path)
    if not Path(Target_Path).is_file():
        return (False, [f"File not found: {Target_Path}"])
    Doc_Dict = bejson_core_load_file(Target_Path)
    if Doc_Dict is None:
        return (False, [f"Unable to load BEJSON document: {Target_Path}"])
    Records_Type = Doc_Dict.get("Records_Type") or []
    First_Type = Records_Type[0] if Records_Type else ""
    if First_Type == "System_State":
        return System_Validator_Validate_State_File(Target_Path)
    if First_Type == "System_Metric":
        return System_Validator_Validate_Metrics_File(Target_Path)
    return (
        False,
        [f"Unsupported System Records_Type {First_Type!r} in {Target_Path}."],
    )
