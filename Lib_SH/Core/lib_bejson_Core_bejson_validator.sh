# @bejson:mod id=bejson_validator deps=bejson_errors
# Module Purpose: Structural integrity checker for positional values and mandatory keys.
# Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
# Library:        lib_bejson_Core_bejson_validator.sh
# Family:         Core
# Description:    Structural integrity checker for positional values and mandatory keys.
# Version:        2.5.1
# Date:           2026-10-27
# Author:         Elton Boehnen
# Contact:        boehnenelton2024@gmail.com | boehnenelton2024.pages.dev | github.com/boehnenelton
# Format_Creator: Elton Boehnen
# RELATIONAL_ID:  b746a6bf-d2bc-4bd5-a0b1-74d9c8256f56
# Release_Version: 350
#
# Changelog:
#   2.5.0 - 2026-10-27: version rules now apply to 104/104a/104db too (single jq pass shared with 105-series):
#           custom-header rule, Records_Type count, 104a primitives-only, 104db Record_Type_Parent rules,
#           per-cell value types. Function renamed __bejson_validator_check_version_rules.
#   2.4.0 - 2026-10-27: 105-series parity with 104 (port of PY validator 3.4.0).
#           105/105a/105db files now ALSO get: custom-header rule (105/105db forbid),
#           Records_Type count (105/105a exactly 1, 105db 2+), 105a primitives-only,
#           105db Record_Type_Parent rules (first field, per-field owner, row
#           discriminator in Records_Type at col 0), field_uuid present+unique,
#           record_uuid present+unique at the right column, Fail-on-Switch, and
#           per-cell value types (offset-aware). The first failure's detail is left in
#           BEJSON_VALIDATOR_LAST_ERROR. 104/104a/104db behaviour is UNCHANGED (SH has
#           never run Records_Type/value-type checks on 104-series; not added here).
#           Not ported: UUIDv4-format advisory warnings (no warning channel in SH).
#   2.3.0 - 2026-10-03: field-type check added (parity with PY/JS/TS). SH had NO
#           type validation, so Fields[].type values such as "any" were accepted.
#           Types are a closed set: string, integer, number, boolean, array,
#           object. Anything else -> E_INVALID_FIELDS.
#   2.2.0 - BUG FIX (2026-10-03): record-length check was 105-blind. It required
#           every row to have exactly len(Fields) cells, but every 105-series row
#           carries one extra record_uuid cell (col 0 for 105/105a, col 1 for 105db
#           after the discriminator, which is Fields[0]) so EVERY populated
#           105-series file failed with
#           E_RECORD_LENGTH_MISMATCH -- which also made
#           mfdb_validator_validate_database fail on any 105 MFDB. Expected row
#           length is now len(Fields) + 1 for 105-series. 104/104a/104db
#           behaviour is unchanged (offset 0). NOTE: SH still does not validate
#           105-specific integrity (field_uuid / record_uuid uniqueness); PY and
#           TS do. Tracked as follow-up.
#   2.1.0 - Step 2 (1.32 finalization): removed local re-declarations of legacy
#           E_VAL_* aliases and migrated all 5 return sites to primary unified
#           codes (E_INVALID_JSON, E_MISSING_MANDATORY_KEY, E_INVALID_FORMAT,
#           E_INVALID_FORMAT_CREATOR, E_RECORD_LENGTH_MISMATCH). Aliases no
#           longer exist in lib_bejson_Core_bejson_errors.sh.

set -o pipefail

# Source the error registry (assumes same directory)
_VAL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [[ -f "$_VAL_DIR/lib_bejson_Core_bejson_errors.sh" ]]; then
    # shellcheck source=./lib_bejson_Core_bejson_errors.sh
    source "$_VAL_DIR/lib_bejson_Core_bejson_errors.sh"
fi

#-------------------------------------------------------------------------------
# CORE VALIDATION
#-------------------------------------------------------------------------------

bejson_validator_check_dependencies() {
    if ! command -v jq >/dev/null 2>&1; then
        echo "ERROR: jq is required for BEJSON validation" >&2
        return 1
    fi
    local jq_ver
    jq_ver=$(jq --version | sed 's/jq-//')
    local jq_major jq_minor
    jq_major="${jq_ver%%.*}"
    jq_minor="${jq_ver#*.}"; jq_minor="${jq_minor%%.*}"
    if [[ "$jq_major" -lt 1 ]] || { [[ "$jq_major" -eq 1 ]] && [[ "$jq_minor" -lt 6 ]]; }; then
        echo "ERROR: jq >= 1.6 is required. Found: $jq_ver" >&2
        return 1
    fi
    return 0
}

bejson_validator_validate_file() {
    local file_path="$1"
    if [[ ! -f "$file_path" ]]; then
        echo "ERROR: File not found: $file_path" >&2
        return 1
    fi

    # 1. Basic JSON check
    if ! jq . "$file_path" >/dev/null 2>&1; then
        return $E_INVALID_JSON
    fi

    # 1b. Dispatch 104SF / 105SF to SF validator
    local _sf_ver
    _sf_ver="$(jq -r '.Format_Version // ""' "$file_path" 2>/dev/null || true)"
    if [[ "$_sf_ver" == "105SF" ]]; then
        validate_sf_file "$file_path"
        return $?
    fi

    # 2. Mandatory Keys — exact presence check via jq (FIX SH1)
    #    Using =~ on a joined key string caused substring collisions:
    #    "Format" matched inside "Format_Creator", making missing bare "Format" go undetected.
    for k in Format Format_Version Format_Creator Records_Type Fields Values; do
        if ! jq -e --arg key "$k" 'has($key)' "$file_path" >/dev/null 2>&1; then
            return $E_MISSING_MANDATORY_KEY
        fi
    done

    # 3. Format & Creator check
    local fmt creator
    fmt=$(jq -r '.Format' "$file_path")
    creator=$(jq -r '.Format_Creator' "$file_path")
    [[ "$fmt"     != "BEJSON"        ]] && return $E_INVALID_FORMAT
    [[ "$creator" != "Elton Boehnen" ]] && return $E_INVALID_FORMAT_CREATOR

    # 3a. Values must be an array of arrays
    if ! jq -e '(.Values | type) == "array" and all(.Values[]; type == "array")' "$file_path" >/dev/null 2>&1; then
        return $E_INVALID_VALUES
    fi

    # 3b. Field type check (closed set; "any" is NOT valid)
    local bad_types
    bad_types=$(jq -r '[.Fields[] | .type | select(IN("string","integer","number","boolean","array","object") | not)] | length' "$file_path")
    if [[ "$bad_types" -gt 0 ]]; then
        return $E_INVALID_FIELDS
    fi

    # 4. Records Length check
    local field_count bad_records
    field_count=$(jq '.Fields | length' "$file_path")
    local row_offset
    row_offset=$(jq -r '.Format_Version | if . == "105" or . == "105a" then 1 else 0 end' "$file_path")
    bad_records=$(jq --argjson fc "$field_count" --argjson off "$row_offset" '.Values | map(select(length != ($fc + $off))) | length' "$file_path")
    if [[ "$bad_records" -gt 0 ]]; then
        return $E_RECORD_LENGTH_MISMATCH
    fi

    # 4b. The '_' prefix is reserved for in-memory caches; a file never carries one
    if jq -e 'keys | map(select(startswith("_"))) | length > 0' "$file_path" >/dev/null 2>&1; then
        return $E_RESERVED_KEY_COLLISION
    fi

    # 5. Field names must be unique
    if ! jq -e '(.Fields | map(.name)) as $n | ($n | length) == ($n | unique | length)' "$file_path" >/dev/null 2>&1; then
        return $E_INVALID_FIELDS
    fi

    # 6. Version-specific rules (104 and 105 series; see 2.5.0)
    local vr_rc
    __bejson_validator_check_version_rules "$file_path"
    vr_rc=$?
    [[ $vr_rc -ne 0 ]] && return $vr_rc

    return 0
}

# __bejson_validator_check_version_rules <file>
# Version-specific rules for 104/104a/104db and 105/105a/105db (Records_Type count, custom headers, 104a primitives,
# 104db Record_Type_Parent rules, 105 uuids, row length/types with offsets). Sets BEJSON_VALIDATOR_LAST_ERROR on failure.
__bejson_validator_check_version_rules() {
    local file_path="$1" out code detail
    BEJSON_VALIDATOR_LAST_ERROR=""
    out=$(jq -r '
      def is_uuid4: (type == "string") and test("^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$");
      def is_entity_name: (type == "string") and test("^[A-Za-z][A-Za-z0-9_]*$");
      def is_pascal_header: (type == "string") and test("^[A-Z][A-Za-z0-9]*(?:_[A-Z0-9][A-Za-z0-9]*)*$");
      def tok($t; $x):
        if $x == null then true
        elif $t == "string"  then ($x|type) == "string"
        elif $t == "integer" then (($x|type) == "number") and ($x == ($x|floor))
        elif $t == "number"  then ($x|type) == "number"
        elif $t == "boolean" then ($x|type) == "boolean"
        elif $t == "array"   then ($x|type) == "array"
        elif $t == "object"  then ($x|type) == "object"
        else true end;
      . as $d | .Format_Version as $v
      | if ($v | IN("104","104a","105","105a") | not) then "E_INVALID_VERSION\tUnsupported Format_Version: " + ($v|tostring)
        else
          ($d.Fields) as $F | ($d.Records_Type) as $rt
          | (if ($v | startswith("105")) then 1 else 0 end) as $off
          | 0 as $uc
          | def col($i): $i + $off;
          if ($v == "104" or $v == "105") and ([$d | keys[] | select(IN("Format","Format_Version","Format_Creator","Records_Type","Fields","Values","Parent_Hierarchy") | not)] | length > 0) then
            "E_RESERVED_KEY_COLLISION\tcustom header forbidden in " + $v
          elif ($v == "104a" or $v == "105a") and ([$d | keys[] | select(IN("Format","Format_Version","Format_Creator","Records_Type","Fields","Values","Parent_Hierarchy") | not) | select(is_pascal_header | not)] | length > 0) then
            "E_INVALID_FORMAT\tcustom header in " + $v + " must be PascalCase"
          elif ($rt | type) != "array" then "E_INVALID_RECORDS_TYPE\tRecords_Type must be a list"
          elif ($rt | length) != 1 then "E_INVALID_RECORDS_TYPE\t" + $v + " must have exactly 1 record type, found " + ($rt|length|tostring)
          elif ([$rt[] | select((is_entity_name or ($v == "105a" and $d.Schema_Name == "Chunked-105a" and . == "105_Chunk")) | not)] | length > 0) then "E_INVALID_RECORDS_TYPE\tRecords_Type entries must match ^[A-Za-z][A-Za-z0-9_]*$"
          elif ([$F[] | .name | select((type != "string") or (. == "") or startswith("_") or (. == "record_uuid"))] | length > 0) then "E_RESERVED_KEY_COLLISION\tReserved field name collision"
          elif ($v == "104a" or $v == "105a") and ([$F[] | select(.type | IN("array","object"))] | length > 0) then "E_INVALID_FIELDS\t" + $v + " forbids complex types"
          elif ($v|startswith("105")) and (($F | length) == 0 or ([$F[] | select(has("field_uuid") | not)] | length > 0)) then "E_INVALID_FIELDS\tFormat_Version claims 105-series but Fields lack field_uuid (Fail-on-Switch)"
          elif ($v|startswith("105")) and ([$F[] | .field_uuid | select(is_uuid4 | not)] | length > 0) then "E_INVALID_FIELDS\tfield_uuid must be a valid UUIDv4 string"
          elif ($v|startswith("105")) and (([$F[] | .field_uuid] | length) != ([$F[] | .field_uuid] | unique | length)) then "E_INVALID_FIELDS\tduplicate field_uuid"
          elif ($v|startswith("105")) and ([$d.Values[] | .[$uc]] | map(select(is_uuid4 | not)) | length > 0) then "E_INVALID_VALUES\trow missing valid UUIDv4 record_uuid at col " + ($uc|tostring)
          elif ($v|startswith("105")) and (([$d.Values[] | .[$uc]] | length) != ([$d.Values[] | .[$uc]] | unique | length)) then "E_INVALID_VALUES\tduplicate record_uuid"
          elif ([ $d.Values | to_entries[] | .key as $r | .value as $row | ($F | to_entries[]) | select(tok(.value.type; $row[col(.key)]) | not) ] | length > 0) then
            ([ $d.Values | to_entries[] | .key as $r | .value as $row | ($F | to_entries[]) | select(tok(.value.type; $row[col(.key)]) | not) | "row \($r), col \(col(.key)) (\(.value.name)): expected \(.value.type)" ] | .[0]) as $m
            | "E_TYPE_MISMATCH\tType mismatch at " + $m
          else "" end
        end' "$file_path" 2>/dev/null)
    [[ -z "$out" ]] && return 0
    code="${out%%$'\t'*}"; detail="${out#*$'\t'}"
    BEJSON_VALIDATOR_LAST_ERROR="$detail"
    echo "$detail" >&2
    case "$code" in
        E_INVALID_VERSION)             return $E_INVALID_VERSION ;;
        E_INVALID_FORMAT)              return $E_INVALID_FORMAT ;;
        E_RESERVED_KEY_COLLISION)      return $E_RESERVED_KEY_COLLISION ;;
        E_INVALID_RECORDS_TYPE)        return $E_INVALID_RECORDS_TYPE ;;
        E_INVALID_RECORD_TYPE_PARENT)  return $E_INVALID_RECORD_TYPE_PARENT ;;
        E_INVALID_FIELDS)              return $E_INVALID_FIELDS ;;
        E_INVALID_VALUES)              return $E_INVALID_VALUES ;;
        E_TYPE_MISMATCH)               return $E_TYPE_MISMATCH ;;
    esac
    return 1
}

# Export functions for subshell use
export -f __bejson_validator_check_version_rules
export -f bejson_validator_check_dependencies
export -f bejson_validator_validate_file

# =============================================================================
# CONVERGED 105SF SINGLE-FILE MULTI-ENTITY VALIDATOR (Official Core: 105/105a/105SF)
# =============================================================================
# Validates a 104SF or 105SF JSON file ($1). Persisted files forbid '_' runtime keys.
validate_sf_file() {
    local file_path="$1"
    if [[ ! -f "$file_path" ]]; then
        echo "[$E_FILE_NOT_FOUND] File not found: $file_path" >&2
        return "$E_FILE_NOT_FOUND"
    fi
    validate_sf_string "$(cat "$file_path")" 1
}

# validate_sf_string <json_payload> [persisted=1]
validate_sf_string() {
    local payload="$1"
    local persisted="${2:-1}"
    if ! printf '%s' "$payload" | jq -e 'type == "object"' >/dev/null 2>&1; then
        echo "[$E_INVALID_JSON] Root document must be a JSON object." >&2
        return "$E_INVALID_JSON"
    fi

    local result
    result="$(printf '%s' "$payload" | jq -r --argjson persisted "$persisted" '
      def is_uuid4: (type == "string") and (ascii_downcase | test("^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"));
      def matches_type($t):
        if . == null then true
        elif $t == "string" then (type == "string")
        elif $t == "boolean" then (type == "boolean")
        elif $t == "integer" then (type == "number" and (. == floor))
        elif $t == "number" then (type == "number")
        elif $t == "array" then (type == "array")
        elif $t == "object" then (type == "object")
        else false end;

      . as $doc |
      if .Format != "BEJSON" then "3|Format must equal BEJSON"
      elif .Format_Creator != "Elton Boehnen" then "16|Format_Creator must equal Elton Boehnen"
      elif (.Format_Version != "105SF") then "4|Unsupported Format_Version (expected 105SF)"
      elif ((.Records_Type | type) != "array" or (.Records_Type | length) < 2) then "5|Records_Type must list 2+ entities"
      elif ((.Records_Type | map(select((type != "string") or (test("^[A-Za-z][A-Za-z0-9_]*$") | not))) | length) > 0) then "87|Invalid entity identifier in Records_Type"
      elif ((.Records_Type | unique | length) != (.Records_Type | length)) then "87|Duplicate entity in Records_Type"
      else
        (.Format_Version == "105SF") as $is105 |
        (if $is105 then 1 else 0 end) as $off |
        (["Format","Format_Version","Format_Creator","Records_Type"] + (.Records_Type | map("Fields_" + ., "Values_" + .)) | sort) as $expected |
        (if $persisted == 1 then (keys | sort)
         else (keys | map(select(. | IN("_bejson_field_map","_bejson_field_map_fp","_bejson_txn_active","_bejson_txn_dirty") | not)) | sort)
         end) as $actual |
        if $expected != $actual then "86|Top-level keys do not match exact 4+2N SF contract"
        else
          ([
            .Records_Type[] as $e |
            ($doc["Fields_" + $e]) as $flds |
            ($doc["Values_" + $e]) as $vals |
            if ($flds | type) != "array" or ($flds | length) == 0 then "6|Fields_" + $e + " empty"
            elif ($flds | map(select(type != "object")) | length) > 0 then "6|Non-object field entry in " + $e
            elif ($vals | type) != "array" then "7|Values_" + $e + " not array"
            elif ($flds | map(select((.name | type) != "string" or (.name == "") or (.name | startswith("_")))) | length) > 0 then "10|Invalid or reserved _ field name in " + $e
            elif ($is105 and ($flds | map(select(.name == "record_uuid")) | length) > 0) then "10|Explicit record_uuid field forbidden in 105SF " + $e
            elif ($flds | map(.name) | unique | length) != ($flds | length) then (if $is105 then "84" else "6" end) + "|Duplicate field in " + $e
            elif ($flds | map(select((.type | IN("string","integer","number","boolean","array","object")) | not)) | length) > 0 then "6|Invalid field type in " + $e

            elif ($is105 and ($flds | map(select((.field_uuid | is_uuid4) | not)) | length) > 0) then "80|Invalid field_uuid in " + $e
            elif ($vals | map(select((type != "array") or (length != (($flds | length) + $off)))) | length) > 0 then "9|Row length mismatch in " + $e
            elif ($is105 and ($vals | map(select((.[0] | is_uuid4) | not)) | length) > 0) then "82|Invalid record_uuid in " + $e
            else
              ([
                range(0; ($vals | length)) as $ri |
                range(0; ($flds | length)) as $fi |
                ($vals[$ri][$fi + $off]) as $cell |
                ($flds[$fi].type) as $ft |
                if ($cell | matches_type($ft)) | not then "8|Type mismatch in " + $e else empty end
              ] | .[0] // "")
            end
          ] | .[0] // "") as $ent_err |
          if $ent_err != null and $ent_err != "" then $ent_err
          elif $is105 then
            ([.Records_Type[] as $e | $doc["Fields_" + $e][].field_uuid]) as $all_fu |
            ([.Records_Type[] as $e | $doc["Values_" + $e][][0]]) as $all_ru |
            if ($all_fu | unique | length) != ($all_fu | length) then "85|Duplicate document-wide field_uuid"
            elif ($all_ru | unique | length) != ($all_ru | length) then "88|Duplicate document-wide record_uuid"
            else
              ([
                .Records_Type[] as $e |
                ($doc["Fields_" + $e]) as $flds |
                ($doc["Values_" + $e]) as $vals |
                range(0; ($flds | length)) as $fi |
                ($flds[$fi]) as $f |
                if ($f.fk_target_entity // null) != null then
                  if ($f.fk_target_entity | IN($doc.Records_Type[])) | not then "43|Unknown fk_target_entity " + $f.fk_target_entity
                  elif $f.type != "string" then "47|FK field must have type string"
                  elif ($f.fk_on_delete | IN("restrict","cascade","null")) | not then "47|Invalid fk_on_delete"
                  else
                    ([$doc["Values_" + $f.fk_target_entity][][0]]) as $target_uuids |
                    ([$vals[] | .[$fi + 1] | select(. != null) | select(IN($target_uuids[]) | not)] | .[0] // "") as $bad |
                    if $bad != null and $bad != "" then "39|Dangling FK " + $bad else empty end
                  end
                elif ($f.fk_on_delete // null) != null then
                  "47|fk_on_delete declared without fk_target_entity"
                else empty end
              ] | .[0] // "") as $fk_err |
              if $fk_err != null and $fk_err != "" then $fk_err else "OK" end
            end
          else "OK" end
        end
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
