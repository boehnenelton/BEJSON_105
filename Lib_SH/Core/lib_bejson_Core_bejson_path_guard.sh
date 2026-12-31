#!/usr/bin/env bash
# @bejson:mod id=bejson_path_guard
# Module Purpose: Path confinement guard preventing root escape and directory traversal in Bash.
# Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
# Format_Creator: Elton Boehnen
# Library:         lib_bejson_Core_bejson_path_guard.sh
# Family:          Core
# Description:     Path confinement guard preventing root escape and directory traversal in Bash.
# Version:         1.0.0
# Release_Version: 350
# Date:            2026-11-24
# Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
# RELATIONAL_ID:   e559eb83-55f0-4a05-8a2b-bc13402cd46f
# License:         PolyForm-Noncommercial-1.0.0

bejson_path_guard_is_within_root() {
    local candidate="$1"
    local root_dir="$2"
    [[ -z "$candidate" || -z "$root_dir" ]] && return 1
    local real_root real_cand
    real_root="$(realpath -m "$root_dir" 2>/dev/null)" || return 1
    if [[ "$candidate" = /* ]]; then
        real_cand="$(realpath -m "$candidate" 2>/dev/null)" || return 1
    else
        real_cand="$(realpath -m "$real_root/$candidate" 2>/dev/null)" || return 1
    fi
    [[ "$real_cand" == "$real_root" || "$real_cand" == "$real_root/"* ]]
}
export -f bejson_path_guard_is_within_root
