# @bejson:mod id=legacy_validator deps=bejson_errors,bejson_validator
# Module Purpose: Legacy BEJSON 104db (DEPRECATED) and Nested BEJSON cell validator for Bash + jq.
# Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
# Format_Creator: Elton Boehnen
# Library:        lib_bejson_Core_legacy_validator.sh
# Family:         Core
# Description:    Legacy BEJSON 104db (DEPRECATED) and Nested BEJSON cell validator for Bash + jq.
#                 Maintained and debugged for legacy projects only. Do NOT start new projects
#                 with 104db — use BEJSON 105SF or MFDB 1.40 instead.
# Format_Scope:   104db (DEPRECATED) | Nested BEJSON (Legacy)
# Version:        1.0.0
# Release_Version: 350
# Date:           2026-12-10
# Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
# RELATIONAL_ID:  ec5a5d1c-0ba7-4413-a764-d2efb6b2ef86

[[ -n "${_LIB_BEJSON_CORE_LEGACY_VALIDATOR_LOADED:-}" ]] && return 0
readonly _LIB_BEJSON_CORE_LEGACY_VALIDATOR_LOADED=1

_LEGACY_VAL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib_bejson_Core_bejson_errors.sh
[[ -f "$_LEGACY_VAL_DIR/lib_bejson_Core_bejson_errors.sh" ]] && source "$_LEGACY_VAL_DIR/lib_bejson_Core_bejson_errors.sh"

LEGACY_104DB_DEPRECATION_NOTICE="BEJSON 104db is OFFICIALLY DEPRECATED. Maintained for legacy projects only — do NOT start new projects with 104db. Use BEJSON 105SF or MFDB 1.40 instead."

validate_104db_string() {
    local payload="$1"
    local persisted="${2:-1}"
    echo "[DEPRECATION WARNING] $LEGACY_104DB_DEPRECATION_NOTICE" >&2
    if ! printf '%s' "$payload" | jq -e 'type == "object"' >/dev/null 2>&1; then
        echo "[$E_INVALID_JSON] Root 104db document must be a JSON object." >&2
        return "${E_INVALID_JSON:-2}"
    fi
    local result
    result="$(printf '%s' "$payload" | jq -r --argjson persisted "$persisted" '
      def matches_type($t):
        if . == null then true
        elif $t == "string" then (type == "string")
        elif $t == "boolean" then (type == "boolean")
        elif $t == "integer" then (type == "number" and (. == floor))
        elif $t == "number" then (type == "number")
        elif $t == "array" then (type == "array")
        elif $t == "object" then (type == "object")
        else false end;

      if (has("Format") and has("Format_Version") and has("Format_Creator") and has("Records_Type") and has("Fields") and has("Values")) | not then
        "3|Missing mandatory 104db key"
      elif ($persisted == 1 and (has("_bejson_field_map") or has("_bejson_field_map_fp"))) then
        "16|In-memory field map cache must be stripped before persisting 104db"
      elif .Format != "BEJSON" then "4|Format must equal BEJSON"
      elif .Format_Version != "104db" then "5|Format_Version must equal 104db"
      elif ((.Records_Type | type) != "array" or (.Records_Type | length) < 1) then "6|104db Records_Type must be non-empty array"
      elif ((.Fields | type) != "array" or (.Fields | length) < 1) then "7|104db Fields must be non-empty array"
      elif (.Fields[0].name != "Record_Type_Parent" or .Fields[0].type != "string") then "7|104db Fields[0] must be Record_Type_Parent (string)"
      elif ((.Fields | map(.name) | unique | length) != (.Fields | length)) then "84|Duplicate 104db field name"
      elif ((.Values | type) != "array") then "10|104db Values must be an array"
      else
        .Records_Type as $rts |
        .Fields as $flds |
        ([
          range(0; (.Values | length)) as $ri |
          .Values[$ri] as $row |
          if ($row | type) != "array" then "10|Row not array"
          elif ($row | length) != ($flds | length) then "9|Row length mismatch at row " + ($ri | tostring)
          elif (($row[0] | type) != "string" or (($row[0] | IN($rts[])) | not)) then "6|Undeclared Record_Type_Parent at row " + ($ri | tostring)
          else
            ([
              range(0; ($flds | length)) as $ci |
              if ($row[$ci] | matches_type($flds[$ci].type)) | not then "8|Type mismatch at row " + ($ri | tostring) + " col " + ($ci | tostring) else empty end
            ] | .[0] // "")
          end
        ] | .[0] // "") as $err |
        if $err != null and $err != "" then $err else "OK" end
      end
    ')"
    if [[ "$result" == "OK" ]]; then
        return 0
    fi
    local code="${result%%|*}"
    local msg="${result#*|}"
    echo "[$code] $msg" >&2
    return "${code:-1}"
}

validate_104db_file() {
    local file_path="$1"
    if [[ ! -f "$file_path" ]]; then
        echo "[$E_FILE_NOT_FOUND] File not found: $file_path" >&2
        return "${E_FILE_NOT_FOUND:-1}"
    fi
    validate_104db_string "$(cat "$file_path")" 1
}
