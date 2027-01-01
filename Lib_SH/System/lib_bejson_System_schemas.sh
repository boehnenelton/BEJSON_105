#!/usr/bin/env bash
# @bejson:mod id=system_schemas deps=bejson_core
# -----------------------------------------------------------------------------
# Library:         lib_bejson_System_schemas.sh
# Family:          System
# Module Purpose:  Canonical BEJSON 105a schema builders for System_State and System_Metric.
# Architecture:    BEJSON Integrity Era (105a primitives-only, minted field_uuid, implicit row[0] record_uuid)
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

SCRIPT_NAME="lib_bejson_System_schemas.sh"
PROJECT_NAME="libraries_105_Lib_SH_System"
SCRIPT_VERSION=2
SCRIPT_PATH="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_PATH="${BEJSON_PROJECT_PATH:-$(cd "${SCRIPT_PATH}/../.." && pwd)}"

_system_schemas_require_core() {
    if ! declare -F _sf_gen_uuid4 >/dev/null 2>&1; then
        local Core_Path="${SCRIPT_PATH}/../Core/lib_bejson_Core_bejson_core.sh"
        if [[ ! -f "$Core_Path" ]]; then
            echo "ERROR: Missing Core library at ${Core_Path}" >&2
            return 1
        fi
        # shellcheck source=/dev/null
        source "$Core_Path"
    fi
}

_system_schemas_mint_field_json() {
    local Field_Name="$1"
    local Field_Type="$2"
    local Field_Uuid
    Field_Uuid="$(_sf_gen_uuid4)"
    jq -n \
        --arg name "$Field_Name" \
        --arg type "$Field_Type" \
        --arg fuuid "$Field_Uuid" \
        '{name: $name, type: $type, field_uuid: $fuuid}'
}

system_schema_get_required_fields() {
    local Record_Type="$1"
    case "$Record_Type" in
        System_State)
            printf '%s\n' \
                "State_Key:string" \
                "State_Scope:string" \
                "State_Value:string" \
                "State_Value_Type:string" \
                "Updated_Utc:string" \
                "Is_Active:boolean" \
                "Source_Name:string"
            ;;
        System_Metric)
            printf '%s\n' \
                "Metric_Name:string" \
                "Metric_Category:string" \
                "Metric_Value_Number:number" \
                "Metric_Value_Text:string" \
                "Metric_Unit:string" \
                "Interface_Name:string" \
                "Recorded_Utc:string" \
                "Is_Metered:boolean"
            ;;
        *)
            echo "ERROR: Unknown System schema record type: ${Record_Type}" >&2
            return 1
            ;;
    esac
}

_system_schema_build_105a_doc() {
    local Record_Type="$1"
    _system_schemas_require_core || return 1

    local Fields_Stream=""
    local Spec_Line Field_Name Field_Type Field_Obj
    while IFS= read -r Spec_Line; do
        [[ -z "$Spec_Line" ]] && continue
        Field_Name="${Spec_Line%%:*}"
        Field_Type="${Spec_Line#*:}"
        Field_Obj="$(_system_schemas_mint_field_json "$Field_Name" "$Field_Type")" || return 1
        Fields_Stream+="${Field_Obj}"$'\n'
    done < <(system_schema_get_required_fields "$Record_Type")

    local Fields_Array
    Fields_Array="$(printf '%s' "$Fields_Stream" | jq -s '.')" || return 1

    jq -n \
        --arg rt "$Record_Type" \
        --argjson fields "$Fields_Array" \
        '{
            Format: "BEJSON",
            Format_Version: "105a",
            Format_Creator: "Elton Boehnen",
            Records_Type: [$rt],
            Fields: $fields,
            Values: []
        }'
}

system_schema_create_state_doc() {
    _system_schema_build_105a_doc "System_State"
}

system_schema_create_metrics_doc() {
    _system_schema_build_105a_doc "System_Metric"
}
