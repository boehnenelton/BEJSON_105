# Playwright Library (`libraries_105/Lib_PY/Playwright`)

- **Domains:** `[global, libraries_105, data_bejson, python, document]`
- **Updated:** `2026-12-28`

## Companion Tooling & Development Directory
- **Tools Root:** `/storage/emulated/0/Admin/Dev/Repos/Playwright_Tools/`
- **Tools Rules:** `/storage/emulated/0/Admin/Dev/Repos/Playwright_Tools/agents.md`
- **Parity Test:** `/storage/emulated/0/Admin/Dev/Repos/Playwright_Tools/tests/test_lib_sync_drift.py` (verifies SHA-256 byte-for-byte parity between `libraries_105/Lib_PY/{Core,Browser,Playwright}/` and both `Playwright_Tools/lib/` and `Playwright_Recon_Tool/lib/`).
- External tools (`Playwright_Debugger`, `Playwright_Recon_Tool`, `playwright_monitor`) live in `/storage/emulated/0/Admin/Dev/Repos/Playwright_Tools/`. `Playwright_Debugger` sources directly from shared `Playwright_Tools/lib/`.

## Current Module Architecture

1. **Action List / Playbook Wrapper Stack (`105a`, wraps `Lib_PY/Browser/`):**
   - `lib_bejson_Playwright_playwright_errors.py` — re-exports `Browser` error codes (`0`, `601–606`) and adds Recon codes (`607–610`).
   - `lib_bejson_Playwright_playwright_schemas.py` — alias wrapper over `lib_bejson_Browser_browser_schemas.py`.
   - `lib_bejson_Playwright_playwright_validator.py` — two-tier validator (Tier 1: domain semantic checks via O(1) field map; Tier 2: Core `validate_bejson()` + `bejson_core_verify_105_integrity()`). Matches `lib_bejson_Browser_browser_validator.py` (`v1.1.0`).
   - `lib_bejson_Playwright_playwright_core.py` — re-exports `Browser` runner + adds `playwright_core_validate_or_raise()` and `playwright_core_write_validated()` (locked atomic write + post-write re-validation).
   - `lib_bejson_Playwright_playwright_recipes.py` — recipe JSON/file I/O, runner delegation, and `105SF` recon-to-`105a` recipe conversion.

2. **Recon Stack (`105SF`, standalone):**
   - `lib_bejson_Playwright_recon_schemas.py` — `105SF` recon blueprint factories.
   - `lib_bejson_Playwright_recon_validator.py` — `105SF` recon blueprint validator + `recon_write_validated()`.
   - `lib_bejson_Playwright_recon_core.py` — HTML/ARIA/Playwright scanner, URL log redaction, and ZIP bundle packager.

3. **Workflow Sub-Modules (`105a`):**
   - `lib_bejson_Playwright_promo_{schemas,validator,core}.py` — campaign ledger, metrics, purpose-law title validation, and channel recipe export.
   - `lib_bejson_Playwright_hackernews.py` — Hacker News submission validation, draft export/import, and submit recipe builder/launcher.

4. **Exemplar Generator:**
   - `generate_bejson_105_playwright.py` — thin delegating shim pointing to canonical `Lib_PY/Browser/generate_bejson_105_playwright.py` (`logging` only, O(1) field map, zero `print()`).

## Test Commands
- Offline suites (standalone, `PYTHONDONTWRITEBYTECODE=1`): `python3 -B tests/test_*.py` (all pass without custom `PYTHONPATH`).
- Live Termux Chromium E2E suite (4 gated tests in `Lib_PY/Browser/tests/test_lib_bejson_Browser_core.py`): `BEJSON_RUN_LIVE_BROWSER=1 PYTHONDONTWRITEBYTECODE=1 python3 -B ../Browser/tests/test_lib_bejson_Browser_core.py -v`.
- Vendored parity check: `PYTHONDONTWRITEBYTECODE=1 python3 -B /storage/emulated/0/Admin/Dev/Repos/Playwright_Tools/tests/test_lib_sync_drift.py`.

## Governance Rules
- **Do not alter validators or cores without explicit user permission.**
- **Write Playwright schemas through the validated core writer (`playwright_core_write_validated` / `recon_write_validated` / `PlaywrightActionList.save`).**
- **Ask before building new core schemas.**
- **Keep `Playwright_Tools/lib/` and `Playwright_Recon_Tool/lib/` byte-for-byte synced** with `libraries_105/Lib_PY/{Core,Browser,Playwright}/` after any authorized change, and run `Playwright_Tools/tests/test_lib_sync_drift.py`.
- **Maintain `POL-CRED-002` headers** (`VERSION`, `Domains: [...]`, `RELATIONAL_ID`) across all `.py` files and tests.
- **Keep Tier 1 / Tier 2 validation order aligned** (domain semantics first, Core second) across `Browser` and `Playwright` validators.
