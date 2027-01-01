#!/usr/bin/env bash
# @bejson:mod id=system_validator deps=bejson_validator,system_schemas
# -----------------------------------------------------------------------------
# Library:         lib_bejson_System_validator.sh
# Family:          System
# Module Purpose:  Domain validator for System_State and System_Metric BEJSON 105a documents.
# Architecture:    Delegates base BEJSON 105a validation to Lib_SH/Core before enforcing System invariants.
# Format_Scope:    105a
# Version:         2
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

SCRIPT_NAME="lib_bejson_System_validator.sh"
PROJECT_NAME="libraries_105_Lib_SH_System"
SCRIPT_VERSION=2
SCRIPT_PATH="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_PATH="${BEJSON_PROJECT_PATH:-$(cd "${SCRIPT_PATH}/../.." && pwd)}"

_SYSTEM_VAL_CORE_DIR="${SCRIPT_PATH}/../Core"
# shellcheck source=/dev/null
source "${_SYSTEM_VAL_CORE_DIR}/lib_bejson_Core_bejson_errors.sh"
# shellcheck source=/dev/null
source "${_SYSTEM_VAL_CORE_DIR}/lib_bejson_Core_bejson_validator.sh"
# shellcheck source=/dev/null
source "${SCRIPT_PATH}/lib_bejson_System_schemas.sh"

_system_validator_check_base_and_fields() {
    local File_Path="$1"
    local Expected_Type="$2"

    if [[ ! -f "$File_Path" ]]; then
        echo "FAIL: File not found: ${File_Path}" >&2
        return 1
    fi

    bejson_validator_validate_file "$File_Path" >/dev/null || return $?

    local Format_Ver Record_Type
    Format_Ver="$(jq -r '.Format_Version // ""' "$File_Path")"
    Record_Type="$(jq -r '.Records_Type[0] // ""' "$File_Path")"

    if [[ "$Format_Ver" != "105a" ]]; then
        echo "FAIL: ${Expected_Type} requires Format_Version 105a, got '${Format_Ver}'." >&2
        return 1
    fi
    if [[ "$Record_Type" != "$Expected_Type" ]]; then
        echo "FAIL: Expected Records_Type '${Expected_Type}', got '${Record_Type}'." >&2
        return 1
    fi

    local Spec_Line Field_Name Field_Type Actual_Type
    while IFS= read -r Spec_Line; do
        [[ -z "$Spec_Line" ]] && continue
        Field_Name="${Spec_Line%%:*}"
        Field_Type="${Spec_Line#*:}"
        Actual_Type="$(jq -r --arg fn "$Field_Name" '(.Fields[] | select(.name == $fn) | .type) // ""' "$File_Path")"
        if [[ -z "$Actual_Type" ]]; then
            echo "FAIL: Missing required field '${Field_Name}' in ${Expected_Type}." >&2
            return 1
        fi
        if [[ "$Actual_Type" != "$Field_Type" ]]; then
            echo "FAIL: Field '${Field_Name}' expects type '${Field_Type}', got '${Actual_Type}'." >&2
            return 1
        fi
    done < <(system_schema_get_required_fields "$Expected_Type")

    return 0
}

system_validator_validate_state_file() {
    local File_Path="$1"
    _system_validator_check_base_and_fields "$File_Path" "System_State" || return $?

    local Domain_Err
    Domain_Err="$(jq -r '
        (.Fields | to_entries | map({(.value.name): (.key + 1)}) | add) as $fm
        | [
            (.Values[] | select((.[$fm.State_Key] | type != "string") or (.[$fm.State_Key] | length == 0))
                | "Empty or non-string State_Key in row " + (.[0] | tostring)),
            (.Values[] | select((.[$fm.State_Value_Type] == "string" or .[$fm.State_Value_Type] == "integer" or .[$fm.State_Value_Type] == "number" or .[$fm.State_Value_Type] == "boolean") | not)
                | "Invalid State_Value_Type in row " + (.[0] | tostring)),
            ((.Values | map(select(.[$fm.Is_Active] == true) | (.[$fm.State_Scope] + "::" + .[$fm.State_Key]))
              | group_by(.) | map(select(length > 1)) | .[]
              | "Duplicate active State_Scope::State_Key: " + .[0]))
          ] | .[0] // ""
    ' "$File_Path")"

    if [[ -n "$Domain_Err" ]]; then
        echo "FAIL: System_State invariant violation: ${Domain_Err}" >&2
        return 1
    fi
    return 0
}

system_validator_validate_metrics_file() {
    local File_Path="$1"
    _system_validator_check_base_and_fields "$File_Path" "System_Metric" || return $?

    local Domain_Err
    Domain_Err="$(jq -r '
        (.Fields | to_entries | map({(.value.name): (.key + 1)}) | add) as $fm
        | [
            (.Values[] | select((.[$fm.Metric_Name] | type != "string") or (.[$fm.Metric_Name] | length == 0))
                | "Empty or non-string Metric_Name in row " + (.[0] | tostring)),
            (.Values[] | select(.[$fm.Metric_Value_Number] | type != "number")
                | "Non-numeric Metric_Value_Number in row " + (.[0] | tostring)),
            (.Values[] | select(.[$fm.Is_Metered] | type != "boolean")
                | "Non-boolean Is_Metered in row " + (.[0] | tostring))
          ] | .[0] // ""
    ' "$File_Path")"

    if [[ -n "$Domain_Err" ]]; then
        echo "FAIL: System_Metric invariant violation: ${Domain_Err}" >&2
        return 1
    fi
    return 0
}

system_validator_validate_file() {
    local File_Path="$1"
    local Record_Type
    Record_Type="$(jq -r '.Records_Type[0] // ""' "$File_Path" 2>/dev/null || true)"
    case "$Record_Type" in
        System_State)
            system_validator_validate_state_file "$File_Path"
            ;;
        System_Metric)
            system_validator_validate_metrics_file "$File_Path"
            ;;
        *)
            echo "FAIL: Unsupported System Records_Type '${Record_Type}' in ${File_Path}." >&2
            return 1
            ;;
    esac
}
