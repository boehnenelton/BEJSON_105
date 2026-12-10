# @bejson:mod id=sf_core deps=bejson_core,bejson_errors,sf_validator
# Library:        lib_bejson_Core_sf_core.sh
# Family:         Core
# Description:    Single-File Multi-Entity (BEJSON 104SF / 105SF) core engine for Bash + jq.
# Format_Scope:   105SF
# Version:        1.2.0
# Release_Version: 310
# Date:           2026-12-06
# Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
# RELATIONAL_ID:  68b097c5-bb85-445d-83af-2b3133cb4a28

[[ -n "${_LIB_BEJSON_CORE_SF_CORE_LOADED:-}" ]] && return 0
readonly _LIB_BEJSON_CORE_SF_CORE_LOADED=1

_SF_CORE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib_bejson_Core_bejson_errors.sh
source "$_SF_CORE_DIR/lib_bejson_Core_bejson_errors.sh"
# shellcheck source=lib_bejson_Core_sf_validator.sh
source "$_SF_CORE_DIR/lib_bejson_Core_sf_validator.sh"

_sf_gen_uuid4() {
    if [[ -r /proc/sys/kernel/random/uuid ]]; then
        cat /proc/sys/kernel/random/uuid
    elif command -v python3 >/dev/null 2>&1; then
        python3 -c 'import uuid; print(uuid.uuid4())'
    else
        printf '%04x%04x-%04x-4%03x-%x%03x-%04x%04x%04x\n' \
            $RANDOM $RANDOM $RANDOM $((RANDOM & 0x0fff)) \
            $((8 + (RANDOM % 4))) $((RANDOM & 0x0fff)) \
            $RANDOM $RANDOM $RANDOM
    fi
}

# sf_core_add_record <file> <entity> <json_row_values_array_without_uuid>
# Appends a dense row to Values_<entity> (prepending UUIDv4 for 105SF), validates, and atomically writes.
sf_core_add_record() {
    local file_path="$1"
    local entity="$2"
    local row_json="$3"
    if [[ ! -f "$file_path" ]]; then
        echo "[$E_FILE_NOT_FOUND] File not found: $file_path" >&2
        return "$E_FILE_NOT_FOUND"
    fi
    if ! jq -e --arg e "$entity" '. as $d | ($d.Records_Type | type == "array") and ($e | IN($d.Records_Type[]))' "$file_path" >/dev/null 2>&1; then
        echo "[$E_INVALID_RECORDS_TYPE] Unknown entity: $entity" >&2
        return "$E_INVALID_RECORDS_TYPE"
    fi
    local ver
    ver="$(jq -r '.Format_Version' "$file_path")"
    local tmp
    tmp="$(mktemp "${file_path}.XXXXXX.tmp")"

    if [[ "$ver" == "105SF" ]]; then
        local ruuid
        ruuid="$(_sf_gen_uuid4)"
        jq --arg e "$entity" --arg u "$ruuid" --argjson r "$row_json" \
            '.["Values_" + $e] += [[$u] + $r]' "$file_path" > "$tmp" || { rm -f "$tmp"; return "$E_CORE_WRITE_FAILED"; }
        local vrc=0
        validate_sf_file "$tmp" || vrc=$?
        if [[ "$vrc" -ne 0 ]]; then
            rm -f "$tmp"
            return "$vrc"
        fi
        mv "$tmp" "$file_path"
        printf '%s\n' "$ruuid"
    else
        echo "[$E_INVALID_VERSION] Unsupported SF version: $ver" >&2
        return "$E_INVALID_VERSION"
    fi
}

# sf_core_get_records <file> <entity>
sf_core_get_records() {
    local file_path="$1"
    local entity="$2"
    jq --arg e "$entity" '
      (.Format_Version == "105SF") as $is105 |
      (if $is105 then 1 else 0 end) as $off |
      .["Fields_" + $e] as $flds |
      .["Values_" + $e] | map(
        . as $row |
        (if $is105 then {"record_uuid": $row[0]} else {} end) +
        (reduce range(0; ($flds | length)) as $i ({}; .[$flds[$i].name] = $row[$i + $off]))
      )
    ' "$file_path"
}

export -f sf_core_create_document sf_core_add_record sf_core_get_records
