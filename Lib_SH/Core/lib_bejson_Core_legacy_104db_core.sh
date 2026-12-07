# @bejson:mod id=legacy_104db_core deps=bejson_core,bejson_errors,legacy_104db_validator
# Library:        lib_bejson_Core_legacy_104db_core.sh
# Family:         Core
# Description:    Isolated Core helper for BEJSON 104db / 105db (prepped for deprecation in favor of 105SF).
# Format_Scope:   104db | 105db (isolated; deprecation-ready)
# Version:        1.0.0
# Release_Version: 310
# Date:           2026-12-06
# Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
# RELATIONAL_ID:  f52b9d31-6e4a-4c82-bf35-2d9a5c7e1f32

[[ -n "${_LIB_BEJSON_CORE_LEGACY_104DB_CORE_LOADED:-}" ]] && return 0
readonly _LIB_BEJSON_CORE_LEGACY_104DB_CORE_LOADED=1

_LEG_DB_CORE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib_bejson_Core_bejson_errors.sh
source "$_LEG_DB_CORE_DIR/lib_bejson_Core_bejson_errors.sh"
# shellcheck source=lib_bejson_Core_legacy_104db_validator.sh
source "$_LEG_DB_CORE_DIR/lib_bejson_Core_legacy_104db_validator.sh"

# legacy_db_get_records <file> <entity>
legacy_db_get_records() {
    local file_path="$1"
    local entity="$2"
    jq --arg e "$entity" '
      (.Format_Version == "105db") as $is105 |
      .Fields as $flds |
      .Values | map(select(.[0] == $e)) | map(
        . as $row |
        (if $is105 then {"record_uuid": $row[1]} else {} end) +
        (reduce range(1; ($flds | length)) as $i ({};
          if ($flds[$i].Record_Type_Parent == $e) then
            .[$flds[$i].name] = $row[(if $is105 then $i + 1 else $i end)]
          else . end
        ))
      )
    ' "$file_path"
}
