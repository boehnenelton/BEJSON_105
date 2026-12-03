#!/usr/bin/env bash
# @bejson:mod id=bejson_104db_parser
# Library:         lib_bejson_Core_bejson_104db_parser.sh
# Family:          Core
# Description:     Multi-entity BEJSON 104db/105db Record_Type_Parent filter helper for Bash.
# Version:         1.0.0
# Release_Version: 310
# Date:            2026-11-24
# Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
# RELATIONAL_ID:   bfb84270-783c-4b7e-a513-da8b20396326
# License:         PolyForm-Noncommercial-1.0.0

bejson_104db_list_types() {
    local file_path="$1"
    [[ ! -f "$file_path" ]] && return 1
    jq -r '.Records_Type[]?' "$file_path" 2>/dev/null
}
export -f bejson_104db_list_types
