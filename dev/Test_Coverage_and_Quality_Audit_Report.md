# Test Coverage and Quality Audit Report - `SF_105_PROTOTYPE` (`libraries_105`)

**Date:** 2026-12-06 | **Baseline Package:** `V5.9.25 PKG144` | **Remediated Package:** `V5.9.25 PKG145`
**Scope:** Full repository (`Lib_PY`, `Lib_JS`, `Lib_TS`, `Lib_SH`, `run_tests.sh`, `BEJSON/`)
**Severity Threshold:** `MEDIUM` (`CRITICAL`, `HIGH`, `MEDIUM`) | **Confidence Threshold:** `80%` | **Mode:** `fix_verified`

---

## 1. Executive Summary

- **Baseline Audit Verdict:** `FAIL` (1 silently failing JS family test hidden by runner blind spot, 2 high-severity coverage gaps on security-critical path confinement and upgrade modules, 3 Bash temp-directory leaks, and suppressed failure diagnostics in `run_tests.sh`).
- **Post-Remediation Verdict:** `PASS` (`65/65` automated test suites passing across Python Core, Python Families, JavaScript Core, JavaScript Families, and Bash Core; `0` failures).

| Severity | Pre-Remediation Findings | Remediated & Verified | Remaining |
| :--- | :---: | :---: | :---: |
| `CRITICAL` | 0 | 0 | 0 |
| `HIGH` | 3 | 3 | 0 |
| `MEDIUM` | 2 | 2 | 0 |
| `LOW` | 0 (above threshold) | 0 | 0 |

---

## 2. Findings Table

| ID | Severity | Confidence | File:Line | Symbol | Issue Summary | Remediation |
| :--- | :---: | :---: | :--- | :--- | :--- | :--- |
| `TCQ-01` | `HIGH` | 100% | `Lib_JS/Canvas/tests/test_canvas_core.js:19` | `assert.strictEqual(VERSION, '1.1.0')` | Failing assertion (`actual '1.2.0' !== expected '1.1.0'`) completely hidden because `run_tests.sh` never ran JS family tests. | Updated assertion to `'1.2.0'` matching `Lib_JS/Canvas/lib_bejson_canvas_core.js:1127` and wired JS families into `run_tests.sh --families`. **Verified PASS.** |
| `TCQ-02` | `HIGH` | 98% | `Lib_PY/Core/lib_bejson_Core_bejson_path_guard.py:25`, `Lib_JS/Core/lib_bejson_Core_bejson_path_guard.js:17`, `Lib_SH/Core/lib_bejson_Core_bejson_path_guard.sh:13` | `bejson_safe_join`, `safe_extract_zip`, `bejson_path_guard_is_within_root`, `bejson_path_guard_resolve_confined` | Zero direct automated unit tests across PY, JS, TS, and SH for security-critical root confinement, `..` traversal, symlink escape, and zip-slip protection. | Added `Lib_PY/Core/tests/test_path_guard_suite.py`, `Lib_JS/Core/tests/test_path_guard_and_upgrade.js`, and `Lib_SH/Core/tests/test_path_guard_and_upgrade.sh`. **Verified PASS.** |
| `TCQ-03` | `HIGH` | 98% | `Lib_JS/Core/lib_bejson_Core_bejson_upgrade.js:17`, `Lib_SH/Core/lib_bejson_Core_bejson_upgrade.sh:14` | `bejson_upgrade_104_to_105`, `bejson_upgrade_to_105sf`, `bejson_upgrade_104_to_105_file`, `bejson_upgrade_to_105sf_file` | Zero automated tests for JS and Bash upgrade modules (which previously allowed a `104db -> 105db` col-0 row corruption bug to ship undetected). | Covered all `104 -> 105`, `104db -> 105db` (col-1 `record_uuid`), and `104db/104SF -> 105SF` paths in `Lib_JS/Core/tests/test_path_guard_and_upgrade.js` and `Lib_SH/Core/tests/test_path_guard_and_upgrade.sh`. **Verified PASS.** |
| `TCQ-04` | `MEDIUM` | 100% | `Lib_SH/Core/tests/test_adversarial_remediation.sh:44`, `Lib_SH/Core/tests/test_phase6_ref_integrity.sh:44,111`, `Lib_SH/Core/tests/test_validator_types.sh:14` | `mktemp -d` | Three Bash Core test suites create `/tmp/tmp.*` directories without `trap ... EXIT` or `rm -rf` cleanup, leaking temp artifacts on every execution. | Added `_CLEANUP_DIRS` + `trap 'rm -rf ...' EXIT` handlers to all 3 Bash test files. **Verified PASS.** |
| `TCQ-05` | `MEDIUM` | 100% | `run_tests.sh:96-152` | `run_js`, `run_sh`, `--families` | `run_js` and `run_sh` deleted `$tmp_out` on failure without printing failure diagnostics to stdout/stderr, and `--families` skipped all 8 JS family test files (`Canvas`, `Canvas_Flow`, `Gaming_Editors`). | Added `tail -n 30 "$tmp_out"` on JS/SH failures, implemented `run_js_families()`, and wired `run_js` + `run_js_families` into `--families`. **Verified PASS.** |

---

## 3. Deep Trace Details

### `TCQ-01` (`HIGH`, 100%) - Hidden Failing Test in `Lib_JS/Canvas/tests/test_canvas_core.js`
- **Call / Data-Flow Chain:** `run_tests.sh (--all / --families)` -> `run_js()` -> loops only `Lib_JS/Core/tests/test_*.js` -> never invokes `Lib_JS/Canvas/tests/test_canvas_core.js` -> `test_canvas_core.js:19` (`assert.strictEqual(CanvasCore.VERSION, '1.1.0')`) vs `Lib_JS/Canvas/lib_bejson_canvas_core.js:1127` (`VERSION: '1.2.0'`).
- **Root Cause & Trigger Condition:** `lib_bejson_canvas_core.js` was bumped to `1.2.0` (snap-to-grid view preference release), leaving `test_canvas_core.js:19` asserting `'1.1.0'`. Because `run_tests.sh` omitted non-Core JS families, the suite reported green while `Canvas` failed on direct execution.
- **Blast Radius:** Any regression in `Lib_JS/Canvas`, `Lib_JS/Canvas_Flow`, or `Lib_JS/Gaming_Editors` (8 test suites) could ship silently through CI/local test runs.
- **Exact Remediation:** Updated `Lib_JS/Canvas/tests/test_canvas_core.js:19` to `'1.2.0'` and added `run_js_families()` to `run_tests.sh --families`.

### `TCQ-02` (`HIGH`, 98%) - Zero Direct Unit Tests for `bejson_path_guard`
- **Call / Data-Flow Chain:** `Lib_PY/Core/lib_bejson_Core_bejson_path_guard.py` (`bejson_safe_join`, `_bejson_mfdb_escapes_root`, `safe_extract_zip`), `Lib_JS/Core/lib_bejson_Core_bejson_path_guard.js` (`bejson_path_guard_is_within_root`, `bejson_path_guard_resolve_confined`), `Lib_SH/Core/lib_bejson_Core_bejson_path_guard.sh` (`bejson_path_guard_is_within_root`) -> zero direct test imports in `Lib_{PY,JS,TS,SH}/Core/tests/`.
- **Root Cause & Trigger Condition:** Path-confinement helpers were exercised only incidentally by higher-level MFDB tests, leaving symlink escapes, null-byte injection, absolute path rejection, and zip-slip paths untested directly.
- **Blast Radius:** Silent regressions in root confinement could permit arbitrary file read/write outside database or extraction roots.
- **Exact Remediation:** Added `Lib_PY/Core/tests/test_path_guard_suite.py`, `Lib_JS/Core/tests/test_path_guard_and_upgrade.js`, and `Lib_SH/Core/tests/test_path_guard_and_upgrade.sh` exercising confined paths, `..` traversal, absolute paths, null bytes, symlinks outside root, and zip-slip archives.

### `TCQ-03` (`HIGH`, 98%) - Zero Automated Tests for JS and Bash `bejson_upgrade`
- **Call / Data-Flow Chain:** `Lib_JS/Core/lib_bejson_Core_bejson_upgrade.js` and `Lib_SH/Core/lib_bejson_Core_bejson_upgrade.sh` -> zero test files in `Lib_JS/Core/tests/` or `Lib_SH/Core/tests/` imported or sourced them.
- **Root Cause & Trigger Condition:** Only `Lib_PY/Core/tests/test_legacy_104db_and_upgrade_suite.py` tested `bejson_upgrade`; JS and SH upgrade helpers were unexercised.
- **Blast Radius:** Format-conversion bugs (such as misplacing `record_uuid` at column `0` instead of column `1` on `104db -> 105db`) went undetected in JS and SH.
- **Exact Remediation:** Added behavioral round-trip and validator-backed tests for `104 -> 105`, `104db -> 105db`, and `104db -> 105SF` in `Lib_JS/Core/tests/test_path_guard_and_upgrade.js` and `Lib_SH/Core/tests/test_path_guard_and_upgrade.sh`.

### `TCQ-04` (`MEDIUM`, 100%) - Temp-Directory Leaks in 3 Bash Core Test Suites
- **Call / Data-Flow Chain:** `test_adversarial_remediation.sh:44` (`DIR="$(mktemp -d)"`), `test_phase6_ref_integrity.sh:44,111` (`DIR="$(mktemp -d)"`), `test_validator_types.sh:14` (`T="$(mktemp -d)"`) -> no `trap` or `rm -rf` -> `/tmp/tmp.*` directories remain after exit.
- **Root Cause & Trigger Condition:** Missing `EXIT` trap cleanup in shell test harnesses.
- **Blast Radius:** Repeated local or CI runs accumulate orphaned temp directories in `/tmp`.
- **Exact Remediation:** Registered every created `mktemp -d` directory in `_CLEANUP_DIRS` with `trap 'rm -rf "${_CLEANUP_DIRS[@]:-}"' EXIT` (and `trap 'rm -rf "$T"' EXIT` in `test_validator_types.sh`).

### `TCQ-05` (`MEDIUM`, 100%) - `run_tests.sh` Failure-Log Suppression and Missing JS Families
- **Call / Data-Flow Chain:** `run_tests.sh:105-109` (`run_js`) and `run_tests.sh:128-132` (`run_sh`) redirect output to `$tmp_out`, record to log, and immediately `rm -f "$tmp_out"` without printing failure details; `run_tests.sh:142` (`--families`) runs only `run_py_core && run_py_families`.
- **Root Cause & Trigger Condition:** Incomplete parity between `run_py_core` and `run_js`/`run_sh`, plus no `run_js_families` function.
- **Blast Radius:** Slow failure triage on JS/SH regressions and complete blind spot for non-Core JS families.
- **Exact Remediation:** Added `tail -n 30 "$tmp_out"` on JS/SH failure branches, implemented `run_js_families()`, and updated `--families` to run `run_py_core && run_py_families && run_js && run_js_families`.

---

## 4. Checked & Clean (Negative Evidence & Filtered False Positives)

- **Python Core (`Lib_PY/Core/tests/` - 15 suites):** All 15 suites pass; `test_sf_full_spectrum_suite.py` (22 tests), `test_105_104_parity_suite.py`, `test_mfdb_spec_levels_suite.py`, `test_error_governance_and_ledger_parity.py`, and `test_legacy_104db_and_upgrade_suite.py` exercise real production code paths without mock tautologies.
- **Mock Quality (`Lib_PY/Playwright/tests/test_playwright_recipes.py:67-140`):** Inspected all 5 `patch()` usages; 4 use `wraps=validate_bejson` / `wraps=bejson_core_get_field_map` / `wraps=validate_playwright_action_list` (real execution + order verification) and 1 isolates browser launch while asserting real file export and validation. Clean.
- **False-Positive AST Hits Filtered Out:**
  - `Lib_PY/AI_Core/tests/test_ai_gateway_prototypes.py:586` (`test_arithmetic_handler`): nested tool callback inside a full integration test, not a test method.
  - `Lib_PY/Tax_Scaffolds/tests/test_scaffold.py:135` (`test_reserve_after_bind_keeps_trailing_block`): delegates assertions to `self.ok()` on `Base`.
- **Conditional Skips (`5` total across 50 Python test files):** All 5 skips (`Browser` live Chromium gate, `CMS` optional Flask/symlink checks, `Gaming_Editors` external template asset layer) are explicit environment guards with clear skip reasons; no tests are unconditionally skipped or xfailed.
- **Non-Core JS Families (`Lib_JS/Canvas`, `Lib_JS/Canvas_Flow`, `Lib_JS/Gaming_Editors`):** All 8 test files verified passing after `TCQ-01` fix.
- **Note on TypeScript Execution (`NEEDS_VERIFICATION` for runtime `tsc`):** `tsc` is not installed in this VM environment, so `Lib_TS/Core/tests/*.ts` could not be compiled/executed at runtime; static export parity (`81/81` `E_*` constants) and `tools/compile_core.py --lang ts` bundling (`22` modules) passed cleanly.

---

## 5. Verification Commands

```bash
# 1. Run full Core suite (PY 15/15, JS 12/12, SH 11/11)
BASH_ENV="" bash ./run_tests.sh --all

# 2. Run full Family suite (PY Core 15/15, PY Families 19/19, JS Core 12/12, JS Families 8/8)
BASH_ENV="" bash ./run_tests.sh --families

# 3. Verify newly added security & upgrade suites directly
python3 Lib_PY/Core/tests/test_path_guard_suite.py
node Lib_JS/Core/tests/test_path_guard_and_upgrade.js
BASH_ENV="" bash Lib_SH/Core/tests/test_path_guard_and_upgrade.sh

# 4. Verify Canvas core regression fix directly
node Lib_JS/Canvas/tests/test_canvas_core.js
```
