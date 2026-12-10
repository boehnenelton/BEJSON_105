#!/usr/bin/env bash
_T_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$_T_DIR/../lib_bejson_Core_bejson_core_nesting.sh"

TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
PASS=0; FAIL=0
check() { if [[ "$2" == "ok" ]]; then PASS=$((PASS+1)); echo "ok   - $1"; else FAIL=$((FAIL+1)); echo "FAIL - $1"; fi; }

cat > "$TMP/o.bejson" <<'JSON'
{"Format":"BEJSON","Format_Version":"105","Format_Creator":"Elton Boehnen","Records_Type":["Order"],"Fields":[{"name":"id","type":"string","field_uuid":"11111111-1111-4111-8111-111111111111"},{"name":"items","type":"string","field_uuid":"22222222-2222-4222-8222-222222222222"}],"Values":[["33333333-3333-4333-8333-333333333333","o1","{\"Format\":\"BEJSON\",\"Format_Version\":\"105\",\"Format_Creator\":\"Elton Boehnen\",\"Records_Type\":[\"Items\"],\"Fields\":[{\"name\":\"sku\",\"type\":\"string\",\"field_uuid\":\"44444444-4444-4444-8444-444444444444\"},{\"name\":\"qty\",\"type\":\"integer\",\"field_uuid\":\"55555555-5555-4555-8555-555555555555\"}],\"Values\":[[\"66666666-6666-4666-8666-666666666666\",\"a\",1],[\"77777777-7777-4777-8777-777777777777\",\"b\",2]]}"],["88888888-8888-4888-8888-888888888888","o2",null]]}
JSON

R=$(bejson_nesting_scan "$TMP/o.bejson" 0)
check "scan counts (PY/JS/TS: 1 nested found)" "$([[ "$(jq -c '[.nestedFound,.nestedValid,.nestedInvalid,.maxDepthSeen]' <<< "$R")" == "[1,1,0,1]" ]] && echo ok)"
check "query returns 2 matches (PY/JS/TS parity)" "$([[ "$(bejson_nesting_query "$TMP/o.bejson" items | jq length)" == "2" ]] && echo ok)"
INNER_BAD='{"Format":"BEJSON","Format_Version":"105","Format_Creator":"Someone","Records_Type":["Items"],"Fields":[{"name":"sku","type":"string","field_uuid":"44444444-4444-4444-8444-444444444444"}],"Values":[["66666666-6666-4666-8666-666666666666","a"]]}'
jq --arg inner "$INNER_BAD" '.Values[0][2] = $inner' "$TMP/o.bejson" > "$TMP/o_bad.bejson"
bejson_nesting_scan "$TMP/o.bejson" 1 >/dev/null
RB=$(bejson_nesting_scan "$TMP/o_bad.bejson" 1)
check "bad Format_Creator in nested cell is invalid, not served from cache" "$([[ "$(jq -c '[.nestedValid,.nestedInvalid]' <<< "$RB")" == "[0,1]" ]] && echo ok)"
check "get_path default" "$([[ "$(bejson_nesting_get_path "$TMP/o.bejson" nope DEF)" == "DEF" ]] && echo ok)"
bejson_nesting_query "$TMP/o.bejson" "bad..path" >/dev/null 2>&1; check "bad path fails" "$([[ $? -ne 0 ]] && echo ok)"
check "error codes unchanged" "$([[ $E_NESTING_INVALID_CELL -eq 130 && $E_NESTING_QUERY_EMPTY_PATH -eq 139 ]] && echo ok)"
echo; echo "$PASS passed, $FAIL failed"
[[ $FAIL -eq 0 ]]
