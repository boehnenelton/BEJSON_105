# @bejson:mod id=legacy_104db_validator deps=bejson_errors,bejson_validator
# Library:        lib_bejson_Core_legacy_104db_validator.sh
# Family:         Core
# Description:    Isolated validator for BEJSON 104db / 105db (prepped for deprecation in favor of 105SF).
# Format_Scope:   104db | 105db (isolated; deprecation-ready)
# Version:        1.0.0
# Release_Version: 310
# Date:           2026-12-06
# Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
# RELATIONAL_ID:  e41a8c20-5d3f-4b71-ae24-1c8f4b6d0e21

[[ -n "${_LIB_BEJSON_CORE_LEGACY_104DB_VALIDATOR_LOADED:-}" ]] && return 0
readonly _LIB_BEJSON_CORE_LEGACY_104DB_VALIDATOR_LOADED=1

_LEG_DB_VAL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib_bejson_Core_bejson_errors.sh
source "$_LEG_DB_VAL_DIR/lib_bejson_Core_bejson_errors.sh"

validate_legacy_db_file() {
    local file_path="$1"
    if [[ ! -f "$file_path" ]]; then
        echo "[$E_FILE_NOT_FOUND] File not found: $file_path" >&2
        return "$E_FILE_NOT_FOUND"
    fi
    local res
    res="$(jq -r '
      if .Format != "BEJSON" then "3|Invalid Format"
      elif .Format_Creator != "Elton Boehnen" then "16|Invalid Format_Creator"
      elif (.Format_Version != "104db" and .Format_Version != "105db") then "4|Unsupported legacy DB version"
      elif ((.Records_Type | type) != "array" or (.Records_Type | length) < 2) then "5|Need 2+ Records_Type"
      elif ((.Fields | type) != "array" or (.Fields | length) == 0 or .Fields[0].name != "Record_Type_Parent") then "11|Fields[0] must be Record_Type_Parent"
      else
        ((.Fields | length) + (if .Format_Version == "105db" then 1 else 0 end)) as $exp |
        if ((.Values | map(select((type != "array") or (length != $exp))) | length) > 0) then "9|Row length mismatch"
        else "OK" end
      end
    ' "$file_path")"
    if [[ "$res" == "OK" ]]; then return 0; fi
    local code="${res%%|*}"
    echo "[$code] ${res#*|}" >&2
    return "${code:-1}"
}
