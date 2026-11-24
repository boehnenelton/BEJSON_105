#!/usr/bin/env bash
# Library:         lib_bejson_Core_bejson_state.sh
# Family:          Core
# Description:     Key-value state persistence helper for Bash BEJSON workflows.
# Version:         1.0.0
# Release_Version: 301
# Date:            2026-11-24
# Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
# RELATIONAL_ID:   2a4fe3b1-c733-4789-b346-d1d521e30d6d
# License:         PolyForm-Noncommercial-1.0.0

declare -gA _BEJSON_STATE_MAP=()
bejson_state_set() { _BEJSON_STATE_MAP["$1"]="$2"; }
bejson_state_get() { echo "${_BEJSON_STATE_MAP["$1"]:-$2}"; }
export -f bejson_state_set bejson_state_get
