# @bejson:mod id=bejson_core deps=bejson_errors,bejson_validator
# Module Purpose: Low-level primitive operations for BEJSON document manipulation.
# Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
# Library:        lib_bejson_Core_bejson_core.sh
# Family:         Core
# Description:    Low-level primitive operations for BEJSON document manipulation.
# BEJSON:         BEJSON stands for BOEHNEN ELTON JSON. Authoritative definition;
#                 do not restate or reinterpret this acronym elsewhere.
#                 (Pronounced Bee-Jay-Son / Bay-nin Elton JSON)
# MFDB:           MFDB stands for Multi File Database. Authoritative definition;
#                 do not restate or reinterpret this acronym elsewhere.
# Version:        2.2.0
# Date:           2026-10-27
# Author:         Elton Boehnen
# Contact:        boehnenelton2024@gmail.com | boehnenelton2024.pages.dev | github.com/boehnenelton
# Format_Creator: Elton Boehnen
# RELATIONAL_ID:  fcff8a77-bfc1-4cfd-b6a7-820b38534eff
# Release_Version: 350
#
# Changelog:
#   2.2.0 - 2026-10-27: bejson_core_add_record REFUSES 105-series documents
#           (E_FORMAT_UNSUPPORTED=81, doc not echoed). It used to append a row with
#           no record_uuid slot. Port of PY core 3.6.0. SH has no add_record_105 /
#           write_cell / add_field (no 105 write API), so those checks are N/A.

#===============================================================================

#-------------------------------------------------------------------------------
# SAFETY & ERROR HANDLING
#-------------------------------------------------------------------------------

# NOTE: set -o nounset intentionally omitted — library files must not modify
# global shell options; doing so breaks host scripts that source this file. (SH3)
set -o pipefail

# Universal library release line (Policy 2026-08-14). Only this file --
# the Core BEJSON file -- defines RELEASE_VERSION as a real variable;
# all other library files declare it in the header comment only.
readonly RELEASE_VERSION=350

# Source the validator library and error registry (assumes same directory)
_CORE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [[ -f "$_CORE_DIR/lib_bejson_Core_bejson_errors.sh" ]]; then
    # shellcheck source=./lib_bejson_Core_bejson_errors.sh
    source "$_CORE_DIR/lib_bejson_Core_bejson_errors.sh"
fi

if [[ -f "$_CORE_DIR/lib_bejson_Core_bejson_validator.sh" ]]; then
    # shellcheck source=./lib_bejson_Core_bejson_validator.sh
    source "$_CORE_DIR/lib_bejson_Core_bejson_validator.sh"
fi

#-------------------------------------------------------------------------------
# ATOMIC FILE OPERATIONS
#-------------------------------------------------------------------------------

__bejson_core_atomic_backup() {
    local file_path="$1"
    [[ ! -f "$file_path" ]] && return 0
    local backup_path="${file_path}.backup.$(date +%Y%m%d_%H%M%S).$$"
    cp -p "$file_path" "$backup_path" 2>/dev/null || return $E_CORE_BACKUP_FAILED
    echo "$backup_path"
    return 0
}

__bejson_core_restore_backup() {
    local file_path="$1"
    local backup_path="$2"
    bejson_core_invalidate_field_map_file "$file_path"
    [[ -f "$backup_path" ]] && mv "$backup_path" "$file_path" 2>/dev/null
}

bejson_core_atomic_write() {
    local file_path="$1"
    local content="$2"
    local create_backup="${3:-true}"
    local backup_path=""

    if [[ "$create_backup" == "true" ]]; then
        backup_path=$(__bejson_core_atomic_backup "$file_path") || return $?
    fi

    local target_dir=$(dirname "$file_path")
    mkdir -p "$target_dir"
    local temp_file="${target_dir}/.bejson_$$.tmp"

    printf '%s' "$content" > "$temp_file" 2>/dev/null || {
        [[ -n "$backup_path" ]] && __bejson_core_restore_backup "$file_path" "$backup_path"
        return $E_CORE_WRITE_FAILED
    }

    # NOTE SH6: On Android exFAT SD card paths (/storage/<UUID>/...), sync(1) may be a
    # no-op or unavailable. The || true swallow is intentional — writes to SD have
    # weaker durability guarantees than internal storage on Android.
    sync "$temp_file" 2>/dev/null || true
    mv "$temp_file" "$file_path" 2>/dev/null || {
        cp -p "$temp_file" "$file_path" 2>/dev/null && rm -f "$temp_file" || {
            [[ -n "$backup_path" ]] && __bejson_core_restore_backup "$file_path" "$backup_path"
            return $E_CORE_WRITE_FAILED
        }
    }
    sync "$(dirname "$file_path")" 2>/dev/null || true
    bejson_core_invalidate_field_map_file "$file_path"   # content changed: drop the cached map
    return 0
}

#-------------------------------------------------------------------------------
# MUTEX LOCKING (Policy Sec. 47)
#-------------------------------------------------------------------------------

resilient_lock_acquire() {
    local target="$1"
    local lock_dir="${target}.lockdir"
    local meta="${lock_dir}/lock_meta.json"
    local reclaim_guard="${lock_dir}.reclaim"
    local timeout="${2:-10}"
    local start
    start=$(date +%s)

    while true; do
        if mkdir "$lock_dir" 2>/dev/null; then
            # Lock acquired — write PID + unique token atomically
            local token="$$-${RANDOM}-$(date +%s%N 2>/dev/null || date +%s)"
            local tmp_meta="${meta}.tmp.$$"
            printf '{"pid": %d, "timestamp": %d, "token": "%s"}\n' "$$" "$(date +%s)" "$token" > "$tmp_meta"
            mv -f "$tmp_meta" "$meta" 2>/dev/null || true
            return 0
        fi

        # Check for dead-process orphan under atomic reclaim guard
        if [[ -f "$meta" ]]; then
            local obs_pid obs_tok
            obs_pid=$(jq -r '.pid // empty' "$meta" 2>/dev/null)
            obs_tok=$(jq -r '.token // empty' "$meta" 2>/dev/null)
            if [[ -n "$obs_pid" ]] && ! kill -0 "$obs_pid" 2>/dev/null; then
                if mkdir "$reclaim_guard" 2>/dev/null; then
                    local cur_pid cur_tok
                    cur_pid=$(jq -r '.pid // empty' "$meta" 2>/dev/null)
                    cur_tok=$(jq -r '.token // empty' "$meta" 2>/dev/null)
                    if [[ "$cur_pid" == "$obs_pid" && "$cur_tok" == "$obs_tok" ]] && ! kill -0 "$cur_pid" 2>/dev/null; then
                        local tomb="${lock_dir}.stale-$$-${RANDOM}"
                        if mv "$lock_dir" "$tomb" 2>/dev/null; then
                            rm -rf "$tomb" 2>/dev/null
                        fi
                    fi
                    rmdir "$reclaim_guard" 2>/dev/null || true
                    continue
                fi
            fi
        fi

        if [[ $(($(date +%s) - start)) -ge $timeout ]]; then
            return 53  # E_MFDB_CORE_LOCK_FAILED
        fi
        sleep 0.1
    done
}

resilient_lock_release() {
    local target="$1"
    local lock_dir="${target}.lockdir"
    local meta="${lock_dir}/lock_meta.json"
    if [[ -d "$lock_dir" ]]; then
        if [[ -f "$meta" ]]; then
            local owner_pid
            owner_pid=$(jq -r '.pid // empty' "$meta" 2>/dev/null)
            if [[ -n "$owner_pid" && "$owner_pid" != "$$" ]]; then
                return 0
            fi
        fi
        local tomb="${lock_dir}.rel-$$-${RANDOM}"
        if mv "$lock_dir" "$tomb" 2>/dev/null; then
            rm -rf "$tomb" 2>/dev/null
        fi
    fi
    return 0
}

bejson_core_load_file() {
    local file_path="$1"
    if [[ ! -f "$file_path" ]]; then
        return $E_CORE_FIELD_NOT_FOUND
    fi
    cat "$file_path"
}

#-------------------------------------------------------------------------------
# FIELD & RECORD OPERATIONS
#-------------------------------------------------------------------------------

#-------------------------------------------------------------------------------
# FIELD MAP CACHE -- SELF-MAINTAINING (v2.1.0, parity with PY 3.4.0/3.5.0,
# JS 2.1.0, TS field_map 2.4.0). Callers never build or refresh anything:
# bejson_core_get_field_index / _get_field_map / _get_field_index_file build
# the map on first touch and every later lookup is a cache hit (zero jq).
#
# Bash can't hold state across $(...) subshells, so the cache is FILE-backed
# under a per-shell directory (keyed by the top-level shell's $$, shared by
# every subshell). Never stale by construction:
#   * doc-string lookups are content-addressed (key = digest of the whole
#     doc), so any change to the doc is simply a different key;
#   * file lookups are validated with [[ file -nt cache ]] (builtin, no fork)
#     and the cache entry is dropped on atomic_write / backup restore.
# 105-series row positions (105/105a idx+1; 105db RTP=0, idx>=1 -> idx+1) are included: column 3 of an
# entry is the ROW position, so row[map[name]] is right on every version.
# Entry format (one field per line): name<TAB>fields_idx<TAB>row_idx<TAB>field_uuid
#-------------------------------------------------------------------------------

__BEJSON_FM_DIR=""

__bejson_fm_dir() {
    if [[ -z "$__BEJSON_FM_DIR" ]]; then
        local base="${BEJSON_FM_CACHE_BASE:-${TMPDIR:-/tmp}}"
        local d
        # Reap cache dirs left by shells that are gone (done once per process).
        for d in "$base"/bejson_fm_cache.*; do
            [[ -d "$d" ]] || continue
            kill -0 "${d##*.}" 2>/dev/null || rm -rf "$d" 2>/dev/null
        done
        __BEJSON_FM_DIR="$base/bejson_fm_cache.$$"
        mkdir -p "$__BEJSON_FM_DIR" 2>/dev/null && chmod 700 "$__BEJSON_FM_DIR" 2>/dev/null
    fi
    [[ -d "$__BEJSON_FM_DIR" ]] || { __BEJSON_FM_DIR=""; return 1; }
    return 0
}

# Prints a hex digest of stdin (md5sum, else cksum -- keys only, not security).
__bejson_fm_digest() {
    if command -v md5sum >/dev/null 2>&1; then md5sum | cut -d' ' -f1
    else cksum | tr ' ' '_'; fi
}

# __bejson_fm_build <cache_file> <doc_json|-> [file_path]
# One jq call builds the whole map, written atomically (tmp + mv).
__bejson_fm_build() {
    local cf="$1" doc="$2" src="${3:-}" tmp="$1.$$.tmp"
    # Row column: 105/105a -> idx+1. 105db: Fields[0] IS Record_Type_Parent at
    # column 0 and only Fields[1:] shift by the inserted record_uuid -> idx+1 for
    # idx>=1 (a flat +2 would mis-address every data field by one column).
    local prog='(.Format_Version // "") as $v
        | (.Fields // []) | to_entries[]
        | (if ($v == "105" or $v == "105a") then .key + 1 else .key end) as $r
        | [.value.name, .key, $r, (.value.field_uuid // "")] | @tsv'
    {
        printf '#bejson_fm_v1\n'
        if [[ -n "$src" ]]; then jq -r "$prog" "$src"
        else printf '%s' "$doc" | jq -r "$prog"; fi
    } > "$tmp" 2>/dev/null || { rm -f "$tmp" 2>/dev/null; return 1; }
    mv -f "$tmp" "$cf" 2>/dev/null
}

# __bejson_fm_lookup <cache_file> <name> <col: fields|row>  -> prints index or -1
__bejson_fm_lookup() {
    local cf="$1" want="$2" col="${3:-fields}" nm fi ri uu
    while IFS=$'\t' read -r nm fi ri uu; do
        [[ "$nm" == "#bejson_fm_v1" ]] && continue
        if [[ "$nm" == "$want" ]]; then
            if [[ "$col" == "row" ]]; then printf '%s\n' "$ri"; else printf '%s\n' "$fi"; fi
            return 0
        fi
    done < "$cf"
    printf '%s\n' "-1"
}

# Sets __BEJSON_FM_FILE to the (built-on-demand) cache entry for a doc string.
__bejson_fm_entry_for_doc() {
    local doc="$1" key
    __BEJSON_FM_FILE=""
    __bejson_fm_dir || return 1
    key=$(printf '%s' "$doc" | __bejson_fm_digest)
    __BEJSON_FM_FILE="$__BEJSON_FM_DIR/doc_$key"
    [[ -s "$__BEJSON_FM_FILE" ]] || __bejson_fm_build "$__BEJSON_FM_FILE" "$doc" || return 1
}

# Sets __BEJSON_FM_FILE to the (built-on-demand, mtime-validated) entry for a file.
__bejson_fm_entry_for_file() {
    local path="$1" key
    __BEJSON_FM_FILE=""
    [[ -f "$path" ]] || return 1
    __bejson_fm_dir || return 1
    key="${path//%/%25}"; key="${key//\//%2F}"
    (( ${#key} > 200 )) && key=$(printf '%s' "$path" | __bejson_fm_digest)
    __BEJSON_FM_FILE="$__BEJSON_FM_DIR/file_$key"
    if [[ ! -s "$__BEJSON_FM_FILE" || "$path" -nt "$__BEJSON_FM_FILE" ]]; then
        __bejson_fm_build "$__BEJSON_FM_FILE" "" "$path" || return 1
    fi
}

# Drops the cached map for one file (called after writes / backup restores).
bejson_core_invalidate_field_map_file() {
    local path="$1" key
    [[ -n "$__BEJSON_FM_DIR" ]] || return 0
    key="${path//%/%25}"; key="${key//\//%2F}"
    (( ${#key} > 200 )) && key=$(printf '%s' "$path" | __bejson_fm_digest)
    rm -f "$__BEJSON_FM_DIR/file_$key" 2>/dev/null
    return 0
}

# Drops every cached map for this shell (memory/disk control; never needed for correctness).
bejson_core_clear_field_map_cache() {
    [[ -n "$__BEJSON_FM_DIR" ]] && rm -rf "$__BEJSON_FM_DIR" 2>/dev/null
    __BEJSON_FM_DIR=""
    return 0
}

# bejson_core_get_field_index <doc_json> <field_name>  -> Fields index, or -1
bejson_core_get_field_index() {
    local doc="$1" field_name="$2"
    if __bejson_fm_entry_for_doc "$doc"; then
        __bejson_fm_lookup "$__BEJSON_FM_FILE" "$field_name" fields
    else   # cache dir unusable: fall back to the original single jq call
        echo "$doc" | jq --arg fn "$field_name" '.Fields | map(.name) | index($fn) // -1'
    fi
}

# bejson_core_get_field_index_file <path> <field_name> [fields|row] -> index, or -1
# File variant: on a cache hit this touches neither jq nor the file's contents.
bejson_core_get_field_index_file() {
    local path="$1" field_name="$2" col="${3:-fields}"
    if __bejson_fm_entry_for_file "$path"; then
        __bejson_fm_lookup "$__BEJSON_FM_FILE" "$field_name" "$col"
    else
        jq --arg fn "$field_name" '.Fields | map(.name) | index($fn) // -1' "$path"
    fi
}

# bejson_core_get_field_map <doc_json> -> "name<TAB>row_index" lines (105-aware ROW positions)
bejson_core_get_field_map() {
    local doc="$1" nm fi ri uu
    __bejson_fm_entry_for_doc "$doc" || return 1
    while IFS=$'\t' read -r nm fi ri uu; do
        [[ "$nm" == "#bejson_fm_v1" ]] && continue
        printf '%s\t%s\n' "$nm" "$ri"
    done < "$__BEJSON_FM_FILE"
}

bejson_core_get_record_count() {
    local doc="$1"
    echo "$doc" | jq '.Values | length'
}

bejson_core_add_record() {
    local doc="$1"
    local values_json="$2"
    case "$(echo "$doc" | jq -r '.Format_Version // empty')" in
        105|105a)
            echo "ERROR: bejson_core_add_record is 104-series only (a 105 row needs a record_uuid slot)" >&2
            return $E_FORMAT_UNSUPPORTED ;;
    esac
    echo "$doc" | jq --argjson row "$values_json" '.Values += [$row]'
}

# bejson_core_add_record_105 <doc_json> <values_json_array_without_uuid> [explicit_record_uuid]
# Validates Format_Version (105/105a), row length, and field value types, prepends
# a column-0 UUIDv4 (or explicit UUID), and writes the updated document JSON to stdout.
bejson_core_add_record_105() {
    local bejson_doc_json="$1"
    local bejson_row_values_json="$2"
    local bejson_explicit_uuid="${3:-}"

    local bejson_format_version
    bejson_format_version="$(jq -r '.Format_Version // empty' <<< "$bejson_doc_json")"
    case "$bejson_format_version" in
        105|105a) ;;
        *)
            echo "ERROR: bejson_core_add_record_105 requires Format_Version 105 or 105a (got '${bejson_format_version}')" >&2
            return "${E_FORMAT_UNSUPPORTED:-81}" ;;
    esac

    if ! jq -e 'type == "array"' <<< "$bejson_row_values_json" >/dev/null 2>&1; then
        echo "ERROR: bejson_core_add_record_105 requires a JSON array of field values" >&2
        return "${E_INVALID_VALUES:-7}"
    fi

    local bejson_expected_field_count bejson_actual_value_count
    bejson_expected_field_count="$(jq '.Fields | length' <<< "$bejson_doc_json")"
    bejson_actual_value_count="$(jq 'length' <<< "$bejson_row_values_json")"
    if [[ "$bejson_actual_value_count" -ne "$bejson_expected_field_count" ]]; then
        echo "ERROR: Record length mismatch: expected ${bejson_expected_field_count} field value(s), got ${bejson_actual_value_count}" >&2
        return "${E_RECORD_LENGTH_MISMATCH:-9}"
    fi

    local bejson_field_index bejson_field_type bejson_cell_value_json
    for (( bejson_field_index=0; bejson_field_index < bejson_expected_field_count; bejson_field_index++ )); do
        bejson_field_type="$(jq -r --argjson fi "$bejson_field_index" '.Fields[$fi].type // "string"' <<< "$bejson_doc_json")"
        bejson_cell_value_json="$(jq -c --argjson fi "$bejson_field_index" '.[$fi]' <<< "$bejson_row_values_json")"
        if ! bejson_core_coerce_value "$bejson_cell_value_json" "$bejson_field_type" >/dev/null; then
            return "${E_TYPE_MISMATCH:-8}"
        fi
    done

    local bejson_record_uuid="$bejson_explicit_uuid"
    if [[ -z "$bejson_record_uuid" ]]; then
        bejson_record_uuid="$(_sf_gen_uuid4)"
    fi

    jq --arg u "$bejson_record_uuid" --argjson row "$bejson_row_values_json" \
        '.Values += [[$u] + $row]' <<< "$bejson_doc_json"
}

bejson_core_remove_record() {
    local doc="$1"
    local index="$2"
    echo "$doc" | jq --argjson idx "$index" 'del(.Values[$idx])'
}

bejson_core_update_field() {
    # --arg always writes a JSON string. Inspect declared field type and use
    # --argjson when the field is not a string so integers/booleans/numbers round-trip
    # correctly. Falls back to --arg only for string-typed fields.
    local doc="$1"
    local rec_idx="$2"
    local field_name="$3"
    local new_val="$4"
    local f_idx
    f_idx=$(bejson_core_get_field_index "$doc" "$field_name")
    if [[ "$f_idx" == "-1" ]]; then return $E_CORE_FIELD_NOT_FOUND; fi

    local field_type
    field_type=$(echo "$doc" | jq -r --argjson fi "$f_idx" '.Fields[$fi].type // "string"')

    if [[ "$field_type" == "string" ]]; then
        echo "$doc" | jq --argjson ri "$rec_idx" --argjson fi "$f_idx" --arg nv "$new_val" '(.Values[$ri][$fi]) = $nv'
    else
        # Use --argjson so the value is written as the correct JSON type (number, boolean, etc.)
        echo "$doc" | jq --argjson ri "$rec_idx" --argjson fi "$f_idx" --argjson nv "$new_val" '(.Values[$ri][$fi]) = $nv'
    fi
}

#-------------------------------------------------------------------------------
# QUERY & SORT
#-------------------------------------------------------------------------------

bejson_core_filter_rows() {
    local doc="$1"
    local field_name="$2"
    local value="$3"
    local f_idx=$(bejson_core_get_field_index "$doc" "$field_name")
    if [[ "$f_idx" == "-1" ]]; then return $E_CORE_FIELD_NOT_FOUND; fi
    echo "$doc" | jq --argjson fi "$f_idx" --arg val "$value" '.Values | map(select(.[$fi] == $val))'
}

bejson_core_sort_by_field() {
    local doc="$1"
    local field_name="$2"
    local ascending="${3:-true}"
    local f_idx=$(bejson_core_get_field_index "$doc" "$field_name")
    if [[ "$f_idx" == "-1" ]]; then return $E_CORE_FIELD_NOT_FOUND; fi
    if [[ "$ascending" == "true" ]]; then
        echo "$doc" | jq --argjson fi "$f_idx" '.Values |= sort_by(.[$fi])'
    else
        echo "$doc" | jq --argjson fi "$f_idx" '.Values |= (sort_by(.[$fi]) | reverse)'
    fi
}

# Export functions
export -f bejson_core_atomic_write
export -f bejson_core_load_file
export -f bejson_core_get_field_index
export -f bejson_core_get_field_index_file
export -f bejson_core_get_field_map
export -f bejson_core_invalidate_field_map_file
export -f bejson_core_clear_field_map_cache
export -f bejson_core_get_record_count
export -f bejson_core_add_record
export -f bejson_core_add_record_105
export -f bejson_core_remove_record
export -f bejson_core_update_field
export -f bejson_core_filter_rows
export -f bejson_core_sort_by_field
export -f resilient_lock_acquire
export -f resilient_lock_release

# =============================================================================
# CONVERGED 105SF SINGLE-FILE MULTI-ENTITY CORE ENGINE (Official Core: 105/105a/105SF)
# =============================================================================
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



# sf_core_create_document <file_path> <entities_json_object> [creator="Elton Boehnen"]
# entities_json_object example: '{"User":[{"name":"name","type":"string"}],"Post":[{"name":"title","type":"string"}]}'
sf_core_create_document() {
    local file_path="$1"
    local entities_json="$2"
    local creator="${3:-Elton Boehnen}"
    local tmp
    tmp="$(mktemp "${file_path}.XXXXXX.tmp")"
    # Generate field_uuids via jq + python/uuid or shell helper
    jq -n --arg creator "$creator" --argjson entities "$entities_json" '
      ($entities | keys_unsorted) as $ents |
      {
        "Format": "BEJSON",
        "Format_Version": "105SF",
        "Format_Creator": $creator,
        "Records_Type": $ents
      } + (
        reduce $ents[] as $e ({};
          .["Fields_" + $e] = $entities[$e] |
          .["Values_" + $e] = []
        )
      )
    ' > "$tmp" || { rm -f "$tmp"; return "$E_CORE_WRITE_FAILED"; }
    mv "$tmp" "$file_path"
}

bejson_core_create_105sf() {
    sf_core_create_document "$@"
}


# Public absolute Values-row column for Fields[field_idx] (P3 parity)
bejson_core_abs_col() {
    local doc_json="$1"
    local field_idx="$2"
    local fmt
    fmt="$(jq -r '.Format_Version // ""' <<< "$doc_json")"
    if [[ "$fmt" == "105" || "$fmt" == "105a" ]]; then
        echo $(( field_idx + 1 ))
    else
        echo $(( field_idx ))
    fi
}
export -f bejson_core_abs_col

# Strict cell type check/coercion (P4 parity; exits E_TYPE_MISMATCH=8 on mismatch)
bejson_core_coerce_value() {
    local val_json="$1"
    local field_type="$2"
    if [[ -z "$val_json" || "$val_json" == "undefined" ]]; then
        echo "E_TYPE_MISMATCH: missing cell (undefined)" >&2
        return "${E_TYPE_MISMATCH:-8}"
    fi
    if jq -e --arg t "$field_type" '
        if . == null then true
        elif $t == "string" then (type == "string")
        elif $t == "integer" then (type == "number") and (. == floor) and (isinfinite | not) and (isnan | not)
        elif $t == "number" then (type == "number") and (isinfinite | not) and (isnan | not)
        elif $t == "boolean" then (type == "boolean")
        elif $t == "array" then (type == "array")
        elif $t == "object" then (type == "object")
        else true end
    ' <<< "$val_json" >/dev/null 2>&1; then
        jq -c '.' <<< "$val_json"
        return 0
    else
        echo "E_TYPE_MISMATCH: expected $field_type" >&2
        return "${E_TYPE_MISMATCH:-8}"
    fi
}
export -f bejson_core_coerce_value

bejson_core_get_field_index_or_throw() {
    local doc_json="$1"
    local field_name="$2"
    local idx
    idx="$(bejson_core_get_field_index "$doc_json" "$field_name")"
    if [[ "$idx" == "-1" || -z "$idx" ]]; then
        echo "E_CORE_FIELD_NOT_FOUND: $field_name" >&2
        return "${E_CORE_FIELD_NOT_FOUND:-23}"
    fi
    echo "$idx"
}
export -f bejson_core_get_field_index_or_throw
