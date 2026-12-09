# @bejson:mod id=sf_core deps=bejson_core,bejson_errors,sf_validator
# Library:        lib_bejson_Core_sf_core.sh
# Family:         Core
# Description:    Single-File Multi-Entity (BEJSON 104SF / 105SF) core engine for Bash + jq.
# Format_Scope:   104SF | 105SF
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
    elif [[ "$ver" == "104SF" ]]; then
        jq --arg e "$entity" --argjson r "$row_json" \
            '.["Values_" + $e] += [$r]' "$file_path" > "$tmp" || { rm -f "$tmp"; return "$E_CORE_WRITE_FAILED"; }
        local vrc=0
        validate_sf_file "$tmp" || vrc=$?
        if [[ "$vrc" -ne 0 ]]; then
            rm -f "$tmp"
            return "$vrc"
        fi
        mv "$tmp" "$file_path"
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

# sf_core_upgrade_104db_to_105sf <src_file> <dest_file>
sf_core_upgrade_104db_to_105sf() {
    local src="$1"
    local dest="$2"
    local ver
    ver="$(jq -r '.Format_Version' "$src")"
    if [[ "$ver" != "104db" && "$ver" != "105db" && "$ver" != "104SF" ]]; then
        echo "[$E_FORMAT_UNSUPPORTED] Unsupported upgrade source: $ver" >&2
        return "$E_FORMAT_UNSUPPORTED"
    fi
    local dest_dir
    dest_dir="$(dirname "$dest")"
    mkdir -p "$dest_dir"
    local tmp
    tmp="$(mktemp "${dest}.XXXXXX.tmp")"
    if ! command -v python3 >/dev/null 2>&1; then
        echo "[$E_CORE_INVALID_OPERATION] python3 is required for sf_core_upgrade_104db_to_105sf" >&2
        return "$E_CORE_INVALID_OPERATION"
    fi
    if [[ "$ver" == "104SF" ]]; then
        if ! validate_sf_file "$src"; then
            rm -f "$tmp"
            return "$E_UPGRADE_VALIDATION_FAILED"
        fi
    else
        if declare -F validate_legacy_db_file >/dev/null 2>&1; then
            if ! validate_legacy_db_file "$src"; then
                rm -f "$tmp"
                return "$E_UPGRADE_VALIDATION_FAILED"
            fi
        fi
    fi
    if command -v python3 >/dev/null 2>&1; then
        python3 - "$src" "$tmp" << 'PYEOF'
import json, sys, uuid
doc = json.load(open(sys.argv[1], encoding="utf-8"))
ver = doc["Format_Version"]
if ver == "104SF":
    out = {"Format": "BEJSON", "Format_Version": "105SF", "Format_Creator": "Elton Boehnen", "Records_Type": doc["Records_Type"]}
    for e in doc["Records_Type"]:
        out[f"Fields_{e}"] = [{**f, "field_uuid": str(uuid.uuid4())} for f in doc[f"Fields_{e}"]]
        out[f"Values_{e}"] = [[str(uuid.uuid4())] + r for r in doc[f"Values_{e}"]]
else:
    is105 = ver == "105db"
    plan = {e: [] for e in doc["Records_Type"]}
    for idx, f in enumerate(doc["Fields"]):
        if idx == 0 and f.get("name") == "Record_Type_Parent":
            continue
        owner = f.get("Record_Type_Parent")
        if isinstance(owner, str) and owner in plan:
            nf = {k: v for k, v in f.items() if k != "Record_Type_Parent"}
            if not is105 or not nf.get("field_uuid"):
                nf["field_uuid"] = str(uuid.uuid4())
            plan[owner].append((idx + 1 if is105 else idx, nf))
    out = {"Format": "BEJSON", "Format_Version": "105SF", "Format_Creator": "Elton Boehnen", "Records_Type": doc["Records_Type"]}
    for e in doc["Records_Type"]:
        out[f"Fields_{e}"] = [nf for _, nf in plan[e]]
        out[f"Values_{e}"] = []
    for row in doc["Values"]:
        e = row[0]
        ru = row[1] if is105 else str(uuid.uuid4())
        out[f"Values_{e}"].append([ru] + [row[c] for c, _ in plan[e]])
with open(sys.argv[2], "w", encoding="utf-8") as fh:
    json.dump(out, fh, indent=2)
    fh.write("\n")
PYEOF
    fi
    if ! validate_sf_file "$tmp"; then
        rm -f "$tmp"
        return "$E_UPGRADE_VALIDATION_FAILED"
    fi
    mv "$tmp" "$dest"
}
