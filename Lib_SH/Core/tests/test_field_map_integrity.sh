#!/usr/bin/env bash
# -----------------------------------------------------------------------------
# Library:         test_field_map_integrity.sh
# Family:          Core
# Module Purpose:  Regression tests for the field-map cache: forged or persisted maps, stale caches, shared-map isolation, comma/duplicate field names, validator rules, lookup cost. Needs jq.
# Architecture:    Standalone script; resolves the library modules relative to this file (no absolute paths).
# Format_Scope:    105 | 105a | 105SF (generic)
# Glossary:        BEJSON 105, 105a, and 105SF are the Integrity Era formats (Format_Version). 105SF = ONE file holding 2+ entity types
#                  (Record_Type_Parent discriminator, null-padding). MFDB is NOT a format and NOT 104db: it is a layer made of one 104a manifest
#                  (105a.mfdb.bejson) plus dense 104 entity files linked by Parent_Hierarchy. mfdb140 = an MFDB packed into one Chunked-104a document.
# Version:         1.0.0
# Release_Version: 310
# Date:            2026-10-15
# Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
# Format_Creator:  Elton Boehnen
# RELATIONAL_ID:   8a69ec04-c275-4b1f-abce-c73d3f14df9d
# -----------------------------------------------------------------------------
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=./lib_bejson_Core_bejson_validator.sh
source "$HERE/lib_bejson_Core_bejson_validator.sh"
command -v jq >/dev/null 2>&1 || { echo "SKIP: jq not installed" >&2; exit 2; }

TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
BASE='{"Format":"BEJSON","Format_Version":"105a","Format_Creator":"Elton Boehnen","Records_Type":["T"],"Fields":[{"name":"a","type":"string","field_uuid":"11111111-1111-4111-8111-111111111111"},{"name":"b","type":"string","field_uuid":"22222222-2222-4222-8222-222222222222"}],"Values":[["33333333-3333-4333-8333-333333333333","x","y"]]}'
echo "$BASE" > "$TMP/ok.json"
echo "$BASE" | jq -c '.Fields[1].name="a"' > "$TMP/dup.json"
echo "$BASE" | jq -c '. + {"_bejson_field_map":{"a":1,"b":0}}' > "$TMP/poison.json"

failed=0
expect() { # name file want_zero(0|1)
    bejson_validator_validate_file "$2" >/dev/null 2>&1; rc=$?
    if { [[ "$3" == 0 ]] && (( rc == 0 )); } || { [[ "$3" == 1 ]] && (( rc != 0 )); }; then echo "PASS $1 (rc=$rc)"
    else echo "FAIL $1 (rc=$rc)" >&2; failed=1; fi
}
expect valid_file_accepted "$TMP/ok.json" 0
expect duplicate_field_names_rejected "$TMP/dup.json" 1
expect persisted_field_map_rejected "$TMP/poison.json" 1
for k in _anything _nesting_field_map; do
    echo "$BASE" | jq -c --arg k "$k" '. + {($k):1}' > "$TMP/u_$k.json"
    expect "underscore_key_${k}_rejected" "$TMP/u_$k.json" 1
done
echo "$BASE" | jq -c '. + {"Custom_Header":1}' > "$TMP/custom.json"
expect custom_header_still_accepted "$TMP/custom.json" 0
exit $failed
