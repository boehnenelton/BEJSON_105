#!/usr/bin/env bash
# @bejson:mod id=bejson_state
# Module Purpose: Key-value state persistence helper for Bash BEJSON workflows.
# Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
# Format_Creator: Elton Boehnen
# Library:         lib_bejson_Core_bejson_state.sh
# Family:          Core
# Description:     Key-value state persistence helper for Bash BEJSON workflows.
# Version:         1.0.0
# Release_Version: 350
# Date:            2026-11-24
# Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
# RELATIONAL_ID:   3a072874-154b-4122-8a00-08d54337d080
# License:         PolyForm-Noncommercial-1.0.0

declare -gA _BEJSON_STATE_MAP=()
bejson_state_set() { _BEJSON_STATE_MAP["$1"]="$2"; }
bejson_state_get() { echo "${_BEJSON_STATE_MAP["$1"]:-$2}"; }
export -f bejson_state_set bejson_state_get
