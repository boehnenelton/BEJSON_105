#!/usr/bin/env bash
# Library:         lib_bejson_Core_bejson_env.sh
# Family:          Core
# Description:     Dynamic DEFINITIONS_FILE environment variable loader and ENV: pointer resolver for Bash.
# Version:         1.0.0
# Release_Version: 301
# Date:            2026-11-24
# Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
# RELATIONAL_ID:   2ce557c7-5c51-41fb-b7bb-f829c0f4bff8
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
