#!/usr/bin/env bash
# @bejson:mod id=bejson_secure_zip deps=bejson_path_guard
# Module Purpose: Zip-slip safe archive entry validator for Bash (4-language H5 parity).
# Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
# Format_Creator: Elton Boehnen
# Library:         lib_bejson_Core_bejson_secure_zip.sh
# Family:          Core
# Description:     Zip-slip safe archive entry validator for Bash (4-language H5 parity).
# Version:         1.0.0
# Release_Version: 350
# Date:            2026-12-14
# Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
# RELATIONAL_ID:   f9cdb22a-01bf-4206-b226-9bd18a3437b9
# License:         PolyForm-Noncommercial-1.0.0

bejson_secure_zip_validate_entry() {
    local entry="$1"
    local target_dir="$2"
    if [[ -z "$entry" || "$entry" == /* || "$entry" == \\* || "$entry" =~ ^[A-Za-z]: ]]; then
        echo "[E_ZIP_SLIP] Unsafe archive entry: $entry" >&2
        return 1
    fi
    if ! bejson_path_guard_is_within_root "$entry" "$target_dir"; then
        echo "[E_ZIP_SLIP] Archive entry escapes target directory: $entry" >&2
        return 1
    fi
    return 0
}
export -f bejson_secure_zip_validate_entry

bejson_secure_zip_validate() {
    local zip_path="$1"
    local target_dir="$2"
    [[ -f "$zip_path" ]] || { echo "[E_ZIP_SLIP] Archive not found: $zip_path" >&2; return 1; }
    local entry
    while IFS= read -r entry; do
        [[ -z "$entry" ]] && continue
        bejson_secure_zip_validate_entry "$entry" "$target_dir" || return 1
    done < <(zipinfo -1 "$zip_path" 2>/dev/null || python3 -c 'import sys,zipfile; print("\n".join(zipfile.ZipFile(sys.argv[1]).namelist()))' "$zip_path")
    return 0
}
export -f bejson_secure_zip_validate
