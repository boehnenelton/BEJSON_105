#!/usr/bin/env bash
# tools/preflight.sh - Fail-closed 4-language toolchain preflight (EX_CONFIG = 78)
set -euo pipefail

ALLOW_MISSING=""
for arg in "$@"; do
  case "$arg" in
    --allow-missing=*) ALLOW_MISSING="${ALLOW_MISSING},${arg#--allow-missing=}," ;;
  esac
done

is_allowed() {
  local lang="$1"
  [[ "$ALLOW_MISSING" == *",$lang,"* ]]
}

check_cmd() {
  local cmd="$1" lang="$2"
  if ! command -v "$cmd" >/dev/null 2>&1; then
    if is_allowed "$lang"; then
      echo "SKIPPED: $cmd ($lang allowed missing)" >&2
      return 0
    fi
    echo "MISSING TOOLCHAIN: $cmd (required for $lang)" >&2
    exit 78
  fi
}

check_cmd python3 py
check_cmd node js
check_cmd tsc ts
check_cmd jq sh

if [[ "${BASH_VERSINFO[0]:-0}" -lt 4 ]]; then
  if is_allowed sh; then
    echo "SKIPPED: bash>=4 (sh allowed missing)" >&2
  else
    echo "MISSING TOOLCHAIN: bash>=4 required (found ${BASH_VERSION:-unknown})" >&2
    exit 78
  fi
fi

exit 0
