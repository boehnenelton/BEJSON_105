# libraries_105 Test Results

**Command:** `PYTHONDONTWRITEBYTECODE=1 bash run_tests.sh --all`
**Status:** PASS (`exit code 0`)
**Date (UTC):** 2026-12-15

## Summary

| Suite | Suites / Gates | Cases / Checks | Passed | Failed |
|---|---:|---:|---:|---:|
| Python Core | 18 suites | 336 cases | 18 suites (336 cases) | 0 |
| JavaScript Core | 10 suites | 45 cases | 10 suites (45 cases) | 0 |
| TypeScript Core | 9 suites | 130 cases | 9 suites (130 cases) | 0 |
| Bash Core | 9 suites | 82 cases | 9 suites (82 cases) | 0 |
| 4-Language Conformance & Registry Gates | 3 gates | 75 checks | 3 gates (75 checks) | 0 |

## Conformance & Registry Gates

- `tools/run_parity_corpus.py`: **73/73** cases passed across PY/JS/TS/SH (`P2: 3/3`, `P3: 11/11`, `P4: 41/41`, `P5: 4/4`, `P6: 4/4`, `P7: 8/8`, `P8: 2/2`)
- `tools/gen_parity_constants.py --check`: **81** Core error constants + `knownVersions` + `fk_on_delete` verified across PY/JS/TS/SH (hash `8a78bf306731`)
- `tools/module_matrix.py`: **13** `PARITY_4WAY` modules verified (`bejson_parse` `EXCLUDED(2027-06-30)`)

## Logs & Reports

- `dev/metrics/parity_report.105a.bejson`
- `dev/metrics/logs/results_py.log`
- `dev/metrics/logs/results_js.log`
- `dev/metrics/logs/results_ts.log`
- `dev/metrics/logs/results_sh.log`
- `dev/metrics/logs/results_conformance.log`
