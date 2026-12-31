#!/usr/bin/env bash
# @bejson:mod id=bejson_env
# Module Purpose: Dynamic DEFINITIONS_FILE environment variable loader and ENV: pointer resolver for Bash.
# Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
# Format_Creator: Elton Boehnen
# Library:         lib_bejson_Core_bejson_env.sh
# Family:          Core
# Description:     Dynamic DEFINITIONS_FILE environment variable loader and ENV: pointer resolver for Bash.
# Version:         1.0.0
# Release_Version: 350
# Date:            2026-11-24
# Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
# RELATIONAL_ID:   04a43ae9-c133-419e-ae34-b7515d0b194a
# License:         PolyForm-Noncommercial-1.0.0

bejson_env_resolve_path() {
    local input_path="$1"
    if [[ "$input_path" == ENV:* ]]; then
        local var_name="${input_path#ENV:}"
        echo "${!var_name:-$input_path}"
    else
        echo "$input_path"
    fi
}
export -f bejson_env_resolve_path
