#!/usr/bin/env bash
# @bejson:mod id=bejson_upgrade
# Library:         lib_bejson_Core_bejson_upgrade.sh
# Family:          Core
# Description:     Atomic BEJSON 104 to Format 105 upgrade helper for Bash.
# Version:         1.0.0
# Release_Version: 310
# Date:            2026-11-24
# Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
# RELATIONAL_ID:   f4cb036a-0d69-4427-b292-f1b0662c4c61
# License:         PolyForm-Noncommercial-1.0.0

bejson_upgrade_104_to_105_file() {
    local src_file="$1"
    [[ ! -f "$src_file" ]] && return 1
    python3 -c "
import json, sys, uuid
p = sys.argv[1]
doc = json.load(open(p, encoding='utf-8'))
v = str(doc.get('Format_Version', '104'))
if not v.startswith('105'):
    doc['Format_Version'] = '105a' if v == '104a' else ('105db' if v == '104db' else '105')
    for f in doc.get('Fields', []):
        f.setdefault('field_uuid', str(uuid.uuid4()))
    doc['Values'] = [[str(uuid.uuid4())] + r for r in doc.get('Values', [])]
    json.dump(doc, open(p, 'w', encoding='utf-8'), indent=2)
" "$src_file"
}
export -f bejson_upgrade_104_to_105_file
