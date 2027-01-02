#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
MODE="--all"
ALLOW_MISSING_ARGS=()
for arg in "$@"; do
  case "$arg" in
    --all|--py|--families|--js|--ts|--ts-families|--sh|--conformance) MODE="$arg" ;;
    --allow-missing=*) ALLOW_MISSING_ARGS+=("$arg") ;;
    *)
      echo "Usage: $0 [--all|--py|--families|--js|--ts|--ts-families|--sh|--conformance] [--allow-missing=<py|js|ts|sh>]" >&2
      exit 2
      ;;
  esac
done

LOG_ROOT="${SCRIPT_DIR}/dev/metrics/logs"
SERIES_DIR="${LOG_ROOT}/series"
mkdir -p "${SERIES_DIR}"

# Fail-closed toolchain preflight (exits 78 when a required runtime is missing or bash < 4)
if [ "$MODE" = "--all" ] || [ "$MODE" = "--families" ] || [ "$MODE" = "--conformance" ]; then
  "${BASH:-bash}" "${SCRIPT_DIR}/tools/preflight.sh" "${ALLOW_MISSING_ARGS[@]}"
fi

is_lang_allowed_missing() {
  local lang="$1"
  local a
  for a in "${ALLOW_MISSING_ARGS[@]}"; do
    [ "$a" = "--allow-missing=${lang}" ] && return 0
  done
  return 1
}

extract_case_count() {
  local out_file="$1"
  if [ -z "$out_file" ] || [ ! -f "$out_file" ]; then
    echo "0"
    return 0
  fi
  local n=""
  # 1. Python unittest: "Ran N test(s)"
  n="$(grep -oE 'Ran [0-9]+ tests?' "$out_file" | awk '{s+=$2} END{if (s>0) print s}' || true)"
  if [ -n "$n" ]; then echo "$n"; return 0; fi
  # 2. Parity corpus / constants / matrix: "73/73 cases passed" or "81/81"
  n="$(grep -oE '[0-9]+/[0-9]+ (cases|passed|PASS|constants|parity)' "$out_file" | head -n 1 | cut -d/ -f1 || true)"
  if [ -n "$n" ]; then echo "$n"; return 0; fi
  # 3. Node --test TAP: "# pass N"
  n="$(grep -oE '# pass [0-9]+' "$out_file" | awk '{s+=$3} END{if (s>0) print s}' || true)"
  if [ -n "$n" ]; then echo "$n"; return 0; fi
  # 4. Summary line: "N passed" or "Passed: N"
  n="$(grep -ioE '([0-9]+ passed|passed:[[:space:]]*[0-9]+)' "$out_file" | grep -oE '[0-9]+' | tail -n 1 || true)"
  if [ -n "$n" ]; then echo "$n"; return 0; fi
  # 5. Fallback: count PASS / OK assertion lines
  n="$(grep -cE '(\[PASS\]|✓|PASS:|ok [0-9]+)' "$out_file" || true)"
  if [ "${n:-0}" -gt 0 ]; then echo "$n"; return 0; fi
  echo "1"
}

record_series() {
  local lang="$1" name="$2" status="$3" rc="$4" dur="$5" out_file="$6" cases="${7:-0}"
  local log_file="${SERIES_DIR}/${lang}_${name}.log"
  {
    printf "[%s] lang=%s test=%s status=%s exit_code=%s cases=%s duration_s=%s\n" \
      "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$lang" "$name" "$status" "$rc" "$cases" "$dur"
    if [ "$status" != "PASS" ] && [ -n "$out_file" ] && [ -f "$out_file" ]; then
      tail -n 20 "$out_file"
    fi
  } > "${log_file}.tmp"
  mv "${log_file}.tmp" "${log_file}"
}

merge_language_logs() {
  for lang in py js ts sh conformance; do
    local merged="${LOG_ROOT}/results_${lang}.log"
    : > "${merged}.tmp"
    for f in "${SERIES_DIR}/${lang}_"*.log; do
      [ -f "$f" ] || continue
      cat "$f" >> "${merged}.tmp"
    done
    mv "${merged}.tmp" "${merged}"
  done
  echo "Merged language logs written to ${LOG_ROOT}/results_{py,js,ts,sh,conformance}.log"
}

run_py_core() {
  echo "=== [Python Core Tests] ==="
  if ! command -v python3 >/dev/null 2>&1; then
    if is_lang_allowed_missing py; then
      record_series "py" "core_all" "SKIPPED" 0 0 "" 0
      echo "Python Core summary: SKIPPED (python3 missing)"
      return 0
    fi
    echo "MISSING TOOLCHAIN: python3" >&2
    exit 78
  fi
  rm -f "${SERIES_DIR}"/py_core_*.log
  local pass=0 fail=0 total_cases=0
  for t in "${SCRIPT_DIR}/Lib_PY/Core/tests"/test_*.py; do
    [ -f "$t" ] || continue
    local b; b="$(basename "$t" .py)"
    local t0; t0="$(date +%s)"
    local tmp_out; tmp_out="$(mktemp)"
    echo "-> ${b}.py"
    if python3 "$t" >"$tmp_out" 2>&1; then
      if grep -qE "Ran 0 tests" "$tmp_out"; then
        fail=$((fail + 1))
        echo "FAIL (zero tests collected): ${b}.py" >&2
        record_series "py" "core_${b}" "FAIL" 65 "$(( $(date +%s) - t0 ))" "$tmp_out" 0
        cat "$tmp_out"
      else
        local c; c="$(extract_case_count "$tmp_out")"
        pass=$((pass + 1))
        total_cases=$((total_cases + c))
        record_series "py" "core_${b}" "PASS" 0 "$(( $(date +%s) - t0 ))" "$tmp_out" "$c"
      fi
    else
      local rc=$?
      fail=$((fail + 1))
      record_series "py" "core_${b}" "FAIL" "$rc" "$(( $(date +%s) - t0 ))" "$tmp_out" 0
      cat "$tmp_out"
    fi
    rm -f "$tmp_out"
  done
  echo "Python Core summary: ${pass} suites (${total_cases} cases) passed, ${fail} failed"
  [ "$fail" -eq 0 ]
}

run_py_families() {
  echo "=== [Python Family Suites (--families)] ==="
  if ! command -v python3 >/dev/null 2>&1; then
    is_lang_allowed_missing py && return 0
    exit 78
  fi
  rm -f "${SERIES_DIR}"/py_family_*.log
  local pass=0 fail=0 total_cases=0
  for fam_dir in "${SCRIPT_DIR}/Lib_PY"/*; do
    [ -d "${fam_dir}/tests" ] || continue
    local fam; fam="$(basename "$fam_dir")"
    [ "$fam" = "Core" ] && continue
    local t0; t0="$(date +%s)"
    local tmp_out; tmp_out="$(mktemp)"
    echo "-> Lib_PY/${fam}/tests"
    if (cd "${SCRIPT_DIR}" && python3 -m unittest discover -s "Lib_PY/${fam}/tests" -p "test_*.py") >"$tmp_out" 2>&1; then
      if grep -qE "Ran 0 tests" "$tmp_out"; then
        fail=$((fail + 1))
        echo "FAIL (zero tests collected): Lib_PY/${fam}/tests" >&2
        record_series "py" "family_${fam}" "FAIL" 65 "$(( $(date +%s) - t0 ))" "$tmp_out" 0
        tail -n 20 "$tmp_out"
      else
        local c; c="$(extract_case_count "$tmp_out")"
        pass=$((pass + 1))
        total_cases=$((total_cases + c))
        record_series "py" "family_${fam}" "PASS" 0 "$(( $(date +%s) - t0 ))" "$tmp_out" "$c"
      fi
    else
      local rc=$?
      fail=$((fail + 1))
      record_series "py" "family_${fam}" "FAIL" "$rc" "$(( $(date +%s) - t0 ))" "$tmp_out" 0
      tail -n 20 "$tmp_out"
    fi
    rm -f "$tmp_out"
  done
  echo "Python Families summary: ${pass} suites (${total_cases} cases) passed, ${fail} failed"
  [ "$fail" -eq 0 ]
}

run_js() {
  echo "=== [JavaScript Core Tests] ==="
  if ! command -v node >/dev/null 2>&1; then
    if is_lang_allowed_missing js; then
      record_series "js" "core_all" "SKIPPED" 0 0 "" 0
      echo "JavaScript summary: SKIPPED (node missing)"
      return 0
    fi
    echo "MISSING TOOLCHAIN: node" >&2
    exit 78
  fi
  rm -f "${SERIES_DIR}"/js_core_*.log
  local pass=0 fail=0 total_cases=0
  for t in "${SCRIPT_DIR}/Lib_JS/Core/tests"/test_*.js "${SCRIPT_DIR}/Lib_JS/Core/bejson_cache.test.js"; do
    [ -f "$t" ] || continue
    local b; b="$(basename "$t" .js)"
    local t0; t0="$(date +%s)"
    local tmp_out; tmp_out="$(mktemp)"
    echo "-> ${b}.js"
    if node "$t" >"$tmp_out" 2>&1; then
      local c; c="$(extract_case_count "$tmp_out")"
      pass=$((pass + 1))
      total_cases=$((total_cases + c))
      record_series "js" "core_${b}" "PASS" 0 "$(( $(date +%s) - t0 ))" "$tmp_out" "$c"
    else
      local rc=$?
      fail=$((fail + 1))
      record_series "js" "core_${b}" "FAIL" "$rc" "$(( $(date +%s) - t0 ))" "$tmp_out" 0
      tail -n 30 "$tmp_out"
    fi
    rm -f "$tmp_out"
  done
  echo "JavaScript summary: ${pass} suites (${total_cases} cases) passed, ${fail} failed"
  [ "$fail" -eq 0 ]
}

run_js_families() {
  echo "=== [JavaScript Family Suites (--families)] ==="
  if ! command -v node >/dev/null 2>&1; then
    is_lang_allowed_missing js && return 0
    exit 78
  fi
  rm -f "${SERIES_DIR}"/js_family_*.log
  local pass=0 fail=0 total_cases=0
  for fam_dir in "${SCRIPT_DIR}/Lib_JS"/*; do
    [ -d "${fam_dir}/tests" ] || continue
    local fam; fam="$(basename "$fam_dir")"
    [ "$fam" = "Core" ] && continue
    for t in "${fam_dir}/tests"/test_*.js; do
      [ -f "$t" ] || continue
      local b; b="$(basename "$t" .js)"
      local t0; t0="$(date +%s)"
      local tmp_out; tmp_out="$(mktemp)"
      echo "-> Lib_JS/${fam}/tests/${b}.js"
      if node "$t" >"$tmp_out" 2>&1; then
        local c; c="$(extract_case_count "$tmp_out")"
        pass=$((pass + 1))
        total_cases=$((total_cases + c))
        record_series "js" "family_${fam}_${b}" "PASS" 0 "$(( $(date +%s) - t0 ))" "$tmp_out" "$c"
      else
        local rc=$?
        fail=$((fail + 1))
        record_series "js" "family_${fam}_${b}" "FAIL" "$rc" "$(( $(date +%s) - t0 ))" "$tmp_out" 0
        tail -n 30 "$tmp_out"
      fi
      rm -f "$tmp_out"
    done
  done
  echo "JavaScript Families summary: ${pass} suites (${total_cases} cases) passed, ${fail} failed"
  [ "$fail" -eq 0 ]
}

run_ts_core() {
  echo "=== [TypeScript Core Tests] ==="
  if ! command -v tsc >/dev/null 2>&1 || ! command -v node >/dev/null 2>&1; then
    if is_lang_allowed_missing ts; then
      record_series "ts" "core_all" "SKIPPED" 0 0 "" 0
      echo "TypeScript Core summary: SKIPPED (tsc/node missing)"
      return 0
    fi
    echo "MISSING TOOLCHAIN: tsc or node" >&2
    exit 78
  fi
  rm -f "${SERIES_DIR}"/ts_core_*.log
  local out_dir; out_dir="$(mktemp -d)"
  trap 'rm -rf "${out_dir:-}"' RETURN
  local t0; t0="$(date +%s)"
  local compile_out; compile_out="$(mktemp)"
  if ! (cd "${SCRIPT_DIR}/Lib_TS/Core" && tsc --project tsconfig.json --outDir "${out_dir}") >"$compile_out" 2>&1; then
    local rc=$?
    record_series "ts" "core_tsc_compile" "FAIL" "$rc" "$(( $(date +%s) - t0 ))" "$compile_out" 0
    cat "$compile_out" >&2
    rm -f "$compile_out"
    return 1
  fi
  rm -f "$compile_out"
  local pass=0 fail=0 total_cases=0
  for t in "${out_dir}/tests"/test_*.js; do
    [ -f "$t" ] || continue
    local b; b="$(basename "$t" .js)"
    local t1; t1="$(date +%s)"
    local tmp_out; tmp_out="$(mktemp)"
    echo "-> ${b}.ts"
    if (cd "${out_dir}/tests" && timeout 120 node "$t") >"$tmp_out" 2>&1; then
      local c; c="$(extract_case_count "$tmp_out")"
      pass=$((pass + 1))
      total_cases=$((total_cases + c))
      record_series "ts" "core_${b}" "PASS" 0 "$(( $(date +%s) - t1 ))" "$tmp_out" "$c"
    else
      local rc=$?
      fail=$((fail + 1))
      record_series "ts" "core_${b}" "FAIL" "$rc" "$(( $(date +%s) - t1 ))" "$tmp_out" 0
      tail -n 30 "$tmp_out"
    fi
    rm -f "$tmp_out"
  done
  echo "TypeScript Core summary: ${pass} suites (${total_cases} cases) passed, ${fail} failed"
  [ "$fail" -eq 0 ]
}


run_ts_families() {
  echo "=== [TypeScript Family Suites (--families)] ==="
  if ! command -v tsc >/dev/null 2>&1 || ! command -v node >/dev/null 2>&1; then
    is_lang_allowed_missing ts && { echo "TypeScript Families summary: SKIPPED (tsc/node missing)"; return 0; }
    exit 78
  fi
  rm -f "${SERIES_DIR}"/ts_family_*.log
  local pass=0 fail=0 total_cases=0
  for fam_dir in "${SCRIPT_DIR}/Lib_TS"/*; do
    [ -f "${fam_dir}/tsconfig.json" ] && [ -d "${fam_dir}/tests" ] || continue
    local fam; fam="$(basename "$fam_dir")"
    [ "$fam" = "Core" ] && continue
    local out_dir; out_dir="$(mktemp -d)"
    local compile_out; compile_out="$(mktemp)"
    echo "-> Lib_TS/${fam} (tsc --strict build)"
    if ! (cd "$fam_dir" && tsc --project tsconfig.json --outDir "$out_dir") >"$compile_out" 2>&1; then
      fail=$((fail + 1))
      record_series "ts" "family_${fam}_compile" "FAIL" 1 0 "$compile_out" 0
      tail -n 30 "$compile_out"
      rm -rf "$out_dir" "$compile_out"
      continue
    fi
    rm -f "$compile_out"
    for t in "${out_dir}/tests"/test_*.js; do
      [ -f "$t" ] || continue
      local b; b="$(basename "$t" .js)"
      local t0; t0="$(date +%s)"
      local tmp_out; tmp_out="$(mktemp)"
      echo "-> Lib_TS/${fam}/tests/${b}.ts"
      if (cd "$fam_dir" && node "$t") >"$tmp_out" 2>&1; then
        local c; c="$(extract_case_count "$tmp_out")"
        pass=$((pass + 1))
        total_cases=$((total_cases + c))
        record_series "ts" "family_${fam}_${b}" "PASS" 0 "$(( $(date +%s) - t0 ))" "$tmp_out" "$c"
      else
        local rc=$?
        fail=$((fail + 1))
        record_series "ts" "family_${fam}_${b}" "FAIL" "$rc" "$(( $(date +%s) - t0 ))" "$tmp_out" 0
        tail -n 30 "$tmp_out"
      fi
      rm -f "$tmp_out"
    done
    rm -rf "$out_dir"
  done
  echo "TypeScript Families summary: ${pass} suites (${total_cases} cases) passed, ${fail} failed"
  [ "$fail" -eq 0 ]
}

run_sh() {
  echo "=== [Bash Core Tests] ==="
  if ! command -v jq >/dev/null 2>&1 || [[ "${BASH_VERSINFO[0]:-0}" -lt 4 ]]; then
    if is_lang_allowed_missing sh; then
      record_series "sh" "core_all" "SKIPPED" 0 0 "" 0
      echo "Bash summary: SKIPPED (jq or bash>=4 missing)"
      return 0
    fi
    echo "MISSING TOOLCHAIN: jq or bash>=4" >&2
    exit 78
  fi
  rm -f "${SERIES_DIR}"/sh_core_*.log
  local pass=0 fail=0 total_cases=0
  for t in "${SCRIPT_DIR}/Lib_SH/Core/tests"/test_*.sh; do
    [ -f "$t" ] || continue
    local b; b="$(basename "$t" .sh)"
    local t0; t0="$(date +%s)"
    local tmp_out; tmp_out="$(mktemp)"
    echo "-> ${b}.sh"
    if bash "$t" >"$tmp_out" 2>&1; then
      local c; c="$(extract_case_count "$tmp_out")"
      pass=$((pass + 1))
      total_cases=$((total_cases + c))
      record_series "sh" "core_${b}" "PASS" 0 "$(( $(date +%s) - t0 ))" "$tmp_out" "$c"
    else
      local rc=$?
      fail=$((fail + 1))
      record_series "sh" "core_${b}" "FAIL" "$rc" "$(( $(date +%s) - t0 ))" "$tmp_out" 0
      tail -n 30 "$tmp_out"
    fi
    rm -f "$tmp_out"
  done
  echo "Bash summary: ${pass} suites (${total_cases} cases) passed, ${fail} failed"
  [ "$fail" -eq 0 ]
}

run_conformance() {
  echo "=== [4-Language Differential Conformance & Registry Gates] ==="
  rm -f "${SERIES_DIR}"/conformance_*.log
  local pass=0 fail=0 total_cases=0
  local gates=(
    "parity_corpus:tools/run_parity_corpus.py"
    "parity_constants:tools/gen_parity_constants.py --check"
    "module_matrix:tools/module_matrix.py"
    "error_governance:Lib_PY/Core/tests/test_error_governance_and_ledger_parity.py"
  )
  local entry name cmd t0 tmp_out rc c
  for entry in "${gates[@]}"; do
    name="${entry%%:*}"
    cmd="${entry#*:}"
    t0="$(date +%s)"
    tmp_out="$(mktemp)"
    echo "-> ${cmd}"
    # shellcheck disable=SC2086
    if (cd "${SCRIPT_DIR}" && python3 ${cmd}) >"$tmp_out" 2>&1; then
      c="$(extract_case_count "$tmp_out")"
      pass=$((pass + 1))
      total_cases=$((total_cases + c))
      record_series "conformance" "${name}" "PASS" 0 "$(( $(date +%s) - t0 ))" "$tmp_out" "$c"
      cat "$tmp_out"
    else
      rc=$?
      fail=$((fail + 1))
      record_series "conformance" "${name}" "FAIL" "$rc" "$(( $(date +%s) - t0 ))" "$tmp_out" 0
      cat "$tmp_out"
    fi
    rm -f "$tmp_out"
  done
  echo "Conformance summary: ${pass} gates (${total_cases} checks) passed, ${fail} failed"
  [ "$fail" -eq 0 ]
}

case "$MODE" in
  --py) run_py_core ;;
  --js) run_js ;;
  --ts) run_ts_core ;;
  --ts-families) run_ts_families ;;
  --sh) run_sh ;;
  --conformance) run_conformance ;;
  --families)
    run_py_core
    run_py_families
    run_js
    run_js_families
    run_ts_core
    run_ts_families
    run_sh
    run_conformance
    ;;
  --all)
    run_py_core
    run_js
    run_ts_core
    run_sh
    run_conformance
    ;;
esac
merge_language_logs
