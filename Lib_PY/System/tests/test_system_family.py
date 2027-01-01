#!/usr/bin/env python3
"""
Test Suite:      test_system_family.py
Family:          System (Lib_PY/System + Lib_SH/System cross-language interop)
Version:         1
Date:            2027-01-01
Author:          Elton Boehnen - boehnenelton2024@gmail.com - boehnenelton2024.pages.dev - github.com/boehnenelton
License:         PolyForm Noncommercial 1.0.0
"""

from __future__ import annotations

import logging
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT_NAME = "test_system_family.py"
PROJECT_NAME = "libraries_105_Lib_PY_System"
SCRIPT_VERSION = 1
SCRIPT_PATH = Path(__file__).resolve().parent
PROJECT_PATH = SCRIPT_PATH.parent.parent.parent

if str(PROJECT_PATH) not in sys.path:
    sys.path.insert(0, str(PROJECT_PATH))

from Lib_PY.System import (  # noqa: E402
    System_Core_Capture_Network_Snapshot,
    System_Core_Estimate_Transcript_Bytes,
    System_Core_Get_Latest_Metric,
    System_Core_Get_State,
    System_Core_Init_Metrics_File,
    System_Core_Init_State_File,
    System_Core_Parse_Netstats_Uid_Output,
    System_Core_Record_Metric,
    System_Core_Record_Transcript_Bandwidth,
    System_Core_Set_State,
    System_Core_Sum_Metric,
    System_Core_Tombstone_State,
    System_Validator_Validate_File,
)

LOGGER = logging.getLogger("test_system_family")


def Run_Tests() -> int:
    with tempfile.TemporaryDirectory() as Work_Dir_Str:
        Work_Dir = Path(Work_Dir_Str)
        State_File = Work_Dir / "system_state.bejson"
        Metrics_File = Work_Dir / "system_metrics.bejson"

        # 1. Init & validate
        System_Core_Init_State_File(State_File)
        System_Core_Init_Metrics_File(Metrics_File)
        Is_Ok, Errs = System_Validator_Validate_File(State_File)
        assert Is_Ok, Errs
        Is_Ok, Errs = System_Validator_Validate_File(Metrics_File)
        assert Is_Ok, Errs

        # 2. Upsert idempotency & read
        Uuid_1 = System_Core_Set_State(
            State_File, "bandwidth_mode", "agent", "low", "string", "test", True
        )
        Uuid_2 = System_Core_Set_State(
            State_File, "bandwidth_mode", "agent", "standard", "string", "test", True
        )
        assert Uuid_1 == Uuid_2
        assert System_Core_Get_State(State_File, "bandwidth_mode", "agent") == "standard"

        # 3. Tombstone soft-delete
        System_Core_Tombstone_State(State_File, "bandwidth_mode", "agent")
        assert (
            System_Core_Get_State(State_File, "bandwidth_mode", "agent", "tombstoned")
            == "tombstoned"
        )

        # 4. Metrics recording, latest, sum
        System_Core_Record_Metric(
            Metrics_File, "session_bytes", "bandwidth", 1200, "turn1", "bytes", "rmnet1", True
        )
        System_Core_Record_Metric(
            Metrics_File, "session_bytes", "bandwidth", 800, "turn2", "bytes", "rmnet1", True
        )
        assert System_Core_Sum_Metric(Metrics_File, "session_bytes", "bandwidth") == 2000
        Latest_Obj = System_Core_Get_Latest_Metric(
            Metrics_File, "session_bytes", "bandwidth"
        )
        assert Latest_Obj is not None and Latest_Obj["Metric_Value_Text"] == "turn2"

        # 5. Network snapshot & transcript estimator
        Snap_Mode, Snap_Iface, _ = System_Core_Capture_Network_Snapshot(
            State_File, Metrics_File
        )
        assert Snap_Mode in ("WIFI", "MOBILE_DATA", "UNKNOWN")
        Fake_Transcript = Work_Dir / "transcript_full.jsonl"
        Fake_Transcript.write_text(
            '{"step_index":1,"type":"PLANNER_RESPONSE","content":"a"}\n'
            '{"step_index":2,"type":"PLANNER_RESPONSE","content":"b"}\n'
            '{"step_index":3,"type":"PLANNER_RESPONSE","content":"c"}\n',
            encoding="utf-8",
        )
        Est_Info = System_Core_Record_Transcript_Bandwidth(
            Metrics_File, Fake_Transcript, State_File
        )
        assert Est_Info["turn_count"] == 3
        assert Est_Info["est_cumulative_bytes"] == Est_Info["file_bytes"] * 2
        assert System_Core_Estimate_Transcript_Bytes(Work_Dir / "missing.jsonl") == (
            0,
            0,
            0,
        )

        # 6. Netstats UID parser
        Sample_Dump = (
            "  ident=[{type=MOBILE}] uid=10327 set=DEFAULT tag=0x0\n"
            "    st=1700000 rb=1500 rp=10 tb=500 tp=5 op=0\n"
            "    st=1700060 rb=2500 rp=12 tb=1500 tp=8 op=0\n"
        )
        assert System_Core_Parse_Netstats_Uid_Output(Sample_Dump, 10327) == (
            4000,
            2000,
            6000,
        )
        assert System_Core_Parse_Netstats_Uid_Output(Sample_Dump, 99999) is None

        # 7. Failure-path rejections
        for Bad_Call in (
            lambda: System_Core_Set_State(
                State_File, "bad", "agent", "x", "invalid_type", "test", True
            ),
            lambda: System_Core_Record_Metric(
                Metrics_File, "bad", "bandwidth", True, "x", "bytes", "rmnet1", True
            ),
        ):
            Is_Raised = False
            try:
                Bad_Call()
            except ValueError:
                Is_Raised = True
            assert Is_Raised, "Expected ValueError on invalid input"

        # 8. Cross-language interop with Lib_SH/System (validate + read Python-written files in Bash)
        Sh_System_Dir = PROJECT_PATH / "Lib_SH" / "System"
        if (Sh_System_Dir / "lib_bejson_System_validator.sh").is_file():
            Bash_Cmd = (
                f'set -euo pipefail; '
                f'source "{Sh_System_Dir}/lib_bejson_System_core.sh"; '
                f'source "{Sh_System_Dir}/lib_bejson_System_validator.sh"; '
                f'system_validator_validate_file "{State_File}"; '
                f'system_validator_validate_file "{Metrics_File}"; '
                f'Val="$(system_core_get_state "{State_File}" "network_mode" "network")"; '
                f'[[ "$Val" == "{Snap_Mode}" ]]; '
                f'system_core_set_state "{State_File}" "from_bash" "interop" "ok" "string" "bash" "true" >/dev/null'
            )
            Proc_Res = subprocess.run(
                ["bash", "-c", Bash_Cmd],
                capture_output=True,
                text=True,
                check=False,
            )
            assert Proc_Res.returncode == 0, Proc_Res.stderr
            assert System_Core_Get_State(State_File, "from_bash", "interop") == "ok"

        Is_Ok, Errs = System_Validator_Validate_File(State_File)
        assert Is_Ok, Errs
        Is_Ok, Errs = System_Validator_Validate_File(Metrics_File)
        assert Is_Ok, Errs

        sys.stdout.write(
            f"PASS: Lib_PY/System + Bash interop succeeded (snapshot={Snap_Mode}|{Snap_Iface})\n"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(Run_Tests())
