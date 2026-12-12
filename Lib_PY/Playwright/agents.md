# Playwright Library (`libraries_105/Lib_PY/Playwright`)

## Companion Tooling & Development Directory
- **Tools Root:** `/storage/emulated/0/Admin/Dev/Repos/Playwright_Tools/`
- **Tools Rules:** `/storage/emulated/0/Admin/Dev/Repos/Playwright_Tools/agents.md`
- External Playwright tools (`Playwright_Debugger`, `Playwright_Recon_Tool`), shared library dependency copies (`Playwright_Tools/lib/`), and library development test tools live in `/storage/emulated/0/Admin/Dev/Repos/Playwright_Tools/`. Consult its `agents.md` when developing, testing, or syncing Playwright tooling.

## Architecture & Governance Rules
- Make sure all Playwright libs are restructured around the recent recon additions; there are no external dependencies so there is nothing to break. Refactor the other non-recon libs entirely if needed (when completed, erase this restructuring instruction).
- These four libraries are the core foundation that Playwright should be factored around:
  - `lib_bejson_Playwright_recon_core.py`
  - `lib_bejson_Playwright_recon_schemas.py`
  - `lib_bejson_Playwright_recon_validator.py`
  - `lib_bejson_Playwright_playwright_errors.py`
- The workflow involves recon to collect domain data, then automation. The system is under development and should integrate all Playwright systems into reusable libraries + external tooling in `/storage/emulated/0/Admin/Dev/Repos/Playwright_Tools/`.
- **Do not alter validators or cores without permission.**
- **Write Playwright schemas with core and validate before writing.**
- **Ask before building new core schemas.**
