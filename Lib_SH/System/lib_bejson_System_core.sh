#!/usr/bin/env bash
# @bejson:mod id=system_core deps=bejson_errors,bejson_core,bejson_validator,system_schemas
# -----------------------------------------------------------------------------
# Library:         lib_bejson_System_core.sh
# Family:          System
# Module Purpose:  BEJSON 105a state management, metric tracking, and network snapshot Core for Bash.
# Architecture:    Delegates all reads, writes, locking, and validation to Lib_SH/Core.
# Format_Scope:    105a
# Version:         3
# Date:            2027-01-01
# Author:          Elton Boehnen - boehnenelton2024@gmail.com - boehnenelton2024.pages.dev - github.com/boehnenelton
# Format_Creator:  Elton Boehnen
# License:         PolyForm Noncommercial 1.0.0
# -----------------------------------------------------------------------------

if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then set -euo pipefail; fi
if [[ -z "${BASH_VERSINFO:-}" || "${BASH_VERSINFO[0]}" -lt 4 ]]; then
    echo "ERROR: Lib_SH/System requires Bash >= 4.0" >&2
    return 78 2>/dev/null || exit 78
fi

SCRIPT_NAME="lib_bejson_System_core.sh"
PROJECT_NAME="libraries_105_Lib_SH_System"
SCRIPT_VERSION=3
SCRIPT_PATH="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_PATH="${BEJSON_PROJECT_PATH:-$(cd "${SCRIPT_PATH}/../.." && pwd)}"

_SYSTEM_CORE_DIR="${SCRIPT_PATH}/../Core"
# shellcheck source=/dev/null
source "${_SYSTEM_CORE_DIR}/lib_bejson_Core_bejson_errors.sh"
# shellcheck source=/dev/null
source "${_SYSTEM_CORE_DIR}/lib_bejson_Core_bejson_core.sh"
# shellcheck source=/dev/null
source "${_SYSTEM_CORE_DIR}/lib_bejson_Core_bejson_validator.sh"
# shellcheck source=/dev/null
source "${SCRIPT_PATH}/lib_bejson_System_schemas.sh"

_system_core_utc_now() {
    date -u +"%Y-%m-%dT%H:%M:%SZ"
}

_system_core_sanitize_str() {
    local Raw_Val="$1"
    printf '%s' "$Raw_Val" | sed -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//'
}

_system_core_abs_col_for_field() {
    local Doc_Json="$1"
    local Field_Name="$2"
    local Field_Idx
    Field_Idx="$(bejson_core_get_field_index "$Doc_Json" "$Field_Name")"
    if [[ "$Field_Idx" == "-1" || -z "$Field_Idx" ]]; then
        echo "ERROR: Field '${Field_Name}' not found in BEJSON document." >&2
        return 1
    fi
    bejson_core_abs_col "$Doc_Json" "$Field_Idx"
}

_system_core_write_and_validate() {
    local File_Path="$1"
    local Doc_Json="$2"
    bejson_core_atomic_write "$File_Path" "$Doc_Json" "true" || return $?
    bejson_validator_validate_file "$File_Path" >/dev/null || return $?
}

system_core_init_state_file() {
    local File_Path="$1"
    if [[ -f "$File_Path" ]]; then
        return 0
    fi
    resilient_lock_acquire "$File_Path" 10 || return $?
    local Rc=0
    if [[ ! -f "$File_Path" ]]; then
        local Doc_Json
        Doc_Json="$(system_schema_create_state_doc)" || Rc=$?
        if [[ "$Rc" -eq 0 ]]; then
            _system_core_write_and_validate "$File_Path" "$Doc_Json" || Rc=$?
        fi
    fi
    resilient_lock_release "$File_Path"
    return "$Rc"
}

system_core_init_metrics_file() {
    local File_Path="$1"
    if [[ -f "$File_Path" ]]; then
        return 0
    fi
    resilient_lock_acquire "$File_Path" 10 || return $?
    local Rc=0
    if [[ ! -f "$File_Path" ]]; then
        local Doc_Json
        Doc_Json="$(system_schema_create_metrics_doc)" || Rc=$?
        if [[ "$Rc" -eq 0 ]]; then
            _system_core_write_and_validate "$File_Path" "$Doc_Json" || Rc=$?
        fi
    fi
    resilient_lock_release "$File_Path"
    return "$Rc"
}

system_core_set_state() {
    local File_Path="$1"
    local State_Key
    local State_Scope
    local State_Value
    State_Key="$(_system_core_sanitize_str "$2")"
    State_Scope="$(_system_core_sanitize_str "${3:-global}")"
    State_Value="$(_system_core_sanitize_str "$4")"
    local Value_Type="${5:-string}"
    local Source_Name
    Source_Name="$(_system_core_sanitize_str "${6:-system_core}")"
    local Is_Active="${7:-true}"

    if [[ -z "$State_Key" ]]; then
        echo "ERROR: State_Key cannot be empty." >&2
        return 1
    fi
    case "$Value_Type" in
        string|integer|number|boolean) ;;
        *)
            echo "ERROR: Invalid State_Value_Type '${Value_Type}'." >&2
            return 1
            ;;
    esac
    case "$Is_Active" in
        true|false) ;;
        *)
            echo "ERROR: Is_Active must be true or false." >&2
            return 1
            ;;
    esac

    system_core_init_state_file "$File_Path" || return $?

    resilient_lock_acquire "$File_Path" 10 || return $?
    local Rc=0
    local Doc_Json=""
    local Updated_Doc=""
    local Record_Uuid=""
    local Now_Utc
    Now_Utc="$(_system_core_utc_now)"

    Doc_Json="$(bejson_core_load_file "$File_Path")" || Rc=$?
    if [[ "$Rc" -eq 0 ]]; then
        local Col_Key Col_Scope Col_Val Col_Type Col_Upd Col_Act Col_Src
        Col_Key="$(_system_core_abs_col_for_field "$Doc_Json" "State_Key")" || Rc=$?
        Col_Scope="$(_system_core_abs_col_for_field "$Doc_Json" "State_Scope")" || Rc=$?
        Col_Val="$(_system_core_abs_col_for_field "$Doc_Json" "State_Value")" || Rc=$?
        Col_Type="$(_system_core_abs_col_for_field "$Doc_Json" "State_Value_Type")" || Rc=$?
        Col_Upd="$(_system_core_abs_col_for_field "$Doc_Json" "Updated_Utc")" || Rc=$?
        Col_Act="$(_system_core_abs_col_for_field "$Doc_Json" "Is_Active")" || Rc=$?
        Col_Src="$(_system_core_abs_col_for_field "$Doc_Json" "Source_Name")" || Rc=$?
    fi

    if [[ "$Rc" -eq 0 ]]; then
        local Existing_Idx
        Existing_Idx="$(printf '%s' "$Doc_Json" | jq -r \
            --argjson ck "$Col_Key" --argjson cs "$Col_Scope" \
            --arg key "$State_Key" --arg scope "$State_Scope" \
            '.Values | to_entries | map(select(.value[$ck] == $key and .value[$cs] == $scope)) | if length > 0 then .[-1].key else -1 end')"

        if [[ "$Existing_Idx" -ge 0 ]]; then
            Record_Uuid="$(printf '%s' "$Doc_Json" | jq -r --argjson idx "$Existing_Idx" '.Values[$idx][0]')"
            Updated_Doc="$(printf '%s' "$Doc_Json" | jq \
                --argjson idx "$Existing_Idx" \
                --argjson cv "$Col_Val" --argjson ct "$Col_Type" \
                --argjson cu "$Col_Upd" --argjson ca "$Col_Act" --argjson csrc "$Col_Src" \
                --arg val "$State_Value" --arg vtype "$Value_Type" \
                --arg upd "$Now_Utc" --argjson act "$Is_Active" --arg src "$Source_Name" \
                '.Values[$idx][$cv] = $val
                 | .Values[$idx][$ct] = $vtype
                 | .Values[$idx][$cu] = $upd
                 | .Values[$idx][$ca] = $act
                 | .Values[$idx][$csrc] = $src')" || Rc=$?
        else
            Record_Uuid="$(_sf_gen_uuid4)"
            local Field_Count
            Field_Count="$(printf '%s' "$Doc_Json" | jq '.Fields | length')"
            Updated_Doc="$(printf '%s' "$Doc_Json" | jq \
                --argjson total "$((Field_Count + 1))" \
                --arg ruuid "$Record_Uuid" \
                --argjson ck "$Col_Key" --argjson cs "$Col_Scope" \
                --argjson cv "$Col_Val" --argjson ct "$Col_Type" \
                --argjson cu "$Col_Upd" --argjson ca "$Col_Act" --argjson csrc "$Col_Src" \
                --arg key "$State_Key" --arg scope "$State_Scope" \
                --arg val "$State_Value" --arg vtype "$Value_Type" \
                --arg upd "$Now_Utc" --argjson act "$Is_Active" --arg src "$Source_Name" \
                '([range(0; $total) | null]
                  | .[0] = $ruuid
                  | .[$ck] = $key
                  | .[$cs] = $scope
                  | .[$cv] = $val
                  | .[$ct] = $vtype
                  | .[$cu] = $upd
                  | .[$ca] = $act
                  | .[$csrc] = $src) as $row
                 | .Values += [$row]')" || Rc=$?
        fi
    fi

    if [[ "$Rc" -eq 0 ]]; then
        _system_core_write_and_validate "$File_Path" "$Updated_Doc" || Rc=$?
    fi

    resilient_lock_release "$File_Path"
    if [[ "$Rc" -eq 0 ]]; then
        printf '%s\n' "$Record_Uuid"
    fi
    return "$Rc"
}

system_core_get_state() {
    local File_Path="$1"
    local State_Key
    local State_Scope
    State_Key="$(_system_core_sanitize_str "$2")"
    State_Scope="$(_system_core_sanitize_str "${3:-global}")"
    local Default_Val="${4:-}"

    if [[ ! -f "$File_Path" ]]; then
        printf '%s\n' "$Default_Val"
        return 0
    fi

    local Doc_Json
    Doc_Json="$(bejson_core_load_file "$File_Path")" || return $?
    local Col_Key Col_Scope Col_Val Col_Act
    Col_Key="$(_system_core_abs_col_for_field "$Doc_Json" "State_Key")" || return $?
    Col_Scope="$(_system_core_abs_col_for_field "$Doc_Json" "State_Scope")" || return $?
    Col_Val="$(_system_core_abs_col_for_field "$Doc_Json" "State_Value")" || return $?
    Col_Act="$(_system_core_abs_col_for_field "$Doc_Json" "Is_Active")" || return $?

    local Found_Val
    Found_Val="$(printf '%s' "$Doc_Json" | jq -r \
        --argjson ck "$Col_Key" --argjson cs "$Col_Scope" \
        --argjson cv "$Col_Val" --argjson ca "$Col_Act" \
        --arg key "$State_Key" --arg scope "$State_Scope" --arg def "$Default_Val" \
        '.Values
         | map(select(.[$ck] == $key and .[$cs] == $scope and .[$ca] == true))
         | if length > 0 then .[-1][$cv] else $def end')"
    printf '%s\n' "$Found_Val"
}

system_core_tombstone_state() {
    local File_Path="$1"
    local State_Key="$2"
    local State_Scope="${3:-global}"
    local Current_Val
    Current_Val="$(system_core_get_state "$File_Path" "$State_Key" "$State_Scope" "")"
    system_core_set_state "$File_Path" "$State_Key" "$State_Scope" "$Current_Val" "string" "tombstone" "false"
}

system_core_record_metric() {
    local File_Path="$1"
    local Metric_Name
    local Metric_Category
    Metric_Name="$(_system_core_sanitize_str "$2")"
    Metric_Category="$(_system_core_sanitize_str "${3:-general}")"
    local Metric_Num="${4:-0}"
    local Metric_Text
    local Metric_Unit
    local Interface_Name
    Metric_Text="$(_system_core_sanitize_str "${5:-}")"
    Metric_Unit="$(_system_core_sanitize_str "${6:-count}")"
    Interface_Name="$(_system_core_sanitize_str "${7:-none}")"
    local Is_Metered="${8:-false}"

    if [[ -z "$Metric_Name" ]]; then
        echo "ERROR: Metric_Name cannot be empty." >&2
        return 1
    fi
    if ! printf '%s' "$Metric_Num" | grep -Eq '^-?[0-9]+(\.[0-9]+)?$'; then
        echo "ERROR: Metric_Value_Number must be numeric, got '${Metric_Num}'." >&2
        return 1
    fi
    case "$Is_Metered" in
        true|false) ;;
        *)
            echo "ERROR: Is_Metered must be true or false." >&2
            return 1
            ;;
    esac

    system_core_init_metrics_file "$File_Path" || return $?

    resilient_lock_acquire "$File_Path" 10 || return $?
    local Rc=0
    local Doc_Json=""
    local Updated_Doc=""
    local Record_Uuid=""
    local Now_Utc
    Now_Utc="$(_system_core_utc_now)"

    Doc_Json="$(bejson_core_load_file "$File_Path")" || Rc=$?
    if [[ "$Rc" -eq 0 ]]; then
        local Col_Name Col_Cat Col_Num Col_Text Col_Unit Col_Iface Col_Rec Col_Met
        Col_Name="$(_system_core_abs_col_for_field "$Doc_Json" "Metric_Name")" || Rc=$?
        Col_Cat="$(_system_core_abs_col_for_field "$Doc_Json" "Metric_Category")" || Rc=$?
        Col_Num="$(_system_core_abs_col_for_field "$Doc_Json" "Metric_Value_Number")" || Rc=$?
        Col_Text="$(_system_core_abs_col_for_field "$Doc_Json" "Metric_Value_Text")" || Rc=$?
        Col_Unit="$(_system_core_abs_col_for_field "$Doc_Json" "Metric_Unit")" || Rc=$?
        Col_Iface="$(_system_core_abs_col_for_field "$Doc_Json" "Interface_Name")" || Rc=$?
        Col_Rec="$(_system_core_abs_col_for_field "$Doc_Json" "Recorded_Utc")" || Rc=$?
        Col_Met="$(_system_core_abs_col_for_field "$Doc_Json" "Is_Metered")" || Rc=$?
    fi

    if [[ "$Rc" -eq 0 ]]; then
        Record_Uuid="$(_sf_gen_uuid4)"
        local Field_Count
        Field_Count="$(printf '%s' "$Doc_Json" | jq '.Fields | length')"
        Updated_Doc="$(printf '%s' "$Doc_Json" | jq \
            --argjson total "$((Field_Count + 1))" \
            --arg ruuid "$Record_Uuid" \
            --argjson cn "$Col_Name" --argjson cc "$Col_Cat" \
            --argjson cnum "$Col_Num" --argjson ct "$Col_Text" \
            --argjson cu "$Col_Unit" --argjson ci "$Col_Iface" \
            --argjson cr "$Col_Rec" --argjson cm "$Col_Met" \
            --arg mname "$Metric_Name" --arg mcat "$Metric_Category" \
            --argjson mnum "$Metric_Num" --arg mtext "$Metric_Text" \
            --arg munit "$Metric_Unit" --arg miface "$Interface_Name" \
            --arg mrec "$Now_Utc" --argjson mmet "$Is_Metered" \
            '([range(0; $total) | null]
              | .[0] = $ruuid
              | .[$cn] = $mname
              | .[$cc] = $mcat
              | .[$cnum] = $mnum
              | .[$ct] = $mtext
              | .[$cu] = $munit
              | .[$ci] = $miface
              | .[$cr] = $mrec
              | .[$cm] = $mmet) as $row
             | .Values += [$row]')" || Rc=$?
    fi

    if [[ "$Rc" -eq 0 ]]; then
        _system_core_write_and_validate "$File_Path" "$Updated_Doc" || Rc=$?
    fi

    resilient_lock_release "$File_Path"
    if [[ "$Rc" -eq 0 ]]; then
        printf '%s\n' "$Record_Uuid"
    fi
    return "$Rc"
}

system_core_get_latest_metric() {
    local File_Path="$1"
    local Metric_Name="$2"
    local Metric_Category="${3:-}"

    if [[ ! -f "$File_Path" ]]; then
        echo "null"
        return 0
    fi

    local Doc_Json
    Doc_Json="$(bejson_core_load_file "$File_Path")" || return $?
    local Col_Name Col_Cat Col_Num Col_Text Col_Unit Col_Iface Col_Rec Col_Met
    Col_Name="$(_system_core_abs_col_for_field "$Doc_Json" "Metric_Name")" || return $?
    Col_Cat="$(_system_core_abs_col_for_field "$Doc_Json" "Metric_Category")" || return $?
    Col_Num="$(_system_core_abs_col_for_field "$Doc_Json" "Metric_Value_Number")" || return $?
    Col_Text="$(_system_core_abs_col_for_field "$Doc_Json" "Metric_Value_Text")" || return $?
    Col_Unit="$(_system_core_abs_col_for_field "$Doc_Json" "Metric_Unit")" || return $?
    Col_Iface="$(_system_core_abs_col_for_field "$Doc_Json" "Interface_Name")" || return $?
    Col_Rec="$(_system_core_abs_col_for_field "$Doc_Json" "Recorded_Utc")" || return $?
    Col_Met="$(_system_core_abs_col_for_field "$Doc_Json" "Is_Metered")" || return $?

    printf '%s' "$Doc_Json" | jq -c \
        --argjson cn "$Col_Name" --argjson cc "$Col_Cat" \
        --argjson cnum "$Col_Num" --argjson ct "$Col_Text" \
        --argjson cu "$Col_Unit" --argjson ci "$Col_Iface" \
        --argjson cr "$Col_Rec" --argjson cm "$Col_Met" \
        --arg mname "$Metric_Name" --arg mcat "$Metric_Category" \
        '.Values
         | map(select(.[$cn] == $mname and ($mcat == "" or .[$cc] == $mcat)))
         | if length == 0 then null else .[-1] | {
             record_uuid: .[0],
             Metric_Name: .[$cn],
             Metric_Category: .[$cc],
             Metric_Value_Number: .[$cnum],
             Metric_Value_Text: .[$ct],
             Metric_Unit: .[$cu],
             Interface_Name: .[$ci],
             Recorded_Utc: .[$cr],
             Is_Metered: .[$cm]
           } end'
}

system_core_sum_metric() {
    local File_Path="$1"
    local Metric_Name="$2"
    local Metric_Category="${3:-}"

    if [[ ! -f "$File_Path" ]]; then
        echo "0"
        return 0
    fi

    local Doc_Json
    Doc_Json="$(bejson_core_load_file "$File_Path")" || return $?
    local Col_Name Col_Cat Col_Num
    Col_Name="$(_system_core_abs_col_for_field "$Doc_Json" "Metric_Name")" || return $?
    Col_Cat="$(_system_core_abs_col_for_field "$Doc_Json" "Metric_Category")" || return $?
    Col_Num="$(_system_core_abs_col_for_field "$Doc_Json" "Metric_Value_Number")" || return $?

    printf '%s' "$Doc_Json" | jq -r \
        --argjson cn "$Col_Name" --argjson cc "$Col_Cat" --argjson cnum "$Col_Num" \
        --arg mname "$Metric_Name" --arg mcat "$Metric_Category" \
        '[.Values[] | select(.[$cn] == $mname and ($mcat == "" or .[$cc] == $mcat)) | .[$cnum]] | add // 0'
}

system_core_detect_network() {
    local Ifconfig_Out=""
    if command -v ifconfig >/dev/null 2>&1; then
        Ifconfig_Out="$(ifconfig 2>/dev/null || true)"
    fi

    local Active_Lines
    Active_Lines="$(printf '%s\n' "$Ifconfig_Out" | awk '
        /^[a-zA-Z0-9_.-]+: flags=/ {
            iface = $1; sub(/:$/, "", iface)
            is_up = ($0 ~ /<[^>]*UP[^>]*>/ && $0 !~ /LOOPBACK/)
            next
        }
        is_up && /inet [0-9]+\.[0-9]+\.[0-9]+\.[0-9]+/ {
            for (i = 1; i <= NF; i++) {
                if ($i == "inet" && $(i+1) != "0.0.0.0" && $(i+1) !~ /^127\./) {
                    print iface
                    is_up = 0
                    break
                }
            }
        }
    ')"

    local Iface_Line
    while IFS= read -r Iface_Line; do
        case "$Iface_Line" in
            wlan*|wifi*|swlan*|eth*)
                printf 'WIFI|%s|false\n' "$Iface_Line"
                return 0
                ;;
        esac
    done <<< "$Active_Lines"

    while IFS= read -r Iface_Line; do
        case "$Iface_Line" in
            rmnet*|ccmni*|pdp*|wwan*|cellular*)
                printf 'MOBILE_DATA|%s|true\n' "$Iface_Line"
                return 0
                ;;
        esac
    done <<< "$Active_Lines"

    if command -v termux-wifi-connectioninfo >/dev/null 2>&1; then
        local Wifi_Json
        Wifi_Json="$(timeout 2 termux-wifi-connectioninfo 2>/dev/null || true)"
        if [[ -n "$Wifi_Json" ]]; then
            local Sup_State Wifi_Ip
            Sup_State="$(printf '%s' "$Wifi_Json" | jq -r '.supplicant_state // ""' 2>/dev/null || true)"
            Wifi_Ip="$(printf '%s' "$Wifi_Json" | jq -r '.ip // ""' 2>/dev/null || true)"
            if [[ "$Sup_State" == "COMPLETED" && -n "$Wifi_Ip" && "$Wifi_Ip" != "0.0.0.0" ]]; then
                printf 'WIFI|termux-wifi:%s|false\n' "$Wifi_Ip"
                return 0
            fi
        fi
    fi

    printf 'UNKNOWN|none|true\n'
}

system_core_capture_network_snapshot() {
    local State_File="$1"
    local Metrics_File="$2"

    local Net_Info Net_Mode Net_Iface Is_Metered
    Net_Info="$(system_core_detect_network)"
    IFS='|' read -r Net_Mode Net_Iface Is_Metered <<< "$Net_Info"

    system_core_set_state "$State_File" "network_mode" "network" "$Net_Mode" "string" "network_probe" "true" >/dev/null || return $?
    system_core_set_state "$State_File" "network_interface" "network" "$Net_Iface" "string" "network_probe" "true" >/dev/null || return $?
    system_core_set_state "$State_File" "is_metered" "network" "$Is_Metered" "boolean" "network_probe" "true" >/dev/null || return $?

    local Metered_Num="0"
    [[ "$Is_Metered" == "true" ]] && Metered_Num="1"
    system_core_record_metric "$Metrics_File" "network_mode_sample" "network" "$Metered_Num" "$Net_Mode" "mode" "$Net_Iface" "$Is_Metered" >/dev/null || return $?
    printf '%s|%s|%s\n' "$Net_Mode" "$Net_Iface" "$Is_Metered"
}

system_core_estimate_transcript_bytes() {
    local Transcript_Path="$1"
    if [[ -z "$Transcript_Path" || ! -f "$Transcript_Path" ]]; then
        printf '0|0|0\n'
        return 0
    fi

    local File_Bytes Turn_Count Est_Cumulative
    File_Bytes="$(wc -c < "$Transcript_Path" | tr -d '[:space:]')"
    [[ -z "$File_Bytes" ]] && File_Bytes=0

    Turn_Count="$(grep -c '"PLANNER_RESPONSE"' "$Transcript_Path" 2>/dev/null || true)"
    [[ -z "$Turn_Count" ]] && Turn_Count=0
    if [[ "$Turn_Count" -eq 0 && "$File_Bytes" -gt 0 ]]; then
        Turn_Count="$(wc -l < "$Transcript_Path" | tr -d '[:space:]')"
        [[ -z "$Turn_Count" || "$Turn_Count" -eq 0 ]] && Turn_Count=1
    fi

    if [[ "$Turn_Count" -gt 0 ]]; then
        Est_Cumulative=$(( File_Bytes * (Turn_Count + 1) / 2 ))
    else
        Est_Cumulative=0
    fi

    printf '%s|%s|%s\n' "$File_Bytes" "$Turn_Count" "$Est_Cumulative"
}

system_core_record_transcript_bandwidth() {
    local Metrics_File="$1"
    local Transcript_Path="$2"
    local State_File="${3:-}"

    local Est_Info File_Bytes Turn_Count Est_Cumulative
    Est_Info="$(system_core_estimate_transcript_bytes "$Transcript_Path")"
    IFS='|' read -r File_Bytes Turn_Count Est_Cumulative <<< "$Est_Info"

    local Net_Info Net_Mode Net_Iface Is_Metered
    Net_Info="$(system_core_detect_network)"
    IFS='|' read -r Net_Mode Net_Iface Is_Metered <<< "$Net_Info"

    system_core_record_metric "$Metrics_File" "transcript_file_bytes" "bandwidth" "$File_Bytes" "turns:${Turn_Count}" "bytes" "$Net_Iface" "$Is_Metered" >/dev/null || return $?
    system_core_record_metric "$Metrics_File" "session_est_payload_bytes" "bandwidth" "$Est_Cumulative" "mode:${Net_Mode};turns:${Turn_Count}" "bytes" "$Net_Iface" "$Is_Metered" >/dev/null || return $?

    if [[ -n "$State_File" ]]; then
        system_core_set_state "$State_File" "last_session_est_bytes" "bandwidth" "$Est_Cumulative" "integer" "transcript_estimator" "true" >/dev/null || return $?
        system_core_set_state "$State_File" "last_session_turns" "bandwidth" "$Turn_Count" "integer" "transcript_estimator" "true" >/dev/null || return $?
    fi

    printf '%s|%s|%s|%s|%s\n' "$File_Bytes" "$Turn_Count" "$Est_Cumulative" "$Net_Mode" "$Net_Iface"
}

_system_core_parse_netstats_uid_output() {
    local Raw_Dump="$1"
    local Target_Uid="$2"
    printf '%s\n' "$Raw_Dump" | awk -v uid="$Target_Uid" '
        BEGIN { in_uid = 0; rx = 0; tx = 0; matched = 0 }
        /uid=/ {
            if ($0 ~ ("uid=" uid "([^0-9]|$)")) {
                in_uid = 1
                matched = 1
            } else {
                in_uid = 0
            }
        }
        in_uid && /rb=/ {
            for (i = 1; i <= NF; i++) {
                if ($i ~ /^rb=[0-9]+/) {
                    v = $i; sub(/^rb=/, "", v); sub(/[^0-9].*$/, "", v); rx += v
                } else if ($i ~ /^tb=[0-9]+/) {
                    v = $i; sub(/^tb=/, "", v); sub(/[^0-9].*$/, "", v); tx += v
                }
            }
        }
        END {
            if (matched == 0) {
                print "UNMATCHED"
            } else {
                printf "%.0f|%.0f|%.0f\n", rx, tx, (rx + tx)
            }
        }
    '
}

system_core_read_adb_netstats_uid() {
    local Target_Uid="${1:-$(id -u)}"
    local Raw_Dump=""
    local Source_Label=""

    if command -v adb >/dev/null 2>&1; then
        local Adb_State
        Adb_State="$(timeout 2 adb get-state 2>/dev/null || true)"
        if [[ "$Adb_State" == "device" ]]; then
            Raw_Dump="$(timeout 3 adb shell dumpsys netstats --uid 2>/dev/null || true)"
            Source_Label="adb"
        fi
    fi

    if [[ -z "$Raw_Dump" && "${BEJSON_ALLOW_SU:-0}" == "1" ]] && command -v su >/dev/null 2>&1; then
        Raw_Dump="$(timeout 3 su -c "dumpsys netstats --uid" 2>/dev/null || true)"
        Source_Label="su"
    fi

    if [[ -z "$Raw_Dump" ]]; then
        echo "ERROR: ADB netstats unavailable (connect Wireless ADB or set BEJSON_ALLOW_SU=1)." >&2
        return 1
    fi

    local Parsed
    Parsed="$(_system_core_parse_netstats_uid_output "$Raw_Dump" "$Target_Uid")"
    if [[ "$Parsed" == "UNMATCHED" || -z "$Parsed" ]]; then
        echo "ERROR: UID ${Target_Uid} not found in dumpsys netstats output." >&2
        return 1
    fi

    printf '%s|%s\n' "$Parsed" "$Source_Label"
}

system_core_record_adb_bandwidth() {
    local Metrics_File="$1"
    local Target_Uid="${2:-$(id -u)}"
    local State_File="${3:-}"

    local Netstats_Line Rx_Bytes Tx_Bytes Total_Bytes Source_Label
    Netstats_Line="$(system_core_read_adb_netstats_uid "$Target_Uid")" || return $?
    IFS='|' read -r Rx_Bytes Tx_Bytes Total_Bytes Source_Label <<< "$Netstats_Line"

    local Net_Info Net_Mode Net_Iface Is_Metered
    Net_Info="$(system_core_detect_network)"
    IFS='|' read -r Net_Mode Net_Iface Is_Metered <<< "$Net_Info"

    system_core_record_metric "$Metrics_File" "adb_uid_rx_bytes" "bandwidth" "$Rx_Bytes" "uid:${Target_Uid};src:${Source_Label}" "bytes" "$Net_Iface" "$Is_Metered" >/dev/null || return $?
    system_core_record_metric "$Metrics_File" "adb_uid_tx_bytes" "bandwidth" "$Tx_Bytes" "uid:${Target_Uid};src:${Source_Label}" "bytes" "$Net_Iface" "$Is_Metered" >/dev/null || return $?
    system_core_record_metric "$Metrics_File" "adb_uid_total_bytes" "bandwidth" "$Total_Bytes" "uid:${Target_Uid};src:${Source_Label}" "bytes" "$Net_Iface" "$Is_Metered" >/dev/null || return $?

    if [[ -n "$State_File" ]]; then
        system_core_set_state "$State_File" "adb_uid_total_bytes" "bandwidth" "$Total_Bytes" "integer" "$Source_Label" "true" >/dev/null || return $?
    fi

    printf '%s|%s|%s|%s\n' "$Rx_Bytes" "$Tx_Bytes" "$Total_Bytes" "$Source_Label"
}
