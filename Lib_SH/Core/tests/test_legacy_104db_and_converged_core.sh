#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CORE_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

source "$CORE_DIR/lib_bejson_Core_bejson_errors.sh"
source "$CORE_DIR/lib_bejson_Core_bejson_validator.sh"
source "$CORE_DIR/lib_bejson_Core_bejson_core.sh"
source "$CORE_DIR/lib_bejson_Core_legacy_validator.sh"
source "$CORE_DIR/lib_bejson_Core_legacy_core.sh"

TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

# 1. Converged 105SF in official Core
SF_FILE="$TMP_DIR/test.105sf.bejson"
U_FUUID="$(_sf_gen_uuid4)"
P_FUUID="$(_sf_gen_uuid4)"
bejson_core_create_105sf "$SF_FILE" "{\"User\":[{\"name\":\"name\",\"type\":\"string\",\"field_uuid\":\"$U_FUUID\"}],\"Post\":[{\"name\":\"title\",\"type\":\"string\",\"field_uuid\":\"$P_FUUID\"}]}"
validate_sf_file "$SF_FILE"
bejson_validator_validate_file "$SF_FILE"
UID1="$(sf_core_add_record "$SF_FILE" "User" '["Elton"]')"
[[ -n "$UID1" ]] || { echo "FAIL: empty record_uuid"; exit 1; }
RECS="$(sf_core_get_records "$SF_FILE" "User")"
echo "$RECS" | jq -e 'length == 1 and .[0].name == "Elton"' >/dev/null

# 2. Legacy 104db DEPRECATED CRUD + strict separation from official validator
DB_FILE="$TMP_DIR/test.104db.bejson"
NOTICE="$(legacy_104db_deprecation_notice)"
[[ "$NOTICE" == *"DEPRECATED"* ]] || { echo "FAIL: missing DEPRECATED notice"; exit 1; }
legacy_104db_create "$DB_FILE" '["User","Task"]' '[{"name":"username","type":"string"},{"name":"title","type":"string"}]' 2>/dev/null
legacy_104db_add_record "$DB_FILE" "User" '["elton",null]' 2>/dev/null
legacy_104db_add_record "$DB_FILE" "Task" '[null,"Migrate"]' 2>/dev/null
validate_104db_file "$DB_FILE" 2>/dev/null
# Official validator must reject 104db
if bejson_validator_validate_file "$DB_FILE" 2>/dev/null; then
    echo "FAIL: official validator accepted 104db"
    exit 1
fi
USER_CNT="$(legacy_104db_get_records "$DB_FILE" "User" | jq 'length')"
[[ "$USER_CNT" -eq 1 ]] || { echo "FAIL: expected 1 User record"; exit 1; }
legacy_104db_delete_record "$DB_FILE" 0
TOTAL_CNT="$(legacy_104db_get_records "$DB_FILE" | jq 'length')"
[[ "$TOTAL_CNT" -eq 1 ]] || { echo "FAIL: expected 1 remaining record"; exit 1; }

# 3. Moved Nested_Core functions present in legacy_core
declare -F bejson_nesting_scan >/dev/null || { echo "FAIL: bejson_nesting_scan missing"; exit 1; }

echo "ALL SH LEGACY + CONVERGED CORE TESTS PASSED"
