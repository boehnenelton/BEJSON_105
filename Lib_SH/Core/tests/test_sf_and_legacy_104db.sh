#!/usr/bin/env bash
# Library:        test_sf_and_legacy_104db.sh
# Family:         Core
# Description:    Bash 4-way parity test suite for SF (104SF/105SF) and legacy 104db isolation.
# Version:        1.0.0
# Release_Version: 310
# Date:           2026-12-06

set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORK="$(mktemp -d)"; trap 'rm -rf "$WORK"' EXIT

source "$HERE/../lib_bejson_Core_sf_validator.sh"
source "$HERE/../lib_bejson_Core_sf_core.sh"
source "$HERE/../lib_bejson_Core_legacy_104db_validator.sh"
source "$HERE/../lib_bejson_Core_legacy_104db_core.sh"

PASS=0; FAIL=0
ok() { PASS=$((PASS + 1)); echo "  ok - $1"; }
fail() { FAIL=$((FAIL + 1)); echo "  FAIL - $1"; }

# 1. Verbatim user 104SF example validates
cat > "$WORK/user.104sf.bejson" << 'EOF'
{
  "Format": "BEJSON",
  "Format_Version": "104SF",
  "Format_Creator": "Elton Boehnen",
  "Records_Type": ["ENTITY1", "ENTITY_TEST2"],
  "Fields_ENTITY1": [{"name": "ENTIITY1", "type": "string"}],
  "Values_ENTITY1": [[""], [""]],
  "Fields_ENTITY_TEST2": [{"name": "ENTITY2", "type": "string"}],
  "Values_ENTITY_TEST2": [[""], [""]]
}
EOF
if validate_sf_file "$WORK/user.104sf.bejson"; then ok "104SF verbatim example validates"; else fail "104SF verbatim example"; fi

# 2. 104SF add_record + get_records
if sf_core_add_record "$WORK/user.104sf.bejson" "ENTITY1" '["Added"]' && [[ "$(sf_core_get_records "$WORK/user.104sf.bejson" "ENTITY1" | jq 'length')" == "3" ]]; then
    ok "104SF add_record and get_records"
else
    fail "104SF add_record and get_records"
fi

# 3. 104SF -> 105SF upgrade
if sf_core_upgrade_104db_to_105sf "$WORK/user.104sf.bejson" "$WORK/user.105sf.bejson" && validate_sf_file "$WORK/user.105sf.bejson"; then
    ok "104SF -> 105SF upgrade validates"
else
    fail "104SF -> 105SF upgrade"
fi

# 4. 105SF add_record returns UUIDv4
NEW_UUID="$(sf_core_add_record "$WORK/user.105sf.bejson" "ENTITY_TEST2" '["Row3"]')"
if [[ "$NEW_UUID" =~ ^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$ ]]; then
    ok "105SF add_record assigns UUIDv4"
else
    fail "105SF add_record UUIDv4 (got '$NEW_UUID')"
fi

# 5. Legacy 104db validation, read, and upgrade to 105SF
cat > "$WORK/legacy.104db.bejson" << 'EOF'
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
EOF
if validate_legacy_db_file "$WORK/legacy.104db.bejson" && [[ "$(legacy_db_get_records "$WORK/legacy.104db.bejson" "Item" | jq '.[0].count')" == "7" ]]; then
    ok "legacy 104db validate and get_records"
else
    fail "legacy 104db validate and get_records"
fi

if sf_core_upgrade_104db_to_105sf "$WORK/legacy.104db.bejson" "$WORK/upgraded.105sf.bejson" && validate_sf_file "$WORK/upgraded.105sf.bejson"; then
    ok "legacy 104db -> 105SF upgrade"
else
    fail "legacy 104db -> 105SF upgrade"
fi


# Adversarial parity checks: persisted _ key, reserved field name, and bejson_validator dispatch
source "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/lib_bejson_Core_bejson_validator.sh"

cat > "$WORK/bad_underscore_key.105sf.bejson" <<'JSONEOF'
{
  "Format": "BEJSON",
  "Format_Version": "105SF",
  "Format_Creator": "Elton Boehnen",
  "Records_Type": ["A", "B"],
  "_bejson_field_map": {},
  "Fields_A": [{"name": "x", "type": "string", "field_uuid": "11111111-0001-4000-8000-000000000001"}],
  "Values_A": [],
  "Fields_B": [{"name": "y", "type": "string", "field_uuid": "11111111-0002-4000-8000-000000000002"}],
  "Values_B": []
}
JSONEOF
if ! validate_sf_file "$WORK/bad_underscore_key.105sf.bejson" 2>/dev/null; then
    ok "SH rejects persisted _bejson_field_map key"
else
    fail "SH failed to reject persisted _bejson_field_map key"
fi

cat > "$WORK/bad_record_uuid_field.105sf.bejson" <<'JSONEOF'
{
  "Format": "BEJSON",
  "Format_Version": "105SF",
  "Format_Creator": "Elton Boehnen",
  "Records_Type": ["A", "B"],
  "Fields_A": [{"name": "record_uuid", "type": "string", "field_uuid": "11111111-0001-4000-8000-000000000001"}],
  "Values_A": [],
  "Fields_B": [{"name": "y", "type": "string", "field_uuid": "11111111-0002-4000-8000-000000000002"}],
  "Values_B": []
}
JSONEOF
if ! validate_sf_file "$WORK/bad_record_uuid_field.105sf.bejson" 2>/dev/null; then
    ok "SH rejects explicit record_uuid field in 105SF"
else
    fail "SH failed to reject explicit record_uuid field in 105SF"
fi

if bejson_validator_validate_file "$WORK/upgraded.105sf.bejson"; then
    ok "SH bejson_validator_validate_file dispatches 105SF"
else
    fail "SH bejson_validator_validate_file failed on 105SF"
fi


if ! sf_core_add_record "$WORK/upgraded.105sf.bejson" "NON_EXISTENT_ENTITY" '["x"]' 2>/dev/null; then
    ok "SH sf_core_add_record rejects unknown entity before mutation"
else
    fail "SH sf_core_add_record accepted unknown entity"
fi

echo "SH SF & legacy 104db tests: $PASS passed, $FAIL failed"
[[ "$FAIL" -eq 0 ]]
