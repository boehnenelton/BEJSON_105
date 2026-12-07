# @bejson:mod id=sf_validator deps=bejson_errors
# Library:        lib_bejson_Core_sf_validator.sh
# Family:         Core
# Description:    Single-File Multi-Entity (BEJSON 104SF / 105SF) validator for Bash + jq.
# Format_Scope:   104SF | 105SF
# Version:        1.1.0
# Release_Version: 310
# Date:           2026-12-06
# Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
# RELATIONAL_ID:  c3bdb525-1000-4c29-9c44-d912ac8d8a2c

[[ -n "${_LIB_BEJSON_CORE_SF_VALIDATOR_LOADED:-}" ]] && return 0
readonly _LIB_BEJSON_CORE_SF_VALIDATOR_LOADED=1

_SF_VAL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib_bejson_Core_bejson_errors.sh
source "$_SF_VAL_DIR/lib_bejson_Core_bejson_errors.sh"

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
      elif (.Format_Version != "104SF" and .Format_Version != "105SF") then "4|Unsupported Format_Version"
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
            elif (($is105 | not) and ($flds | map(select((.field_uuid // null) != null)) | length) > 0) then "6|104SF forbids field_uuid in " + $e
            elif (($is105 | not) and ($flds | map(select(((.fk_target_entity // null) != null) or ((.fk_on_delete // null) != null))) | length) > 0) then "47|104SF forbids FK metadata in " + $e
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
