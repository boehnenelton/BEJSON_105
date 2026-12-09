#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
MODE="${1:---all}"
LOG_ROOT="${SCRIPT_DIR}/dev/metrics/logs"
SERIES_DIR="${LOG_ROOT}/series"
mkdir -p "${SERIES_DIR}"

record_series() {
  local lang="$1" name="$2" status="$3" rc="$4" dur="$5" out_file="$6"
  local log_file="${SERIES_DIR}/${lang}_${name}.log"
  {
    printf "[%s] lang=%s test=%s status=%s exit_code=%s duration_s=%s\n" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$lang" "$name" "$status" "$rc" "$dur"
    if [ "$status" != "PASS" ] && [ -f "$out_file" ]; then
      tail -n 20 "$out_file"
    fi
  } > "${log_file}.tmp"
  mv "${log_file}.tmp" "${log_file}"
}

merge_language_logs() {
  for lang in py js ts sh; do
    local merged="${LOG_ROOT}/results_${lang}.log"
    : > "${merged}.tmp"
    for f in "${SERIES_DIR}/${lang}_"*.log; do
      [ -f "$f" ] || continue
      cat "$f" >> "${merged}.tmp"
    done
    mv "${merged}.tmp" "${merged}"
  done
  echo "Merged language logs written to ${LOG_ROOT}/results_{py,js,ts,sh}.log"
}

run_py_core() {
  echo "=== [Python Core Tests] ==="
  local pass=0 fail=0
  for t in "${SCRIPT_DIR}/Lib_PY/Core/tests"/test_*.py; do
    [ -f "$t" ] || continue
    local b; b="$(basename "$t" .py)"
    local t0; t0="$(date +%s)"
    local tmp_out; tmp_out="$(mktemp)"
    echo "-> ${b}.py"
    if python3 "$t" >"$tmp_out" 2>&1; then
      pass=$((pass + 1))
      record_series "py" "core_${b}" "PASS" 0 "$(( $(date +%s) - t0 ))" "$tmp_out"
    else
      local rc=$?
      fail=$((fail + 1))
      record_series "py" "core_${b}" "FAIL" "$rc" "$(( $(date +%s) - t0 ))" "$tmp_out"
      cat "$tmp_out"
    fi
    rm -f "$tmp_out"
  done
  echo "Python Core summary: ${pass} passed, ${fail} failed"
  [ "$fail" -eq 0 ]
}

run_py_families() {
  echo "=== [Python Family Suites (--families)] ==="
  local pass=0 fail=0
  for fam_dir in "${SCRIPT_DIR}/Lib_PY"/*; do
    [ -d "${fam_dir}/tests" ] || continue
    local fam; fam="$(basename "$fam_dir")"
    [ "$fam" = "Core" ] && continue
    local t0; t0="$(date +%s)"
    local tmp_out; tmp_out="$(mktemp)"
    echo "-> Lib_PY/${fam}/tests"
    if (cd "${SCRIPT_DIR}" && python3 -m unittest discover -s "Lib_PY/${fam}/tests" -p "test_*.py") >"$tmp_out" 2>&1; then
      pass=$((pass + 1))
      record_series "py" "family_${fam}" "PASS" 0 "$(( $(date +%s) - t0 ))" "$tmp_out"
    else
      local rc=$?
      fail=$((fail + 1))
      record_series "py" "family_${fam}" "FAIL" "$rc" "$(( $(date +%s) - t0 ))" "$tmp_out"
      tail -n 20 "$tmp_out"
    fi
    rm -f "$tmp_out"
  done
  echo "Python Families summary: ${pass} passed, ${fail} failed"
  [ "$fail" -eq 0 ]
}

run_js() {
  echo "=== [JavaScript Core Tests] ==="
  local pass=0 fail=0
  for t in "${SCRIPT_DIR}/Lib_JS/Core/tests"/test_*.js "${SCRIPT_DIR}/Lib_JS/Core/bejson_cache.test.js"; do
    [ -f "$t" ] || continue
    local b; b="$(basename "$t" .js)"
    local t0; t0="$(date +%s)"
    local tmp_out; tmp_out="$(mktemp)"
    echo "-> ${b}.js"
    if node "$t" >"$tmp_out" 2>&1; then
      pass=$((pass + 1))
      record_series "js" "core_${b}" "PASS" 0 "$(( $(date +%s) - t0 ))" "$tmp_out"
    else
      local rc=$?
      fail=$((fail + 1))
      record_series "js" "core_${b}" "FAIL" "$rc" "$(( $(date +%s) - t0 ))" "$tmp_out"
      tail -n 30 "$tmp_out"
    fi
    rm -f "$tmp_out"
  done
  echo "JavaScript summary: ${pass} passed, ${fail} failed"
  [ "$fail" -eq 0 ]
}

run_sh() {
  echo "=== [Bash Core Tests] ==="
  local pass=0 fail=0
  for t in "${SCRIPT_DIR}/Lib_SH/Core/tests"/test_*.sh; do
    [ -f "$t" ] || continue
    local b; b="$(basename "$t" .sh)"
    local t0; t0="$(date +%s)"
    local tmp_out; tmp_out="$(mktemp)"
    echo "-> ${b}.sh"
    if bash "$t" >"$tmp_out" 2>&1; then
      pass=$((pass + 1))
      record_series "sh" "core_${b}" "PASS" 0 "$(( $(date +%s) - t0 ))" "$tmp_out"
    else
      local rc=$?
      fail=$((fail + 1))
      record_series "sh" "core_${b}" "FAIL" "$rc" "$(( $(date +%s) - t0 ))" "$tmp_out"
      tail -n 30 "$tmp_out"
    fi
    rm -f "$tmp_out"
  done
  echo "Bash summary: ${pass} passed, ${fail} failed"
  [ "$fail" -eq 0 ]
}


run_js_families() {
  echo "=== [JavaScript Family Suites (--families)] ==="
  local pass=0 fail=0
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
        pass=$((pass + 1))
        record_series "js" "family_${fam}_${b}" "PASS" 0 "$(( $(date +%s) - t0 ))" "$tmp_out"
      else
        local rc=$?
        fail=$((fail + 1))
        record_series "js" "family_${fam}_${b}" "FAIL" "$rc" "$(( $(date +%s) - t0 ))" "$tmp_out"
        tail -n 30 "$tmp_out"
      fi
      rm -f "$tmp_out"
    done
  done
  echo "JavaScript Families summary: ${pass} passed, ${fail} failed"
  [ "$fail" -eq 0 ]
}

case "$MODE" in
  --py) run_py_core ;;
  --families) run_py_core && run_py_families && run_js && run_js_families ;;
  --js) run_js ;;
  --sh) run_sh ;;
  --all)
    run_py_core
    run_js
    run_sh
    ;;
  *)
    echo "Usage: $0 [--all|--py|--families|--js|--sh]" >&2
    exit 2
    ;;
esac
merge_language_logs
