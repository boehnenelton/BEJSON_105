#!/usr/bin/env python3
"""
Library:         lib_bejson_System_core.py
Family:          System
Module Purpose:  BEJSON 105a state management, metric tracking, and bandwidth Core for Python.
Architecture:    Delegates all reads, writes, locking, and validation to Lib_PY/Core.
Format_Scope:    105a
Version:         3
Date:            2027-01-01
Author:          Elton Boehnen - boehnenelton2024@gmail.com - boehnenelton2024.pages.dev - github.com/boehnenelton
Format_Creator:  Elton Boehnen
License:         PolyForm Noncommercial 1.0.0
"""

from __future__ import annotations

import json
import logging
import math
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

if sys.version_info < (3, 10):
    raise RuntimeError("Python 3.10+ is required.")

SCRIPT_NAME = "lib_bejson_System_core.py"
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
    bejson_core_acquire_lock,
    bejson_core_add_record_105,
    bejson_core_atomic_write,
    bejson_core_get_field_map,
    bejson_core_load_file,
    bejson_core_release_lock,
)
from lib_bejson_Core_bejson_validator import (  # noqa: E402
    bejson_validator_validate_file,
)
from lib_bejson_System_schemas import (  # noqa: E402
    VALID_STATE_VALUE_TYPES,
    System_Schema_Create_Metrics_Doc,
    System_Schema_Create_State_Doc,
)

LOGGER = logging.getLogger("lib_bejson_System_core")
COMMAND_TIMEOUT_SECONDS = 2
ADB_TIMEOUT_SECONDS = 3
LOCK_TIMEOUT_SECONDS = 10
WIFI_IFACE_PREFIXES = ("wlan", "wifi", "swlan", "eth")
MOBILE_IFACE_PREFIXES = ("rmnet", "ccmni", "pdp", "wwan", "cellular")
IFACE_HEADER_RE = re.compile(r"^([a-zA-Z0-9_.-]+):\s+flags=\d+<([^>]*)>")
IPV4_INET_RE = re.compile(r"\binet\s+(\d+\.\d+\.\d+\.\d+)")
UID_TOKEN_RE = re.compile(r"\buid=(\d+)\b")
RB_TOKEN_RE = re.compile(r"\brb=(\d+)\b")
TB_TOKEN_RE = re.compile(r"\btb=(\d+)\b")


def _Utc_Now_Iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _Sanitize_Str(Raw_Value: Any) -> str:
    return str(Raw_Value).strip()


def _Abs_Col_Map(Doc_Dict: dict[str, Any]) -> dict[str, int]:
    return bejson_core_get_field_map(Doc_Dict)


def _Write_And_Validate(File_Path: str, Doc_Dict: dict[str, Any]) -> None:
    Is_Written = bejson_core_atomic_write(File_Path, Doc_Dict)
    if not Is_Written:
        raise RuntimeError(f"Atomic write failed for {File_Path}")
    bejson_validator_validate_file(File_Path)


def System_Core_Init_State_File(File_Path: str | Path) -> str:
    Target_Path = str(File_Path)
    if Path(Target_Path).is_file():
        return Target_Path
    if not bejson_core_acquire_lock(Target_Path, timeout=LOCK_TIMEOUT_SECONDS):
        raise TimeoutError(f"Unable to acquire lock for {Target_Path}")
    try:
        if not Path(Target_Path).is_file():
            Doc_Dict = System_Schema_Create_State_Doc()
            _Write_And_Validate(Target_Path, Doc_Dict)
    finally:
        bejson_core_release_lock(Target_Path)
    return Target_Path


def System_Core_Init_Metrics_File(File_Path: str | Path) -> str:
    Target_Path = str(File_Path)
    if Path(Target_Path).is_file():
        return Target_Path
    if not bejson_core_acquire_lock(Target_Path, timeout=LOCK_TIMEOUT_SECONDS):
        raise TimeoutError(f"Unable to acquire lock for {Target_Path}")
    try:
        if not Path(Target_Path).is_file():
            Doc_Dict = System_Schema_Create_Metrics_Doc()
            _Write_And_Validate(Target_Path, Doc_Dict)
    finally:
        bejson_core_release_lock(Target_Path)
    return Target_Path


def System_Core_Set_State(
    File_Path: str | Path,
    State_Key: str,
    State_Scope: str = "global",
    State_Value: str = "",
    State_Value_Type: str = "string",
    Source_Name: str = "system_core",
    Is_Active: bool = True,
) -> str:
    Clean_Key = _Sanitize_Str(State_Key)
    Clean_Scope = _Sanitize_Str(State_Scope or "global")
    Clean_Value = _Sanitize_Str(State_Value)
    Clean_Source = _Sanitize_Str(Source_Name or "system_core")

    if not Clean_Key:
        raise ValueError("State_Key cannot be empty.")
    if State_Value_Type not in VALID_STATE_VALUE_TYPES:
        raise ValueError(f"Invalid State_Value_Type: {State_Value_Type}")
    if not isinstance(Is_Active, bool):
        raise ValueError("Is_Active must be a boolean.")

    Target_Path = System_Core_Init_State_File(File_Path)
    if not bejson_core_acquire_lock(Target_Path, timeout=LOCK_TIMEOUT_SECONDS):
        raise TimeoutError(f"Unable to acquire lock for {Target_Path}")
    try:
        Doc_Dict = bejson_core_load_file(Target_Path)
        if Doc_Dict is None:
            raise RuntimeError(f"Failed to load BEJSON file: {Target_Path}")

        Col_Map = _Abs_Col_Map(Doc_Dict)
        Now_Utc = _Utc_Now_Iso()
        Existing_Idx: Optional[int] = None
        for Row_Idx, Row_Data in enumerate(Doc_Dict.get("Values", [])):
            if (
                Row_Data[Col_Map["State_Key"]] == Clean_Key
                and Row_Data[Col_Map["State_Scope"]] == Clean_Scope
            ):
                Existing_Idx = Row_Idx

        if Existing_Idx is not None:
            Row_Ref = Doc_Dict["Values"][Existing_Idx]
            Row_Ref[Col_Map["State_Value"]] = Clean_Value
            Row_Ref[Col_Map["State_Value_Type"]] = State_Value_Type
            Row_Ref[Col_Map["Updated_Utc"]] = Now_Utc
            Row_Ref[Col_Map["Is_Active"]] = Is_Active
            Row_Ref[Col_Map["Source_Name"]] = Clean_Source
            Record_Uuid = str(Row_Ref[0])
        else:
            Row_Values: list[Any] = [None] * len(Doc_Dict["Fields"])
            Row_Values[Col_Map["State_Key"] - 1] = Clean_Key
            Row_Values[Col_Map["State_Scope"] - 1] = Clean_Scope
            Row_Values[Col_Map["State_Value"] - 1] = Clean_Value
            Row_Values[Col_Map["State_Value_Type"] - 1] = State_Value_Type
            Row_Values[Col_Map["Updated_Utc"] - 1] = Now_Utc
            Row_Values[Col_Map["Is_Active"] - 1] = Is_Active
            Row_Values[Col_Map["Source_Name"] - 1] = Clean_Source
            Record_Uuid = bejson_core_add_record_105(Doc_Dict, Row_Values)

        _Write_And_Validate(Target_Path, Doc_Dict)
        return Record_Uuid
    finally:
        bejson_core_release_lock(Target_Path)


def System_Core_Get_State(
    File_Path: str | Path,
    State_Key: str,
    State_Scope: str = "global",
    Default_Value: str = "",
) -> str:
    Target_Path = str(File_Path)
    if not Path(Target_Path).is_file():
        return Default_Value
    Doc_Dict = bejson_core_load_file(Target_Path)
    if Doc_Dict is None:
        return Default_Value

    Clean_Key = _Sanitize_Str(State_Key)
    Clean_Scope = _Sanitize_Str(State_Scope or "global")
    Col_Map = _Abs_Col_Map(Doc_Dict)
    Matched_Value = Default_Value
    for Row_Data in Doc_Dict.get("Values", []):
        if (
            Row_Data[Col_Map["State_Key"]] == Clean_Key
            and Row_Data[Col_Map["State_Scope"]] == Clean_Scope
            and Row_Data[Col_Map["Is_Active"]] is True
        ):
            Matched_Value = str(Row_Data[Col_Map["State_Value"]])
    return Matched_Value


def System_Core_Tombstone_State(
    File_Path: str | Path,
    State_Key: str,
    State_Scope: str = "global",
) -> str:
    Current_Value = System_Core_Get_State(File_Path, State_Key, State_Scope, "")
    return System_Core_Set_State(
        File_Path,
        State_Key=State_Key,
        State_Scope=State_Scope,
        State_Value=Current_Value,
        State_Value_Type="string",
        Source_Name="tombstone",
        Is_Active=False,
    )


def System_Core_Record_Metric(
    File_Path: str | Path,
    Metric_Name: str,
    Metric_Category: str = "general",
    Metric_Value_Number: int | float = 0,
    Metric_Value_Text: str = "",
    Metric_Unit: str = "count",
    Interface_Name: str = "none",
    Is_Metered: bool = False,
) -> str:
    Clean_Name = _Sanitize_Str(Metric_Name)
    Clean_Cat = _Sanitize_Str(Metric_Category or "general")
    Clean_Text = _Sanitize_Str(Metric_Value_Text)
    Clean_Unit = _Sanitize_Str(Metric_Unit or "count")
    Clean_Iface = _Sanitize_Str(Interface_Name or "none")

    if not Clean_Name:
        raise ValueError("Metric_Name cannot be empty.")
    if isinstance(Metric_Value_Number, bool) or not isinstance(
        Metric_Value_Number, (int, float)
    ):
        raise ValueError(
            f"Metric_Value_Number must be numeric, got {Metric_Value_Number!r}."
        )
    if math.isnan(Metric_Value_Number) or math.isinf(Metric_Value_Number):
        raise ValueError("Metric_Value_Number cannot be NaN or Infinity.")
    if not isinstance(Is_Metered, bool):
        raise ValueError("Is_Metered must be a boolean.")

    Target_Path = System_Core_Init_Metrics_File(File_Path)
    if not bejson_core_acquire_lock(Target_Path, timeout=LOCK_TIMEOUT_SECONDS):
        raise TimeoutError(f"Unable to acquire lock for {Target_Path}")
    try:
        Doc_Dict = bejson_core_load_file(Target_Path)
        if Doc_Dict is None:
            raise RuntimeError(f"Failed to load BEJSON file: {Target_Path}")

        Col_Map = _Abs_Col_Map(Doc_Dict)
        Row_Values: list[Any] = [None] * len(Doc_Dict["Fields"])
        Row_Values[Col_Map["Metric_Name"] - 1] = Clean_Name
        Row_Values[Col_Map["Metric_Category"] - 1] = Clean_Cat
        Row_Values[Col_Map["Metric_Value_Number"] - 1] = Metric_Value_Number
        Row_Values[Col_Map["Metric_Value_Text"] - 1] = Clean_Text
        Row_Values[Col_Map["Metric_Unit"] - 1] = Clean_Unit
        Row_Values[Col_Map["Interface_Name"] - 1] = Clean_Iface
        Row_Values[Col_Map["Recorded_Utc"] - 1] = _Utc_Now_Iso()
        Row_Values[Col_Map["Is_Metered"] - 1] = Is_Metered

        Record_Uuid = bejson_core_add_record_105(Doc_Dict, Row_Values)
        _Write_And_Validate(Target_Path, Doc_Dict)
        return Record_Uuid
    finally:
        bejson_core_release_lock(Target_Path)


def System_Core_Get_Latest_Metric(
    File_Path: str | Path,
    Metric_Name: str,
    Metric_Category: str = "",
) -> Optional[dict[str, Any]]:
    Target_Path = str(File_Path)
    if not Path(Target_Path).is_file():
        return None
    Doc_Dict = bejson_core_load_file(Target_Path)
    if Doc_Dict is None:
        return None

    Col_Map = _Abs_Col_Map(Doc_Dict)
    Latest_Row: Optional[list[Any]] = None
    for Row_Data in Doc_Dict.get("Values", []):
        if Row_Data[Col_Map["Metric_Name"]] == Metric_Name and (
            not Metric_Category
            or Row_Data[Col_Map["Metric_Category"]] == Metric_Category
        ):
            Latest_Row = Row_Data
    if Latest_Row is None:
        return None
    return {
        "record_uuid": Latest_Row[0],
        "Metric_Name": Latest_Row[Col_Map["Metric_Name"]],
        "Metric_Category": Latest_Row[Col_Map["Metric_Category"]],
        "Metric_Value_Number": Latest_Row[Col_Map["Metric_Value_Number"]],
        "Metric_Value_Text": Latest_Row[Col_Map["Metric_Value_Text"]],
        "Metric_Unit": Latest_Row[Col_Map["Metric_Unit"]],
        "Interface_Name": Latest_Row[Col_Map["Interface_Name"]],
        "Recorded_Utc": Latest_Row[Col_Map["Recorded_Utc"]],
        "Is_Metered": Latest_Row[Col_Map["Is_Metered"]],
    }


def System_Core_Sum_Metric(
    File_Path: str | Path,
    Metric_Name: str,
    Metric_Category: str = "",
) -> int | float:
    Target_Path = str(File_Path)
    if not Path(Target_Path).is_file():
        return 0
    Doc_Dict = bejson_core_load_file(Target_Path)
    if Doc_Dict is None:
        return 0

    Col_Map = _Abs_Col_Map(Doc_Dict)
    Total_Val: int | float = 0
    for Row_Data in Doc_Dict.get("Values", []):
        if Row_Data[Col_Map["Metric_Name"]] == Metric_Name and (
            not Metric_Category
            or Row_Data[Col_Map["Metric_Category"]] == Metric_Category
        ):
            Total_Val += Row_Data[Col_Map["Metric_Value_Number"]]
    return Total_Val


def _Parse_Ifconfig_Active(Raw_Output: str) -> dict[str, str]:
    Active_Map: dict[str, str] = {}
    Current_Iface = ""
    Is_Current_Up = False
    for Line_Text in Raw_Output.splitlines():
        Header_Match = IFACE_HEADER_RE.match(Line_Text)
        if Header_Match:
            Current_Iface = Header_Match.group(1)
            Flags_List = Header_Match.group(2).split(",")
            Is_Current_Up = "UP" in Flags_List and "LOOPBACK" not in Flags_List
            continue
        if Current_Iface and Is_Current_Up:
            Ipv4_Match = IPV4_INET_RE.search(Line_Text)
            if Ipv4_Match:
                Ip_Addr = Ipv4_Match.group(1)
                if Ip_Addr != "0.0.0.0" and not Ip_Addr.startswith("127."):
                    Active_Map[Current_Iface] = Ip_Addr
    return Active_Map


def System_Core_Detect_Network() -> tuple[str, str, bool]:
    Active_Map: dict[str, str] = {}
    try:
        Proc_Res = subprocess.run(
            ["ifconfig"],
            capture_output=True,
            text=True,
            timeout=COMMAND_TIMEOUT_SECONDS,
            check=False,
        )
        Active_Map = _Parse_Ifconfig_Active(Proc_Res.stdout or "")
    except (OSError, subprocess.TimeoutExpired) as Exc:
        LOGGER.warning("ifconfig probe failed: %s", Exc)

    for Iface_Name in Active_Map:
        if Iface_Name.startswith(WIFI_IFACE_PREFIXES):
            return ("WIFI", Iface_Name, False)
    for Iface_Name in Active_Map:
        if Iface_Name.startswith(MOBILE_IFACE_PREFIXES):
            return ("MOBILE_DATA", Iface_Name, True)

    try:
        Wifi_Res = subprocess.run(
            ["termux-wifi-connectioninfo"],
            capture_output=True,
            text=True,
            timeout=COMMAND_TIMEOUT_SECONDS,
            check=False,
        )
        if Wifi_Res.returncode == 0 and (Wifi_Res.stdout or "").strip():
            Wifi_Obj = json.loads(Wifi_Res.stdout)
            Sup_State = str(Wifi_Obj.get("supplicant_state", "")).upper()
            Wifi_Ip = str(Wifi_Obj.get("ip", ""))
            if Sup_State == "COMPLETED" and Wifi_Ip not in ("", "0.0.0.0"):
                return ("WIFI", f"termux-wifi:{Wifi_Ip}", False)
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError) as Exc:
        LOGGER.warning("termux-wifi-connectioninfo probe failed: %s", Exc)

    return ("UNKNOWN", "none", True)


def System_Core_Capture_Network_Snapshot(
    State_File: str | Path,
    Metrics_File: str | Path,
) -> tuple[str, str, bool]:
    Net_Mode, Net_Iface, Is_Metered = System_Core_Detect_Network()
    System_Core_Set_State(
        State_File, "network_mode", "network", Net_Mode, "string", "network_probe", True
    )
    System_Core_Set_State(
        State_File,
        "network_interface",
        "network",
        Net_Iface,
        "string",
        "network_probe",
        True,
    )
    System_Core_Set_State(
        State_File,
        "is_metered",
        "network",
        "true" if Is_Metered else "false",
        "boolean",
        "network_probe",
        True,
    )
    System_Core_Record_Metric(
        Metrics_File,
        Metric_Name="network_mode_sample",
        Metric_Category="network",
        Metric_Value_Number=1 if Is_Metered else 0,
        Metric_Value_Text=Net_Mode,
        Metric_Unit="mode",
        Interface_Name=Net_Iface,
        Is_Metered=Is_Metered,
    )
    return (Net_Mode, Net_Iface, Is_Metered)


def System_Core_Estimate_Transcript_Bytes(
    Transcript_Path: str | Path,
) -> tuple[int, int, int]:
    Target = Path(Transcript_Path)
    if not Target.is_file():
        return (0, 0, 0)
    File_Bytes = Target.stat().st_size
    if File_Bytes == 0:
        return (0, 0, 0)
    Raw_Text = Target.read_text(encoding="utf-8", errors="replace")
    Turn_Count = Raw_Text.count('"PLANNER_RESPONSE"')
    if Turn_Count == 0:
        Turn_Count = max(1, len(Raw_Text.splitlines()))
    Est_Cumulative = File_Bytes * (Turn_Count + 1) // 2
    return (File_Bytes, Turn_Count, Est_Cumulative)


def System_Core_Record_Transcript_Bandwidth(
    Metrics_File: str | Path,
    Transcript_Path: str | Path,
    State_File: Optional[str | Path] = None,
) -> dict[str, Any]:
    File_Bytes, Turn_Count, Est_Cumulative = System_Core_Estimate_Transcript_Bytes(
        Transcript_Path
    )
    Net_Mode, Net_Iface, Is_Metered = System_Core_Detect_Network()
    System_Core_Record_Metric(
        Metrics_File,
        Metric_Name="transcript_file_bytes",
        Metric_Category="bandwidth",
        Metric_Value_Number=File_Bytes,
        Metric_Value_Text=f"turns:{Turn_Count}",
        Metric_Unit="bytes",
        Interface_Name=Net_Iface,
        Is_Metered=Is_Metered,
    )
    System_Core_Record_Metric(
        Metrics_File,
        Metric_Name="session_est_payload_bytes",
        Metric_Category="bandwidth",
        Metric_Value_Number=Est_Cumulative,
        Metric_Value_Text=f"mode:{Net_Mode};turns:{Turn_Count}",
        Metric_Unit="bytes",
        Interface_Name=Net_Iface,
        Is_Metered=Is_Metered,
    )
    if State_File is not None:
        System_Core_Set_State(
            State_File,
            "last_session_est_bytes",
            "bandwidth",
            str(Est_Cumulative),
            "integer",
            "transcript_estimator",
            True,
        )
        System_Core_Set_State(
            State_File,
            "last_session_turns",
            "bandwidth",
            str(Turn_Count),
            "integer",
            "transcript_estimator",
            True,
        )
    return {
        "file_bytes": File_Bytes,
        "turn_count": Turn_Count,
        "est_cumulative_bytes": Est_Cumulative,
        "network_mode": Net_Mode,
        "interface": Net_Iface,
        "is_metered": Is_Metered,
    }


def System_Core_Parse_Netstats_Uid_Output(
    Raw_Dump: str,
    Target_Uid: int | str,
) -> Optional[tuple[int, int, int]]:
    Uid_Str = str(Target_Uid).strip()
    Is_In_Uid = False
    Is_Matched = False
    Rx_Total = 0
    Tx_Total = 0
    for Line_Text in Raw_Dump.splitlines():
        Uid_Match = UID_TOKEN_RE.search(Line_Text)
        if Uid_Match:
            Is_In_Uid = Uid_Match.group(1) == Uid_Str
            if Is_In_Uid:
                Is_Matched = True
        if Is_In_Uid and "rb=" in Line_Text:
            for Rb_Val in RB_TOKEN_RE.findall(Line_Text):
                Rx_Total += int(Rb_Val)
            for Tb_Val in TB_TOKEN_RE.findall(Line_Text):
                Tx_Total += int(Tb_Val)
    if not Is_Matched:
        return None
    return (Rx_Total, Tx_Total, Rx_Total + Tx_Total)


def System_Core_Read_Adb_Netstats_Uid(
    Target_Uid: Optional[int | str] = None,
) -> tuple[int, int, int, str]:
    Uid_Val = str(os.getuid() if Target_Uid is None else Target_Uid)
    Raw_Dump = ""
    Source_Label = ""

    try:
        State_Proc = subprocess.run(
            ["adb", "get-state"],
            capture_output=True,
            text=True,
            timeout=COMMAND_TIMEOUT_SECONDS,
            check=False,
        )
        if State_Proc.returncode == 0 and (State_Proc.stdout or "").strip() == "device":
            Dump_Proc = subprocess.run(
                ["adb", "shell", "dumpsys", "netstats", "--uid"],
                capture_output=True,
                text=True,
                timeout=ADB_TIMEOUT_SECONDS,
                check=False,
            )
            Raw_Dump = Dump_Proc.stdout or ""
            Source_Label = "adb"
    except (OSError, subprocess.TimeoutExpired) as Exc:
        LOGGER.warning("ADB netstats probe failed: %s", Exc)

    if not Raw_Dump and os.environ.get("BEJSON_ALLOW_SU", "0") == "1":
        try:
            Su_Proc = subprocess.run(
                ["su", "-c", "dumpsys netstats --uid"],
                capture_output=True,
                text=True,
                timeout=ADB_TIMEOUT_SECONDS,
                check=False,
            )
            Raw_Dump = Su_Proc.stdout or ""
            Source_Label = "su"
        except (OSError, subprocess.TimeoutExpired) as Exc:
            LOGGER.warning("su netstats probe failed: %s", Exc)

    if not Raw_Dump:
        raise RuntimeError(
            "ADB netstats unavailable (connect Wireless ADB or set BEJSON_ALLOW_SU=1)."
        )

    Parsed = System_Core_Parse_Netstats_Uid_Output(Raw_Dump, Uid_Val)
    if Parsed is None:
        raise LookupError(f"UID {Uid_Val} not found in dumpsys netstats output.")
    Rx_Bytes, Tx_Bytes, Total_Bytes = Parsed
    return (Rx_Bytes, Tx_Bytes, Total_Bytes, Source_Label)


def System_Core_Record_Adb_Bandwidth(
    Metrics_File: str | Path,
    Target_Uid: Optional[int | str] = None,
    State_File: Optional[str | Path] = None,
) -> dict[str, Any]:
    Uid_Val = str(os.getuid() if Target_Uid is None else Target_Uid)
    Rx_Bytes, Tx_Bytes, Total_Bytes, Source_Label = System_Core_Read_Adb_Netstats_Uid(
        Uid_Val
    )
    _, Net_Iface, Is_Metered = System_Core_Detect_Network()
    Tag_Text = f"uid:{Uid_Val};src:{Source_Label}"
    System_Core_Record_Metric(
        Metrics_File, "adb_uid_rx_bytes", "bandwidth", Rx_Bytes, Tag_Text, "bytes", Net_Iface, Is_Metered
    )
    System_Core_Record_Metric(
        Metrics_File, "adb_uid_tx_bytes", "bandwidth", Tx_Bytes, Tag_Text, "bytes", Net_Iface, Is_Metered
    )
    System_Core_Record_Metric(
        Metrics_File, "adb_uid_total_bytes", "bandwidth", Total_Bytes, Tag_Text, "bytes", Net_Iface, Is_Metered
    )
    if State_File is not None:
        System_Core_Set_State(
            State_File,
            "adb_uid_total_bytes",
            "bandwidth",
            str(Total_Bytes),
            "integer",
            Source_Label,
            True,
        )
    return {
        "rx_bytes": Rx_Bytes,
        "tx_bytes": Tx_Bytes,
        "total_bytes": Total_Bytes,
        "source": Source_Label,
    }
