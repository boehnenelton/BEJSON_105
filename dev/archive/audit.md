libraries_105 — Current Issues & Defects Audit
Artifact Audited: libraries_105.zip (Project Version 5.9.21 · Package Version 133 · Versioned UUID 4c0995e1-b675-4746-8359-42c12a5f4aa7)
Scope: Strictly verified defects, security vulnerabilities, broken imports, error-code collisions, concurrency/durability holes, existing-module parity drift, governance/provenance mismatches, test coverage gaps, and packaging/documentation bugs currently present in libraries_105.zip.
1. Defect Scorecard
| Defect ID | Severity | Domain | Verified Issue | Affected Scope |
|---|---|---|---|---|
| AUD-001 | CRITICAL | Security | Live exec() and eval() against dynamic payloads | Lib_PY/Automation/lib_bejson_Automation_automation_core.py, Lib_PY/AI_Extensions/lib_bejson_AI_Extensions_profile_runtime.py |
| AUD-002 | CRITICAL | Broken Code | Modern_Agent has 114 broken agent_core imports, 0 tests, lowercase filenames, and duplicate Core primitives | Lib_PY/Modern_Agent/ (53 files, 5,115 LOC) |
| AUD-003 | CRITICAL | Error Registry | Direct numeric error-code collision (520–525) between two active Python families, plus exit-code/constant overlaps (0, 1, 3, 10, 20, 30) | Gaming_Editors vs. Modern_Agent; Core vs. Job / Standards |
| AUD-004 | HIGH | Concurrency | 0 files use OS-level file locking (fcntl/flock/msvcrt); only 8 Python files call fsync(); 0 fsync() calls in JS, TS, or Bash | Lib_PY/Core, Lib_JS/Core, Lib_TS/Core, Lib_SH/Core |
| AUD-005 | HIGH | Security | bejson_path_guard exists only in Python; JS, TS, and Bash MFDB loaders lack path confinement | Lib_JS/Core, Lib_TS/Core, Lib_SH/Core |
| AUD-006 | HIGH | Core Parity | Existing Core modules (bejson_upgrade, bejson_env, bejson_path_guard, bejson_state, bejson_secure_zip, bejson_104db_parser) are missing in 2–3 languages | All 4 Core runtimes |
| AUD-007 | HIGH | Reliability | Multi-file MFDB cascade writes use in-process snapshot rollback without crash-safe on-disk recovery | Lib_PY/Core/lib_bejson_Core_mfdb_core.py |
| AUD-008 | HIGH | Testing | Four production families ship with 0 automated tests (8,876 LOC untested) | Modern_Agent, EBook, Index, Lib_JS/Graphics |
| AUD-009 | HIGH | Architecture | Lib_PY/Core and Lib_SH/Core mix showcase demos, Flask servers, and app.js directly into the Core library tree | Lib_PY/Core/, Lib_SH/Core/ |
| AUD-010 | MEDIUM | Portability | 10 non-test files hardcode /storage/emulated, /data/data/com.termux, or /sdcard/ | Automation, BEHTML, Graphics, Index, Core, AI_Core, Lib_SH |
| AUD-011 | MEDIUM | Governance | 43 lib_bejson_* files lack RELATIONAL_ID; 78 lack Release_Version (remaining split between 300 and 301) | Modern_Agent and multiple Lib_PY families |
| AUD-012 | MEDIUM | Dogfooding | All 7 ledger files in BEJSON/data/*.bejson are still Format 104 inside libraries_105 | BEJSON/data/ |
| AUD-013 | MEDIUM | Hygiene | Release ZIP includes 268 .pyc files, .pytest_cache/, root scratch/audit files, duplicate ABOUT files, and uppercase AGENTS.MD | Repository root, __pycache__, dev/ |
| AUD-014 | MEDIUM | Docs | 13 of 16 image links in README.md point to files that do not exist in the archive | README.md |
| AUD-015 | MEDIUM | Dependencies | Third-party packages (rich, flask, playwright, PIL, art, plotext, blessed, questionary) imported inside library trees | Core, Browser, CMS, Graphics |
| AUD-016 | MEDIUM | Lifecycle | Deprecated Taxonomies and Tax_Scaffolds remain active on disk and in BEJSON/data/families.bejson | Lib_PY/Taxonomies/, Lib_PY/Tax_Scaffolds/ |
| AUD-017 | LOW | Naming | Core filename inconsistency (bejson_validators.ts plural, bejson_bejson.js, missing standalone bejson_errors.ts) | Lib_TS/Core, Lib_JS/Core |
| AUD-018 | LOW | Code Quality | Bare except: clause swallowing KeyboardInterrupt / SystemExit | Lib_PY/Core/cli/CLI_Doc_Chunker/Doc_Chunker.py |
2. Critical Security Defects
2.1 Live exec() and eval() Execution (AUD-001)
Although Lib_PY/Core/lib_bejson_Core_bejson_env.py and Lib_PY/AI_Core/lib_bejson_AI_Core_env_vault.py were previously remediated to remove exec(), two production modules still execute dynamic code strings directly:
 * Lib_PY/Automation/lib_bejson_Automation_automation_core.py:
   * Line 340 executes exec(payload, restricted_globals, local_scope).
   * Line 367 executes return bool(eval(expr, {"__builtins__": {}}, scope)).
   * Risk: In Python, {"__builtins__": {}} does not prevent sandbox escapes via object-hierarchy traversal (().__class__.__bases__[0].__subclasses__()).
   * Required Fix: Replace line 367 with a strict ast.parse(expr, mode='eval') boolean evaluator that rejects ast.Call, ast.Attribute, comprehensions, and underscore-prefixed identifiers. Replace line 340 with an allow-listed declarative action dispatcher.
 * Lib_PY/AI_Extensions/lib_bejson_AI_Extensions_profile_runtime.py:
   * Line 281 executes exec(compile(payload["code"], "<profile_parser>", "exec"), ns).
   * Risk: Regex pre-screening (e.g., line 87 checking r"\beval\s*\(") can be bypassed via getattr, chr(), or Unicode NFKC identifier normalization.
   * Required Fix: Remove in-process exec() on profile payloads; load parser hooks only from SHA-256 verified extension files or declarative extraction rules.
2.2 Missing Path Confinement Outside Python (AUD-005)
Lib_PY/Core/lib_bejson_Core_bejson_path_guard.py enforces path confinement in Python, but Lib_JS/Core, Lib_TS/Core, and Lib_SH/Core have no equivalent path-guard module.
 * Risk: Untrusted or malformed file_path entries in 104a.mfdb.bejson manifests (e.g., ../ traversal or symlinks escaping the database root) are not uniformly blocked across Node.js, TypeScript, and Bash runtimes.
 * Required Fix: Implement bejson_path_guard in Lib_JS/Core, Lib_TS/Core, and Lib_SH/Core and wire it into every MFDB manifest and entity path resolver.
3. Broken Subsystems & Error-Code Collisions
3.1 Lib_PY/Modern_Agent Structural Failures (AUD-002)
Lib_PY/Modern_Agent contains 53 source files (5,115 LOC) with five simultaneous defects:
 * 114 broken imports: Modules import from agent_core..., a top-level package that does not exist in libraries_105.
 * Zero tests: 0 test files exist for the entire 5,115-LOC subsystem.
 * Naming violation: Filenames use lowercase lib_bejson_modern_agent_* instead of PascalCase lib_bejson_Modern_Agent_*.
 * Missing provenance headers: 43 files lack a standardized RELATIONAL_ID header.
 * Core duplication: Reimplements atomic_writer, row_digest, entity_documents, and sanitizer inside primitives/ instead of delegating to Lib_PY/Core.
3.2 Confirmed Cross-Family Error-Code Collisions (AUD-003)
Static scanning of all *errors* modules identified 12 cross-family numeric collisions in Lib_PY:
| Code | Family A | Family B | Defect Type |
|---|---|---|---|
| 520 | Gaming_Editors: E_GAMING_EDITORS_CORE_VALIDATION_FAILED | Modern_Agent: AGENT_ERROR_RANGE_MINIMUM | Direct family range overlap (520–530 vs. 520–579) |
| 521 | Gaming_Editors: E_GAMING_EDITORS_INVALID_RECORDS_TYPE | Modern_Agent: E_AGENT_ROW_DIGEST_MISMATCH | Direct runtime collision |
| 522 | Gaming_Editors: E_GAMING_EDITORS_INVALID_SPRITE_GRID | Modern_Agent: E_AGENT_SHARD_CHAIN_BROKEN | Direct runtime collision |
| 523 | Gaming_Editors: E_GAMING_EDITORS_INVALID_TILEMAP_PALETTE | Modern_Agent: E_AGENT_SHARD_SEAL_VIOLATION | Direct runtime collision |
| 524 | Gaming_Editors: E_GAMING_EDITORS_INVALID_COLLISION_FLAG | Modern_Agent: E_AGENT_MIGRATION_FAILED | Direct runtime collision |
| 525 | Gaming_Editors: E_GAMING_EDITORS_INVALID_HUD_LAYOUT | Modern_Agent: E_AGENT_RECONCILE_FAILED | Direct runtime collision |
| 0 | Job: EXIT_OK | Modern_Agent: EXIT_SUCCESS | CLI exit code mixed into error registry |
| 1 | Core: E_INVALID_JSON | Job: EXIT_RUNTIME_FAILURE | CLI exit code collides with Core error |
| 3 | Core: E_INVALID_FORMAT | Standards: VERSION | Non-error constant collides with Core error |
| 10 | Core: E_RESERVED_KEY_COLLISION | Job / Modern_Agent: EXIT_PATH_SELECTION_FAILURE | CLI exit code collides with Core error |
| 20 | Core: E_CORE_INVALID_VERSION | Job / Modern_Agent: EXIT_ENVIRONMENT_FAILURE | CLI exit code collides with Core error |
| 30 | Core: E_MFDB_NOT_MANIFEST | Job: EXIT_VALIDATION_FAILURE / Modern_Agent: EXIT_SCHEMA_VALIDATION_FAILURE | CLI exit code collides with Core error |
Required Fix: Move Modern_Agent out of 520–579 into an unused range, separate EXIT_* process exit codes from E_* library error codes, and rename VERSION in Lib_PY/Standards/lib_bejson_Standards_errors.py.
4. Concurrency, Durability, & Multi-File Integrity Holes
4.1 Zero OS-Level File Locking (AUD-004)
 * 0 files across the entire archive use fcntl, flock, or msvcrt.
 * Lib_PY/Core/lib_bejson_Core_bejson_core.py uses ResilientPIDLock (PID lockfile), which is vulnerable to stale-lock unlink races (TOCTOU) and PID recycling on crash/SIGKILL.
 * Lib_JS/Core, Lib_TS/Core, and Lib_SH/Core do not share a synchronized cross-process locking protocol with Python.
4.2 Incomplete fsync() Durability (AUD-004)
 * Only 8 Python files invoke fsync() (bejson_core.py, bejson_parse.py, bejson_upgrade.py, mfdb_core.py, Index_core.py, Job_job_runner.py, modern_agent_atomic_writer.py, Standards_export.py).
 * None of the Lib_JS/Core, Lib_TS/Core, or Lib_SH/Core write paths invoke fsync before atomic rename.
 * Parent directories are not fsync()'d after os.replace(), leaving rename durability unprotected on sudden power loss (ext4/F2FS).
4.3 Multi-File MFDB Crash Consistency (AUD-007)
 * Lib_PY/Core/lib_bejson_Core_mfdb_core.py protects multi-entity FK cascades via in-process _mfdb_snapshot_files / _mfdb_restore_files.
 * Defect: If the process is killed (SIGKILL / Android LMK) mid-cascade after replacing some entity files but before replacing the rest and updating record_count in 104a.mfdb.bejson, rollback never executes and the database is left partially mutated.
5. Existing Core Polyglot Parity & Naming Drift (AUD-006, AUD-017)
| Module / Capability | Lib_PY/Core | Lib_JS/Core | Lib_TS/Core | Lib_SH/Core | Current Defect |
|---|---|---|---|---|---|
| bejson_upgrade | Present | Missing | Missing | Missing | Python-only |
| bejson_path_guard | Present | Missing | Missing | Missing | Security gap outside PY |
| bejson_env | Present | Missing | Missing | Missing | Portability gap outside PY |
| bejson_state* | bejson_state_management.py | bejson_state.js | Missing | Missing | Naming drift + missing in TS/SH |
| bejson_secure_zip | Missing | Present | Missing | Missing | JS-only orphan in Core |
| bejson_errors | Present | Present | Merged in types.ts | Present | Missing standalone TS file |
| bejson_validator | Singular | Singular | bejson_validators.ts | Singular | Plural filename drift in TS |
| mfdb_validator | Singular | Singular | mfdb_validators.ts | Singular | Plural filename drift in TS |
| bejson_104db_parser | Present | Missing | Missing | Missing | Python-only |
| bejson_bejson.js | N/A | Present | N/A | N/A | Redundant filename |
Additionally, Lib_PY/Canvas (892 LOC) lags behind Lib_JS/Canvas (3,034 LOC, v1.1.0 with canvasMode 0/1/2), and Lib_JS/Gaming_Editors (382 LOC) is a partial subset of Lib_PY/Gaming_Editors (964 LOC).
6. Governance, Provenance, & Self-Tracking Drift
 * Missing Provenance Headers (AUD-011): 43 lib_bejson_* files are missing RELATIONAL_ID. Release_Version across lib_bejson_* files is fragmented: 300 (119 files), <MISSING> (78 files), and 301 (13 files).
 * Format 104 Ledger Inside Format 105 Repo (AUD-012): All 7 files under BEJSON/data/ (dependencies.bejson, errors.bejson, families.bejson, library_changes.bejson, metadata.bejson, schemas.bejson, templates.bejson) are still Format 104 rather than 105.
 * Unretired Deprecated Families (AUD-016): new family pitch.md states Standardized_Entities formally deprecates Taxonomies (1,812 LOC) and Tax_Scaffolds (1,651 LOC), yet both remain live in Lib_PY/ and listed as active in BEJSON/data/families.bejson.
 * Unfinished AI_Core Freeze: PROGRESS_AI_CORE.md explicitly notes the SHA-256 freeze manifest is still "not frozen yet".
 * Missing Family Error Files: 9 Python families (CMS, Metrics, Automation, Browser, Index, AI_Extensions, Standardized_Entities, Taxonomies, Tax_Scaffolds) and 2 JS families (Graphics, External) have no dedicated errors file.
7. Packaging, Portability, Separation of Concerns, & Documentation Defects
 * Bytecode & Cache Leaks (AUD-013): Archive ships 268 .pyc files and 5 .pytest_cache/ files.
 * Root Hygiene (AUD-013): Root contains scratch/audit files (new family pitch.md, remediate.md, PROGRESS_AI_CORE.md), duplicate ABOUT.md + ABOUT.txt, uppercase AGENTS.MD, and dev/audit nov 21.txt (spaces in filename).
 * Demos & Apps Mixed into Core (AUD-009): Lib_PY/Core contains 7 showcase demos (*_demo.py, showcase_master.py, gemini_showcase_intro.py), Doc_Chunker.py, Doc_Chunker_Flask.py, bejson_server.py, and app.js. Lib_SH/Core contains 6 showcase demos (bash_*_demo.sh).
 * Third-Party Imports Inside Library Trees (AUD-015): Non-stdlib imports in non-test Python files include rich (18), termux_playwright/playwright (9), flask (5), PIL (3), art (3), plotext (2), blessed (2), and questionary (1).
 * Hardcoded Device Paths (AUD-010): 10 non-test files hardcode /storage/emulated, /data/data/com.termux, or /sdcard/: Automation_automation_core.py, BEHTML_bootstrap.py, Graphics_graphics_canvas_templates.py, Index_core.py, bejson_env.py, bejson_path_guard.py, definitions.template.py, AI_Core_validator.py, and bash_statement_demo.sh.
 * Broken README.md Images (AUD-014): 13 of 16 image references in README.md do not exist in the archive (images/banners/banner_420.png, images/manifesto/slide_01..10, images/ai_gateway/ai_gateway_part1..2).
 * Zero-Test Families (AUD-008): Lib_PY/Modern_Agent (5,115 LOC), Lib_PY/EBook (1,980 LOC), Lib_PY/Index (878 LOC), and Lib_JS/Graphics (903 LOC) have 0 test files.
 * Bare except: (AUD-018): Lib_PY/Core/cli/CLI_Doc_Chunker/Doc_Chunker.py contains a bare except: clause.
8. File-by-File Current-Issue Remediation Checklist
| # | Target File / Directory | Verified Defect | Required Corrective Action |
|---|---|---|---|
| 1 | Lib_PY/Automation/lib_bejson_Automation_automation_core.py | Live exec() (L340), eval() (L367), hardcoded /storage/emulated | Replace with AST evaluator + action dispatch; resolve path via bejson_env |
| 2 | Lib_PY/AI_Extensions/lib_bejson_AI_Extensions_profile_runtime.py | Live exec(compile(...)) (L281) | Remove exec(); use declarative extractors or SHA-pinned plugins |
| 3 | Lib_PY/Modern_Agent/ (53 files) | 114 agent_core imports, 0 tests, lowercase names, 43 missing RELATIONAL_ID, error collision 520–525 | Fix imports, normalize naming/headers, move errors out of 520–579, remove Core duplicates, add tests |
| 4 | Lib_PY/Job/lib_bejson_Job_bejson_errors.py & Lib_PY/Standards/lib_bejson_Standards_errors.py | Exit codes 0,1,10,20,30 and VERSION=3 collide with Core error codes | Separate EXIT_* namespace; rename VERSION constant |
| 5 | Lib_PY/Core/ & Lib_SH/Core/ | Demos, Flask apps, app.js mixed into Core; bare except: in Doc_Chunker.py | Move demos/apps out of Core; replace bare except: with specific exceptions |
| 6 | Lib_JS/Core, Lib_TS/Core, Lib_SH/Core | Missing path_guard, fsync, upgrade, env; TS plural filenames & missing bejson_errors.ts | Port missing Core safety/parity modules; normalize TS/JS filenames |
| 7 | Lib_PY/Core/lib_bejson_Core_bejson_core.py & mfdb_core.py | No OS-level flock/lock parity; no parent-dir fsync; no crash-safe multi-file recovery | Harden locking, add dir fsync, add crash-safe multi-file commit protocol |
| 8 | Lib_PY/BEHTML/lib_bejson_BEHTML_bootstrap.py, Graphics_graphics_canvas_templates.py, Index_core.py, definitions.template.py, bash_statement_demo.sh | Hardcoded /storage/emulated or /data/data/com.termux | Replace with $SCRIPT_PATH / bejson_env resolution |
| 9 | BEJSON/data/*.bejson (7 files) | Still Format 104; Taxonomies/Tax_Scaffolds still active | Upgrade ledger to Format 105; archive deprecated families |
| 10 | Lib_PY/EBook/, Lib_PY/Index/, Lib_JS/Graphics/ | 0 automated tests | Add baseline unit test suites |
| 11 | README.md, root scratch files, __pycache__, .pytest_cache/ | 13 broken image links, 268 .pyc files, scratch docs in root, AGENTS.MD case mismatch | Fix/remove broken links, strip bytecode/caches via .beignore, clean root |
