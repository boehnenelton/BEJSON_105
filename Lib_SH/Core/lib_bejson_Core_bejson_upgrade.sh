#!/usr/bin/env bash
# @bejson:mod id=bejson_upgrade deps=bejson_errors,sf_validator,sf_core
# Library:         lib_bejson_Core_bejson_upgrade.sh
# Family:          Core
# Description:     Atomic BEJSON 104 to 105 and 104db/105db/104SF to 105SF upgrade helper for Bash.
# Version:         1.1.0
# Release_Version: 310
# Date:            2026-12-06
# Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
# RELATIONAL_ID:   59801f7f-4c3d-4b24-ae8f-d1e016185d86
# License:         PolyForm-Noncommercial-1.0.0

bejson_upgrade_104_to_105_file() {
    local src_file="$1"
    [[ ! -f "$src_file" ]] && return 1
    local tmp
    tmp="$(mktemp "${src_file}.XXXXXX.tmp")"
    if ! python3 - "$src_file" "$tmp" << 'INNER_PY'
import json, sys, uuid
src, dst = sys.argv[1], sys.argv[2]
doc = json.load(open(src, encoding="utf-8"))
v = str(doc.get("Format_Version", "104"))
if not v.startswith("105"):
    target = "105a" if v == "104a" else ("105db" if v == "104db" else "105")
    doc["Format_Version"] = target
    for f in doc.get("Fields", []):
        f.setdefault("field_uuid", str(uuid.uuid4()))
    if target == "105db":
        doc["Values"] = [[r[0], str(uuid.uuid4())] + r[1:] for r in doc.get("Values", [])]
    else:
        doc["Values"] = [[str(uuid.uuid4())] + r for r in doc.get("Values", [])]
with open(dst, "w", encoding="utf-8") as fh:
    json.dump(doc, fh, indent=2, allow_nan=False)
    fh.write("\n")
INNER_PY
    then
        rm -f "$tmp"
        return 1
    fi
    mv "$tmp" "$src_file"
}

bejson_upgrade_to_105sf_file() {
    local src_file="$1"
    local dest_file="${2:-$1}"
    if ! declare -F sf_core_upgrade_104db_to_105sf >/dev/null 2>&1; then
        local _udir
        _udir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
        source "$_udir/lib_bejson_Core_sf_core.sh"
    fi
    sf_core_upgrade_104db_to_105sf "$src_file" "$dest_file"
}

export -f bejson_upgrade_104_to_105_file bejson_upgrade_to_105sf_file
