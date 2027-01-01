#!/usr/bin/env bash
# -----------------------------------------------------------------------------
# Test Suite:      test_system_family.sh
# Family:          System (Lib_SH/System)
# Version:         2
# Date:            2027-01-01
# Author:          Elton Boehnen - boehnenelton2024@gmail.com - boehnenelton2024.pages.dev - github.com/boehnenelton
# License:         PolyForm Noncommercial 1.0.0
# -----------------------------------------------------------------------------
set -euo pipefail

SCRIPT_NAME="test_system_family.sh"
PROJECT_NAME="libraries_105_Lib_SH_System"
SCRIPT_VERSION=2
SCRIPT_PATH="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_PATH="${BEJSON_PROJECT_PATH:-$(cd "${SCRIPT_PATH}/../../.." && pwd)}"
SYSTEM_DIR="$(cd "${SCRIPT_PATH}/.." && pwd)"

bash -n "${SYSTEM_DIR}/lib_bejson_System_schemas.sh"
bash -n "${SYSTEM_DIR}/lib_bejson_System_core.sh"
bash -n "${SYSTEM_DIR}/lib_bejson_System_validator.sh"

# shellcheck source=/dev/null
source "${SYSTEM_DIR}/lib_bejson_System_core.sh"
# shellcheck source=/dev/null
source "${SYSTEM_DIR}/lib_bejson_System_validator.sh"

Work_Dir="$(mktemp -d)"
trap 'rm -rf "$Work_Dir"' EXIT

State_File="${Work_Dir}/system_state.bejson"
Metrics_File="${Work_Dir}/system_metrics.bejson"

# 1. Init & validate empty schemas
system_core_init_state_file "$State_File"
system_core_init_metrics_file "$Metrics_File"
system_validator_validate_file "$State_File"
system_validator_validate_file "$Metrics_File"

# 2. Upsert idempotency & read
Uuid_1="$(system_core_set_state "$State_File" "bandwidth_mode" "agent" "low" "string" "test" "true")"
Uuid_2="$(system_core_set_state "$State_File" "bandwidth_mode" "agent" "standard" "string" "test" "true")"
[[ "$Uuid_1" == "$Uuid_2" ]] || { echo "FAIL: Upsert changed record_uuid"; exit 1; }
Val_Read="$(system_core_get_state "$State_File" "bandwidth_mode" "agent" "missing")"
[[ "$Val_Read" == "standard" ]] || { echo "FAIL: Expected standard, got ${Val_Read}"; exit 1; }
Row_Count="$(jq '.Values | length' "$State_File")"
[[ "$Row_Count" -eq 1 ]] || { echo "FAIL: Expected 1 state row after upsert, got ${Row_Count}"; exit 1; }

# 3. Tombstone soft-delete
system_core_tombstone_state "$State_File" "bandwidth_mode" "agent" >/dev/null
Val_After_Tomb="$(system_core_get_state "$State_File" "bandwidth_mode" "agent" "tombstoned")"
[[ "$Val_After_Tomb" == "tombstoned" ]] || { echo "FAIL: Expected tombstoned fallback, got ${Val_After_Tomb}"; exit 1; }

# 4. Metrics recording, latest, sum
system_core_record_metric "$Metrics_File" "session_bytes" "bandwidth" 1200 "turn1" "bytes" "rmnet1" "true" >/dev/null
system_core_record_metric "$Metrics_File" "session_bytes" "bandwidth" 800 "turn2" "bytes" "rmnet1" "true" >/dev/null
Sum_Val="$(system_core_sum_metric "$Metrics_File" "session_bytes" "bandwidth")"
[[ "$Sum_Val" == "2000" ]] || { echo "FAIL: Expected sum 2000, got ${Sum_Val}"; exit 1; }
Latest_Text="$(system_core_get_latest_metric "$Metrics_File" "session_bytes" "bandwidth" | jq -r '.Metric_Value_Text')"
[[ "$Latest_Text" == "turn2" ]] || { echo "FAIL: Expected latest turn2, got ${Latest_Text}"; exit 1; }

# 5. Live network snapshot capture
Snap_Out="$(system_core_capture_network_snapshot "$State_File" "$Metrics_File")"
[[ -n "$Snap_Out" ]] || { echo "FAIL: Empty network snapshot"; exit 1; }
system_validator_validate_file "$State_File"
system_validator_validate_file "$Metrics_File"

# 6. Bandwidth counter metric helpers (transcript estimator + netstats parser)
Fake_Transcript="${Work_Dir}/transcript_full.jsonl"
printf '{"step_index":1,"type":"PLANNER_RESPONSE","content":"hello"}\n{"step_index":2,"type":"PLANNER_RESPONSE","content":"world"}\n{"step_index":3,"type":"PLANNER_RESPONSE","content":"done"}\n' > "$Fake_Transcript"
Est_Res="$(system_core_record_transcript_bandwidth "$Metrics_File" "$Fake_Transcript" "$State_File")"
IFS='|' read -r Est_File_Bytes Est_Turns Est_Cum Est_Mode Est_Iface <<< "$Est_Res"
[[ "$Est_Turns" -eq 3 ]] || { echo "FAIL: Expected 3 turns, got ${Est_Turns}"; exit 1; }
[[ "$Est_Cum" -eq $(( Est_File_Bytes * 2 )) ]] || { echo "FAIL: Unexpected cumulative estimate ${Est_Cum}"; exit 1; }
State_Est="$(system_core_get_state "$State_File" "last_session_est_bytes" "bandwidth" "0")"
[[ "$State_Est" == "$Est_Cum" ]] || { echo "FAIL: State mismatch ${State_Est} vs ${Est_Cum}"; exit 1; }
Missing_Est="$(system_core_estimate_transcript_bytes "${Work_Dir}/does_not_exist.jsonl")"
[[ "$Missing_Est" == "0|0|0" ]] || { echo "FAIL: Expected 0|0|0 for missing transcript, got ${Missing_Est}"; exit 1; }

Sample_Netstats="  ident=[{type=MOBILE}] uid=10327 set=DEFAULT tag=0x0
    st=1700000 rb=1500 rp=10 tb=500 tp=5 op=0
    st=1700060 rb=2500 rp=12 tb=1500 tp=8 op=0
  ident=[{type=WIFI}] uid=10999 set=DEFAULT tag=0x0
    st=1700000 rb=99999 rp=99 tb=99999 tp=99 op=0"
Parsed_Ns="$(_system_core_parse_netstats_uid_output "$Sample_Netstats" "10327")"
[[ "$Parsed_Ns" == "4000|2000|6000" ]] || { echo "FAIL: Expected 4000|2000|6000, got ${Parsed_Ns}"; exit 1; }
Unmatched_Ns="$(_system_core_parse_netstats_uid_output "$Sample_Netstats" "99999")"
[[ "$Unmatched_Ns" == "UNMATCHED" ]] || { echo "FAIL: Expected UNMATCHED, got ${Unmatched_Ns}"; exit 1; }
system_validator_validate_file "$State_File"
system_validator_validate_file "$Metrics_File"

# 7. Failure-path tests: invalid State_Value_Type & non-numeric metric rejected
if system_core_set_state "$State_File" "bad_key" "agent" "x" "invalid_type" "test" "true" 2>/dev/null; then
    echo "FAIL: Expected invalid State_Value_Type rejection"
    exit 1
fi
if system_core_record_metric "$Metrics_File" "bad_metric" "bandwidth" "not_a_number" "x" "bytes" "rmnet1" "true" 2>/dev/null; then
    echo "FAIL: Expected non-numeric Metric_Value_Number rejection"
    exit 1
fi

# 7. Cross-validate generated files with central read-only Python BEJSON validator if present
if [[ -f "${HOME}/system/libraries/bejson_validate.py" ]]; then
    python3 "${HOME}/system/libraries/bejson_validate.py" "$State_File" >/dev/null
    python3 "${HOME}/system/libraries/bejson_validate.py" "$Metrics_File" >/dev/null
fi

echo "PASS: Lib_SH/System test suite succeeded (snapshot=${Snap_Out})"
