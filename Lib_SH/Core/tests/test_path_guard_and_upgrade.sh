#!/usr/bin/env bash
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORK="$(mktemp -d)"; trap 'rm -rf "$WORK"' EXIT

source "$HERE/../lib_bejson_Core_bejson_path_guard.sh"
source "$HERE/../lib_bejson_Core_bejson_upgrade.sh"
source "$HERE/../lib_bejson_Core_bejson_validator.sh"

PASS=0; FAIL=0
ok()   { PASS=$((PASS+1)); echo "  ok - $1"; }
fail() { FAIL=$((FAIL+1)); echo "  FAIL - $1"; }

mkdir -p "$WORK/root/data"
touch "$WORK/root/data/a.bejson"
if bejson_path_guard_is_within_root "$WORK/root/data/a.bejson" "$WORK/root"; then
    ok "SH path_guard allows confined path"
else
    fail "SH path_guard rejected confined path"
fi

if ! bejson_path_guard_is_within_root "$WORK/root/../outside.bejson" "$WORK/root"; then
    ok "SH path_guard blocks traversal escape"
else
    fail "SH path_guard allowed traversal escape"
fi

cat > "$WORK/legacy.104db.bejson" <<'JSONEOF'
{
  "Format": "BEJSON",
  "Format_Version": "104db",
  "Format_Creator": "Elton Boehnen",
  "Records_Type": ["Meta", "Item"],
  "Fields": [
    {"name": "Record_Type_Parent", "type": "string"},
    {"name": "title", "type": "string", "Record_Type_Parent": "Meta"},
    {"name": "count", "type": "integer", "Record_Type_Parent": "Item"}
  ],
  "Values": [
    ["Meta", "App", null],
    ["Item", null, 7]
  ]
}
JSONEOF

cp "$WORK/legacy.104db.bejson" "$WORK/upg_105db.bejson"
if bejson_upgrade_104_to_105_file "$WORK/upg_105db.bejson" && [[ "$(jq -r '.Values[0][0]' "$WORK/upg_105db.bejson")" == "Meta" ]] && bejson_validator_validate_file "$WORK/upg_105db.bejson"; then
    ok "SH bejson_upgrade_104_to_105_file preserves 105db col-1 record_uuid"
else
    fail "SH bejson_upgrade_104_to_105_file failed"
fi

if bejson_upgrade_to_105sf_file "$WORK/legacy.104db.bejson" "$WORK/upg.105sf.bejson" && bejson_validator_validate_file "$WORK/upg.105sf.bejson"; then
    ok "SH bejson_upgrade_to_105sf_file upgrades and validates 105SF"
else
    fail "SH bejson_upgrade_to_105sf_file failed"
fi

echo "SH path_guard & upgrade tests: $PASS passed, $FAIL failed"
[[ "$FAIL" -eq 0 ]]
