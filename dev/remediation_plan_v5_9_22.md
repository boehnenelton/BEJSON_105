# `libraries_105` — Deduplicated Audit Verification & Phased Remediation Plan

- **Target Repository**: `/storage/emulated/0/Admin/Libraries/libraries_105`
- **Baseline Audited**: `v5.9.21` · `PKG133` · `Versioned_UUID: 4c0995e1-b675-4746-8359-42c12a5f4aa7`
- **Target Release**: `v5.9.22` · `PKG134`
- **Date**: `2026-11-24`
- **Author**: Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
- **License**: `PolyForm-Noncommercial-1.0.0`

---

## 1. Executive Summary & Audit Reconciliation

Two independent audit reports were reconciled and verified directly against the live disk tree at `/storage/emulated/0/Admin/Libraries/libraries_105`:
1. **Audit 1 (Full-Spectrum Container Audit — PKG126, 2026-11-21)**: 18 findings (`H1–H4`, `M1–M8`, `L1–L6`).
2. **Audit 2 (Current Issues & Defects Audit — PKG133, 2026-11-23)**: 18 findings (`AUD-001` through `AUD-018`).

### 1.1 Items From Audit 1 Already Resolved on Disk (Between PKG126 and PKG133)

Before planning work, every claim was tested against the live `v5.9.21 / PKG133` filesystem. The following **7 findings from Audit 1 are already fixed** and require no further edits:

| Audit 1 ID | Claim Summary | Live Disk Verification (`PKG133`) | Status |
|---|---|---|---|
| **A1-H1** | `AI_Core` `context_bubble` 3.0.0 imports missing functions from `core_bridge.py` | `lib_bejson_AI_Core_core_bridge.py` now exports `core_atomic_write_json` and all 15 bridge symbols. | **FIXED** |
| **A1-H2** | `Automation` `automation_framework_registry.105a.bejson` declares `record_uuid` in `Fields` | Registry now has 5 `Fields` (no explicit `record_uuid`) and 6-cell rows (implicit col-0 UUID). | **FIXED** |
| **A1-M1** | `Browser` family missing from changelog and project tracker | Backfilled in PKG127–PKG133 changelog and `bejson_project.json`. | **FIXED** |
| **A1-M2** | `Gaming_Editors` `test_template_catalog_resolution` fails out of the box | `python3 Lib_PY/Gaming_Editors/tests/test_gaming_editors.py` passes `7/7 OK`. | **FIXED** |
| **A1-M3** | `benchmark_runs.105.bejson` declares `record_uuid` in `Fields` and invalid `"float"` type | `record_uuid` removed from `Fields`; passes schema check. | **FIXED** |
| **A1-M4** | `test_workflow_state_engine.py` crashes on missing engine module | Suite now runs with skip guards (`Ran 4 tests, OK (skipped=4)`). | **FIXED** |
| **A1-L5** | Missing root `LICENSE` and `.gitignore` | Both `/LICENSE` (`PolyForm-Noncommercial-1.0.0`) and `/.gitignore` are present at repo root. | **FIXED** |

---

## 2. Deduplicated Master Defect Ledger (Verified Live on Disk)

After filtering out the 7 already-resolved Audit 1 items and merging overlapping claims between Audit 1 and Audit 2, **18 unique, verified live defects** remain (`REM-001` through `REM-018`):

| Rem ID | Merged Audit IDs | Severity | Domain | Verified Live Evidence on Disk (`PKG133`) |
|---|---|---|---|---|
| **REM-001** | `AUD-001`, `A1-M8` | **CRITICAL** | Security (`exec`/`eval`) | `Automation/lib_bejson_Automation_automation_core.py` (L340 `exec`, L367 `eval`) and `AI_Extensions/lib_bejson_AI_Extensions_profile_runtime.py` (L281 `exec(compile(...))`) execute dynamic payloads in-process. |
| **REM-002** | `AUD-002` | **CRITICAL** | Broken Family (`Modern_Agent`) | `Lib_PY/Modern_Agent/` (53 `.py` files): 129 occurrences of broken `from agent_core...` imports across 40 files, lowercase `lib_bejson_modern_agent_*` filenames, 0 tests, 43 missing `RELATIONAL_ID` headers, and duplicated Core primitives (`atomic_writer`, `row_digest`, `sanitizer`). |
| **REM-003** | `AUD-003`, `A1-H3` | **CRITICAL** | Error Registry Collisions | Direct numeric collision on `520–525` (`Gaming_Editors` vs. `Modern_Agent`), `EBook` comment range `480–509` overlaps `Lists`/`Graphics`, CLI `EXIT_*` constants (`0, 1, 10, 20, 30`) in `Job`/`Modern_Agent` and `VERSION = 3` in `Standards_errors.py` collide with `Core` error codes, and directive §9 / `AGENTS.MD` §6.9 table is out of sync. |
| **REM-004** | `AUD-004` | **HIGH** | Concurrency & `fsync` Durability | `0` Python files use OS-level `fcntl.flock`; only 8 Python files call `os.fsync()`; parent directories are not `fsync`'d after `os.replace()`; `0` `fsync` calls in `Lib_JS/Core`, `Lib_TS/Core`, and `Lib_SH/Core`. |
| **REM-005** | `AUD-005` | **HIGH** | Polyglot Path Confinement | `bejson_path_guard` exists only in `Lib_PY/Core`; `Lib_JS/Core`, `Lib_TS/Core`, and `Lib_SH/Core` lack standalone `bejson_path_guard` modules and uniform MFDB root-escape enforcement. |
| **REM-006** | `AUD-006`, `AUD-017` | **HIGH** | Core Polyglot Parity & Naming | Missing cross-language Core ports (`bejson_upgrade`, `bejson_env`, `bejson_path_guard`, `bejson_state`, `bejson_104db_parser`), `bejson_secure_zip.js` orphan in JS Core, TS plural filenames (`bejson_validators.ts`, `mfdb_validators.ts`), missing standalone `bejson_errors.ts`, and redundant `bejson_bejson.js`. |
| **REM-007** | `AUD-007` | **HIGH** | MFDB Crash Consistency | `Lib_PY/Core/lib_bejson_Core_mfdb_core.py` uses in-memory `_mfdb_snapshot_files` rollback; SIGKILL mid-cascade leaves multi-entity mutations partially applied with no on-disk journal recovery. |
| **REM-008** | `AUD-008` | **HIGH** | Zero-Test Families | `Lib_PY/Modern_Agent` (0 tests), `Lib_PY/EBook` (0 tests), and `Lib_PY/Index` (0 tests) ship without unit test suites (`Lib_JS/Graphics` has 1 test file; expand coverage). |
| **REM-009** | `AUD-009`, `AUD-018` | **HIGH** | Core Separation of Concerns | `Lib_PY/Core` and `Lib_SH/Core` embed showcase demos (`*_demo.py`, `bash_*_demo.sh`), Flask web apps (`Doc_Chunker_Flask.py`, `bejson_server.py`), and `app.js` directly inside Core; `Doc_Chunker.py` contains a bare `except:` block. |
| **REM-010** | `AUD-010`, `A1-L3` | **MEDIUM** | Hardcoded Device Paths | 10 non-test files hardcode `/storage/emulated/0` or `/data/data/com.termux` (`Automation_automation_core.py`, `BEHTML_bootstrap.py`, `Graphics_graphics_canvas_templates.py`, `Index_core.py` fallback to `libraries_104`, `AI_Core_validator.py`, `definitions.template.py`, `bash_statement_demo.sh`). |
| **REM-011** | `AUD-011`, `A1-M6` | **MEDIUM** | Header & Provenance Governance | 43 `lib_bejson_*` files lack `RELATIONAL_ID`; 78 lack `Release_Version`; non-UUIDv4 fabricated RIDs in `EBook`, `Gaming_Editors`, `Graphics/diagram_loader`; duplicate RIDs in copied metrics tests; 6 showcase files carry `Module Purpose: Version: 2.0.3`. |
| **REM-012** | `AUD-012`, `A1-H4`, `A1-L6` | **MEDIUM** | Ledger Dogfooding & Accuracy | All 7 ledger files in `BEJSON/data/*.bejson` are Format `104` instead of `105`; `errors.bejson` misses 8 families and records `E_AI_*` instead of `ERR_AI_*`; `families.bejson` misses newer families; `metadata.bejson` AI_Core version drift. |
| **REM-013** | `AUD-013`, `A1-M5`, `A1-L1`, `A1-L2` | **MEDIUM** | Repository & Container Hygiene | 268 `.pyc` files and `.pytest_cache/` on disk; root working files (`new family pitch.md`, `remediate.md`, `audit.md`, `PROGRESS_AI_CORE.md`, `ABOUT.txt` duplicating `ABOUT.md`); uppercase `AGENTS.MD` vs `AGENTS.md`; `dev/audit nov 21.txt` space in filename. |
| **REM-014** | `AUD-014`, `A1-L4` | **MEDIUM** | Documentation & Image Drift | 13 of 16 image references in `README.md` point to missing `images/...` files; crash-course V3 cites stale `mfdb_core 3.1.0` and `fk_target_field_uuid`. |
| **REM-015** | `AUD-015`, `A1-M7` | **MEDIUM** | Optional Dependency Boundaries | Third-party imports (`rich`, `flask`, `playwright`, `PIL`, `art`, `plotext`, `blessed`, `questionary`) inside library modules lack uniform lazy-import/fallback boundaries and explicit documentation in `AGENTS.md`; `Browser` tests need headless/dependency timeout & skip guards. |
| **REM-016** | `AUD-016`, `A1-L4` | **MEDIUM** | Deprecated Family Quarantine | `Taxonomies` and `Tax_Scaffolds` are superseded by `Standardized_Entities` but remain in active `Lib_PY/` without deprecation warnings or quarantine notes in `AGENTS.md` §8 and `families.bejson`. |
| **REM-017** | `AUD-006` (Sub-family) | **LOW** | Sub-Family Parity (`Canvas` / `Gaming_Editors`) | `Lib_PY/Canvas` lags `Lib_JS/Canvas` v1.1.0 (`canvasMode` 0/1/2 schema parity); `Lib_JS/Gaming_Editors` lacks parity helpers from `Lib_PY/Gaming_Editors`. |
| **REM-018** | Downstream Sync | **HIGH** | Downstream Propagation | Propagate remediated `libraries_105` modules downstream to active consumer repositories (`Modern_Agent`, `Shadow_Link_Awakening`, `$CHUNKED_LIBRARIES/105/`, and `~/staged/audit/`). |

---

## 3. Phased Remediation Execution Plan

```mermaid
flowchart TD
    P1["Phase 1: Critical Security & Error Registry De-Collision (REM-001, REM-003)"] --> P2["Phase 2: Modern_Agent Subsystem Rehabilitation (REM-002)"]
    P2 --> P3["Phase 3: Core Concurrency, Durability, Crash-Journal & Polyglot Parity (REM-004, REM-005, REM-006, REM-007)"]
    P3 --> P4["Phase 4: Core Separation of Concerns, Portability & Dependency Guards (REM-009, REM-010, REM-015, REM-016)"]
    P4 --> P5["Phase 5: Header Governance, Format 105 Ledger Upgrade & Unit Tests (REM-008, REM-011, REM-012, REM-017)"]
    P5 --> P6["Phase 6: Repo Hygiene, Docs Fix, Package Bump (PKG134) & Downstream Sync (REM-013, REM-014, REM-018)"]
```

### Phase 1: Critical Security & Error Registry De-Collision (`REM-001`, `REM-003`)
1. **Eliminate Live `exec()` / `eval()` (`REM-001`)**:
   - In [`lib_bejson_Automation_automation_core.py`](file:///storage/emulated/0/Admin/Libraries/libraries_105/Lib_PY/Automation/lib_bejson_Automation_automation_core.py):
     - Replace `eval(expr, ...)` at line 367 with a deterministic `ast.parse(expr, mode="eval")` safe AST walker allowing only boolean operators (`And`, `Or`, `Not`), comparisons (`Eq`, `NotEq`, `Lt`, `LtE`, `Gt`, `GtE`, `In`, `NotIn`, `Is`, `IsNot`), literals (`Constant`), and subscript/name lookups on `ctx` without attribute traversal (`ast.Attribute` and `ast.Call` strictly rejected).
     - Replace raw `exec(payload, ...)` at line 340 with a declarative registered action handler dispatch table (supporting safe state transitions and key assignments) while rejecting arbitrary code strings unless an explicit SHA-256 verified callable is registered.
   - In [`lib_bejson_AI_Extensions_profile_runtime.py`](file:///storage/emulated/0/Admin/Libraries/libraries_105/Lib_PY/AI_Extensions/lib_bejson_AI_Extensions_profile_runtime.py):
     - Remove `exec(compile(payload["code"], ...))` at line 281; replace with declarative regex/JSON-path/key-value extraction rules and SHA-256 verified plugin module loaders.
2. **Error Registry De-Collision & Governance Unification (`REM-003`)**:
   - Reassign `Gaming_Editors` error range from `520–539` (which collided with `Modern_Agent` `520–579`) to dedicated range **`630–649`** across both `Lib_PY/Gaming_Editors/lib_bejson_Gaming_Editors_errors.py` and `Lib_JS/Gaming_Editors/lib_bejson_Gaming_Editors_errors.js`.
   - Narrow `EBook` declared comment range from `480–509` to **`480–489`** ( leaving `490–499` for `Lists` and `500–519` for `Graphics`).
   - Prefix/separate CLI process exit codes (`EXIT_OK = 0`, `EXIT_RUNTIME_FAILURE = 1`, etc.) in `Job` and `Modern_Agent` into an explicit `CLI_EXIT_CODES` dictionary/enum so error-registry scanners never confuse process exit statuses with `E_*` BEJSON error codes (`100+`).
   - Rename `VERSION = 3` in `Lib_PY/Standards/lib_bejson_Standards_errors.py` to `STANDARDS_ERROR_SCHEMA_REV = "3.0.0"` (string metadata, not integer error constant).
   - Add dedicated `lib_bejson_<Family>_errors.py` registries for families missing them (`CMS`, `Metrics`, `Automation`, `Browser`, `Index`, `AI_Extensions`, `Standardized_Entities`) and update `AGENTS.md` §6.9 + `Libraries_105_Agent_Directive` §9 ownership table.

### Phase 2: `Lib_PY/Modern_Agent` Subsystem Rehabilitation (`REM-002`)
1. **Normalize Naming & Package Structure**:
   - Rename lowercase `lib_bejson_modern_agent_*.py` files to canonical `lib_bejson_Modern_Agent_*.py` (or provide backward-compatible re-export shims if required by subpackages) and wire internal package imports so all 129 `from agent_core...` imports resolve cleanly via `Lib_PY.Modern_Agent` / relative package imports without requiring an external `agent_core` root package.
2. **Delegate Primitives to `Lib_PY/Core`**:
   - Refactor `Modern_Agent/primitives/` (`atomic_writer`, `row_digest`, `entity_documents`, `sanitizer`) to delegate directly to `Lib_PY/Core` (`bejson_core_atomic_write`, `bejson_core_compute_row_digest`, `bejson_validator`, `bejson_path_guard`).
3. **Provenance Headers & Unit Test Suite**:
   - Stamp canonical 6-field provenance headers with fresh UUIDv4 `RELATIONAL_ID` and `Release_Version: 301` across all 53 files.
   - Port/add the automated unit test suite under `Lib_PY/Modern_Agent/tests/test_modern_agent.py` verifying imports, error codes (`520–579`), session state machine, and Core primitive delegation.

### Phase 3: Core Concurrency, Durability, Crash-Journal & Polyglot Parity (`REM-004`, `REM-005`, `REM-006`, `REM-007`)
1. **OS-Level File Locking & Directory `fsync` (`REM-004`)**:
   - Upgrade `ResilientPIDLock` / `TwoTierPathLock` in `Lib_PY/Core/lib_bejson_Core_bejson_core.py` to acquire OS-level advisory locks (`fcntl.flock(fd, fcntl.LOCK_EX)`) alongside the lockfile, and add parent-directory `os.fsync(dir_fd)` after `os.replace()` across all atomic write helpers.
   - Add `fs.fsyncSync(fd)` before `fs.renameSync` in `Lib_JS/Core/lib_bejson_Core_bejson_core.js` and `Lib_TS/Core/lib_bejson_Core_bejson_core.ts`, and `sync` in `Lib_SH/Core/lib_bejson_Core_bejson_core.sh`.
2. **Crash-Safe Multi-File MFDB Write-Ahead Rollback Journal (`REM-007`)**:
   - Enhance `Lib_PY/Core/lib_bejson_Core_mfdb_core.py` so multi-entity cascade operations write an on-disk `.mfdb_tx_journal.json` backup of pre-image files before mutating entities, automatically recovering incomplete transactions on open/validate if a prior process was killed mid-cascade, and unlinking the journal only after the manifest `os.replace()` + `fsync()` completes.
3. **Polyglot `bejson_path_guard` & Core Module Parity (`REM-005`, `REM-006`)**:
   - Implement standalone `lib_bejson_Core_bejson_path_guard.{js,ts,sh}` in `Lib_JS/Core`, `Lib_TS/Core`, and `Lib_SH/Core` and wire path confinement into all MFDB manifest/entity loaders.
   - Implement missing cross-language Core parity modules (`bejson_env`, `bejson_upgrade`, `bejson_state`, `bejson_104db_parser`) or canonical wrappers across JS/TS/SH.
   - Normalize TS/JS Core filenames: create singular `lib_bejson_Core_bejson_validator.ts`, `lib_bejson_Core_mfdb_validator.ts`, standalone `lib_bejson_Core_bejson_errors.ts` (keeping re-exports in the plural files so existing imports never break), and relocate `bejson_secure_zip.js` / `bejson_bejson.js` shim cleanly.

### Phase 4: Core Separation of Concerns, Portability & Dependency Guards (`REM-009`, `REM-010`, `REM-015`, `REM-016`)
1. **Relocate Demos & App Servers Out of Core (`REM-009`, `AUD-018`)**:
   - Move showcase demos (`*_demo.py`, `showcase_master.py`, `gemini_showcase_intro.py`, `bash_*_demo.sh`), `bejson_server.py`, `app.js`, and `CLI_Doc_Chunker` out of `Lib_PY/Core/` and `Lib_SH/Core/` into `dev/demos/` and `dev/apps/` (leaving lightweight deprecation/import forwarders if referenced by existing test runners).
   - Replace the bare `except:` in `Doc_Chunker.py` with `except Exception as exc:`.
2. **Dynamic Path Resolution (`REM-010`)**:
   - Remove hardcoded `/storage/emulated/0` and `/data/data/com.termux` literals from `Automation_automation_core.py`, `BEHTML_bootstrap.py`, `Graphics_graphics_canvas_templates.py`, `Index_core.py` (fixing the stale `libraries_104` fallback to resolve relative to `$SCRIPT_PATH` / `libraries_105`), `AI_Core_validator.py`, `definitions.template.py`, and `bash_statement_demo.sh`, routing through `bejson_env` / `$DEFINITIONS_FILE`.
3. **Optional Dependency Boundaries & Deprecated Family Quarantine (`REM-015`, `REM-016`)**:
   - Wrap optional third-party imports (`rich`, `flask`, `playwright`, `PIL`, `art`, `plotext`, `blessed`, `questionary`) in guard blocks with stdlib fallbacks or deterministic domain error codes, and add `unittest.skipUnless` guards to `Browser` tests when headless browser execution is unavailable.
   - Mark `Taxonomies` and `Tax_Scaffolds` with explicit deprecation warnings pointing to `Standardized_Entities`, and document the deprecation in `AGENTS.md` §8 and `BEJSON/data/families.bejson`.

### Phase 5: Header Governance, Format 105 Ledger Upgrade & Missing Test Suites (`REM-008`, `REM-011`, `REM-012`, `REM-017`)
1. **100% Header & UUIDv4 `RELATIONAL_ID` Compliance (`REM-011`)**:
   - Run an automated header audit & stamp pass across all source files in `Lib_PY`, `Lib_JS`, `Lib_TS`, and `Lib_SH` to ensure every file has `Name`, `Description`, `Version`, `Release_Version: 301`, `Date Created`, `Author Credit` (`Elton Boehnen`), `License: PolyForm-Noncommercial-1.0.0`, and a unique valid UUIDv4 `RELATIONAL_ID` (replacing the 17 non-UUIDv4 ladders and deduplicating the 7 duplicate RID pairs).
2. **Upgrade `BEJSON/data/*.bejson` Ledgers to Format 105 (`REM-012`)**:
   - Upgrade all 7 repository tracking ledgers (`dependencies.bejson`, `errors.bejson`, `families.bejson`, `library_changes.bejson`, `metadata.bejson`, `schemas.bejson`, `templates.bejson`) and their `104a.mfdb.bejson` manifest from Format `104` to Format `105` (with col-0 `record_uuid` and `field_uuid`s).
   - Regenerate `errors.bejson` directly from live AST scan of all family error registries (fixing `ERR_AI_*` names and adding all missing families) and register all active families in `families.bejson`.
3. **Unit Test Suites for Untested Families (`REM-008`, `REM-017`)**:
   - Add automated unit test suites for `Lib_PY/EBook/tests/test_ebook.py`, `Lib_PY/Index/tests/test_index.py`, `Lib_PY/Modern_Agent/tests/test_modern_agent.py`, and expand `Lib_JS/Graphics/tests/`.
   - Align `Lib_PY/Canvas` schema helpers with `Lib_JS/Canvas` v1.1.0 (`canvasMode` 0/1/2 support).

### Phase 6: Repository Hygiene, Documentation Fixes, Versioning (`PKG134`) & Downstream Propagation (`REM-013`, `REM-014`, `REM-018`)
1. **Repository Hygiene (`REM-013`)**:
   - Purge all 268 `__pycache__/*.pyc` files and `.pytest_cache/` directories.
   - Move root working/audit scratch files (`new family pitch.md`, `remediate.md`, `audit.md`, `PROGRESS_AI_CORE.md`, `ABOUT.txt`) into `dev/archive/`, rename `dev/audit nov 21.txt` to `dev/archive/audit_2026_11_21.txt`, and standardize `AGENTS.md` casing.
2. **Documentation & README Assets (`REM-014`)**:
   - Generate or repair the SVG/PNG banner and diagram references in `README.md` so 0 broken image links remain, and update `docs/` crash-course version citations.
3. **Release Packaging (`v5.9.22-PKG134`) & Downstream Copy (`REM-018`)**:
   - Increment `bejson_project.json` to `Project_Version: 5.9.22`, `Package_Version: 134`, mint a new `Versioned_UUID`, and update `dev/change-log.md` and `BEJSON/data/library_changes.bejson`.
   - Execute full test verification across Python, Node/JS, TypeScript, and Bash suites + `validate_bejson` on all `.bejson` files.
   - Copy updated `libraries_105` downstream to:
     - `/storage/emulated/0/Admin/Libraries/Chunked_Libraries/105/` (via `library-chunker`)
     - Consumer repositories (`/storage/emulated/0/Admin/Dev/Repos/Modern_Agent/lib/` and `/storage/emulated/0/Admin/Dev/Repos/Shadow_Link_Awakening/src/lib/`)
     - Re-chunk all 3 targets via `/storage/emulated/0/Admin/Dev/Tools/CLI_Chunker_Standalone/CLI_Chunker.py` and refresh `~/staged/audit/`.
