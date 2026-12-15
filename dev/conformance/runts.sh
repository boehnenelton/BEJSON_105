#!/usr/bin/env bash
# usage: runts.sh <Lib_TS/Core dir> <outdir>
# Compiles (strict, zero external @types/node dependency) index.ts + tests to outdir and runs every test.
set -euo pipefail
CORE="$1"
OUT="$2"
rm -rf "$OUT"
mkdir -p "$OUT"
cd "$CORE" || exit 1
tsc --project tsconfig.json --outDir "$OUT"
fail=0
for f in "$OUT"/tests/*.js; do
  [ -f "$f" ] || continue
  if (cd "$OUT/tests" && timeout 120 node "$f"); then
    echo "PASS: $(basename "$f")"
  else
    echo "FAIL: $(basename "$f")" >&2
    fail=$((fail + 1))
  fi
done
exit "$fail"
