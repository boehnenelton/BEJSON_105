# Lib_TS/BEHTML

TypeScript port of the BEHTML errors, core and validator (BEHTML 1.1.1, Release 320). Strict `tsc`, zero dependencies (ambient `node.d.ts` copied from Lib_TS/Core).

```
cd Lib_TS/BEHTML
tsc --project tsconfig.json                 # builds into .ts_build (git-ignore it)
node .ts_build/tests/test_parity.js         # 1,269 tests: 1,256 Python-generated fixtures + regressions
```

The test finds `Lib_JS/BEHTML/tests/parity_fixtures.json` by walking up from the compiled file or the cwd; set `BEHTML_PARITY_FIXTURES=/path/to/parity_fixtures.json` when compiling to a temp `--outDir`. Regenerate fixtures with `python3 Lib_PY/BEHTML/tests/gen_parity_fixtures.py`.

Python is the reference; JS and TS replay its fixtures. See `docs/BEHTML_RULEBOOK_PROPOSAL.md` (proposed, not enacted).
