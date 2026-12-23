## 2026-12-23 - V5.9.25 / PKG169 (Release 320) - Pulsator Eradication

- Removed `Lib_PY/Pulsator/`, `Lib_PY/AI_Extensions/pre_pulsator_inbox/`, `Lib_PY/AI_Extensions/tool_pulsator_ops/`, and `Lib_PY/AI_Extensions/tests/test_ai_extensions_pulsator.py` (11 files total).
- Removed `pre_pulsator_inbox` from expected discovered extensions in `Lib_PY/AI_Core/tests/test_ai_core_plugins_validator_bridge.py`.

## 2026-12-23 - V5.9.25 / PKG168 (Release 320) - Non-Downgrading Merge from parchedlib

- Merged forward non-regressing changes from `/storage/emulated/0/parchedlib/libraries_105` (PKG165 drift audit remediation) into official PKG167 without downgrading any PKG166/PKG167 security, atomicity, or feature updates.
- Backfilled `Release_Version: 320` headers on 108 header-only files and 24 mixed files (preserving official code logic).
- Aligned `README.md` and `ENTERPRISE.md` to PolyForm Noncommercial License 1.0.0; bumped `package.json` and `pyproject.toml` to `5.9.25`.
- Wired `error_governance` (`Lib_PY/Core/tests/test_error_governance_and_ledger_parity.py`) into `run_tests.sh`.
- Preserved all 41 official-only files (`Lib_PY/Pulsator/*`, `Lib_TS/AI_Core/*`, `Lib_PY/AI_Extensions/*`, `client_geminiagents.py`, `Playwright_promo_*`), BEHTML 1.1.1 red-team fixes, Core atomic writes/`_UUID_INDEX_CACHE`, and Gemini REST retry loop.

## 2026-12-18 - V5.9.25 / PKG167 (Release 320) - BEHTML 1.1.1 Red-Team Round 2 (Python + JS)
- **RT2-01 (Med/High) quadratic collision sweep:** x-disjoint, y-overlapping boxes in different scopes made the absolute-collision sweep O(n^2) (4,680 elements 1.3 s; a 37k-element tree ran for minutes). Both collision rules now share a deterministic comparison budget (`max_collision_work`, default 20,000,000, range 1,000-1,000,000,000); exceeding it is a hard `limits` finding (E329) and stops the analysis (37,448-element attack tree: 4.1 s Python, 0.9 s JS). `limits` off disables the budget. Untrusted preset: 5,000,000.
- **RT2-02 numeric parity (was RT-10/P-10):** JSON has one number type, so `2` and `2.0` are the same value in the BEHTML layer in both languages (coordinates, layers, policy integers); integral floats are normalised to ints on read and write so no `64.0` reaches CSS. Known, intentional difference: Python's Core 105 check (`core_check=True`, immutable Core) still requires integer-typed cells.
- **RT2-03 whitespace parity:** `field_binding` emptiness and modifier tokens use one explicit whitespace set (`BEHTML_WS_CHARS`: Unicode Zs, tab, newline, VT, FF, CR, U+2028/2029). Python `strip()` and JS `trim()` disagreed on `\x1f`, `\x85` and U+FEFF.
- **RT2-04 field list:** `Fields` must be a non-empty list of unique, non-empty string names (a duplicate column could hide a second value from other readers); JS field maps and rows are null-prototype so a field named `__proto__` is ordinary data (it used to be dropped, shifting the expected row length).
- **RT2-05 authoring paths:** `add_element` and `update_element` share the validator's type and row-limit checks (`update_element` previously accepted `y_span=10**13` and list-typed fields).
- **RT2-06:** non-string render title no longer raises a raw `AttributeError`; a policy that was not built by the library is refused with E301 (Python and JS).
- **Verification:** Python 43/43, JS 1,270/1,270 (1,256 fixtures incl. 23 policy-error cases), governance parity tests, `gen_parity_constants.py --check`, ledger `strict_fk` valid. Core untouched (byte-identical to the PKG165 tree).

## 2026-12-17 - V5.9.25 / PKG166 (Release 320) - BEHTML 1.1.0 Red-Team Fixes (Python + JS), merged onto PKG165
- **RT-01 (High) validator DoS:** collision detection used a per-cell map (`y_span=2,000,000` took 7.2 s in Python and never finished in JS). Replaced with a sort-and-sweep in both languages; rows limited by `max_rows` (4,096, E307). Every overlapping pair is now reported, capped at 1,000 with a truncation finding.
- **RT-02/03:** cycle pass is O(n) (was cubic); nesting depth limited (`max_nesting_depth` 64, E329); render traversal is iterative (no `RecursionError`); render failures are `E318`.
- **RT-04:** field types enforced (E301): list/dict ids and types no longer crash Python or pass silently in JS; malformed rows are findings; unexpected failures on a hostile document become a hard `BEHTMLError`.
- **RT-05:** backslash URLs and `//host` are rejected by the validator (E315) and neutralised by the renderer.
- **RT-06/07:** JS lookups use null-prototype tables (`constructor`, `toString`, `__proto__` are plain data); policy values are validated (types, ranges, bare-string `half_types` rejected); new limit keys.
- **RT-09:** new rules `absolute_collision` and `containment` (soft; hard in `behtml_core_untrusted_policy()`) and `limits`; new code `E_BEHTML_LIMIT_EXCEEDED` (329), which fills 300-329.
- **Verification:** Python 36/36, JS 732/732 (723 fixtures incl. 19 policy-error cases), governance parity 4/4, ledger `validate_mfdb_database(..., strict_fk=True).valid == True`; mutation check fails 76 and 21 JS parity tests when containment or `//` rules are disabled.
- **Core untouched** (byte-identical to the uploaded PKG165 tree). Ledger: error 329 rows (PY, JS), BEHTML version anchors 1.1.0, Library_Changes rows.
- **Docs:** `docs/BEHTML_RULEBOOK_PROPOSAL.md` v0.2.0 (PROPOSED, not enacted), `docs/BEHTML_Z_RULES.md`, `docs/BEHTML_z_policy.example.json` updated. Open: TS and SH BEHTML ports; rulebook P-10 (JSON `2.0` is a float in Python, an integer in JS).

- Verified every claim in `audit.md` (H1-H6, M1-M8, L1-L2) against live disk and all 4 runtimes (Python 3.11, Node 18, tsc, jq 1.6, Bash 5.2).
- Historical record clarification: prior PKG144 `81/81` claim is P1-scoped (constant existence); full P1-P10 behavioral parity is now backed by `dev/metrics/parity_report.105a.bejson` (55/55 spec cases across PY/JS/TS/SH).
- Remediated all confirmed defects across Phase 0 through Phase 8 and recompiled `dist/` bundles.

# libraries_105 Change Log (Unified 104 + 105 Parity Build)


- Verified every claim in `audit.md` (H1-H6, M1-M8, L1-L2) against live disk and all 4 runtimes (Python 3.11, Node 18, tsc, jq 1.6, Bash 5.2).
- Historical record clarification: prior PKG144 `81/81` claim is P1-scoped (constant existence); full P1-P10 behavioral parity is now backed by `dev/metrics/parity_report.105a.bejson` (55/55 spec cases across PY/JS/TS/SH).
- Remediated all confirmed defects across Phase 0 through Phase 8 and recompiled `dist/` bundles.

# libraries_105 Change Log (Unified 104 + 105 Parity Build)

## 2026-12-14 - V5.9.25 / PKG161 (Release 320) - 4-Language Core Parity Audit Remediation

## 2026-12-12 - V5.9.25 PKG160: Core Batch Update API + Lib_PY/IntegrityCMS Family Sync
- **Core (`Lib_PY/Core/lib_bejson_Core_mfdb_core.py`):** Added `mfdb_core_update_entity_record_batch_105()` for single-lock, pre-validated multi-field atomic batch updates (eliminating N-write churn and mid-update torn writes on FK errors) with `test_mfdb_batch_update_105.py` and recompiled `dist/bejson_core_bundle.py`.
- **Family Rename & Shared Primitives (`Lib_PY/IntegrityCMS`):** Renamed `Lib_PY/CMS` -> `Lib_PY/IntegrityCMS` (and `lib_bejson_CMS_*` -> `lib_bejson_IntegrityCMS_*`, plus `BEJSON/` MFDB ledger parity); merged reusable `bejson_cms_promote_staging_dir`, `bejson_cms_sanitize_html`, `bejson_cms_safe_next_url`, and atomic staging `build_site.py` for downstream CMS projects.
- **Zero-Regression Verification:** Core 235/235, IntegrityCMS 22/22, EBook 5/5, Taxonomies 39/39, Tax_Scaffolds 53/53, Graphics 13/13, Standards 115/115.

## 2026-12-12 - V5.9.25 PKG159: BEHTML 1.0.1 Hardening Rebased onto PKG158 + Rulebook Proposal
- **Security fix `Lib_PY/BEHTML/lib_bejson_BEHTML_render.py`:** `href`/`src` accepted any `content_ref`, so a `link`/`image` with `content_kind="text"` could emit `javascript:` URLs. Added allow-list `behtml_render_safe_url` (http, https, mailto, relative; else `#`) and a hard validator rule (`E_BEHTML_INVALID_URL`) for `javascript:`/`vbscript:`/`data:`/`file:` in link/image/media at any content kind.
- **Render stacking fix:** default `flatten=True` places every element as a direct child of the stage at absolute coordinates so `z-index` is global (a z5 tooltip in a z1 card is no longer trapped under a z3 header). `flatten=False` keeps the legacy nested output. Added `data-depth`/`data-parent`; uses `BEHTML_RY_PX`.
- **`core.update_element` + validator:** positional-only target (renaming via `element_id=` works, children follow), duplicate-id/missing-parent/parent-cycle checks; new `E_BEHTML_PARENT_CYCLE` (328) with a hard validator pass (cycles were silently dropped by render).
- **Python/JS parity restored:** Lib_JS/BEHTML already carried the cycle and URL rules while Lib_PY/BEHTML was still 1.0.0; Python is now 1.0.1 and `tests/gen_parity_fixtures.py` -> `Lib_JS/BEHTML/tests/test_parity.js` passes 87/87. TS and SH BEHTML ports are not built (language gap).
- **NEW `docs/BEHTML_RULEBOOK_PROPOSAL.md` (PROPOSED v0.1.0, not enacted)**, `docs/BEHTML_Z_RULES.md`, `docs/BEHTML_z_policy.example.json`, `Lib_PY/BEHTML/examples/build_showcase_105.py`.
- Ledger (`BEJSON/105a.mfdb.bejson`): BEHTML error rows now PY 300-328 and JS 300-328, BEHTML version anchors, Library_Changes rows; `validate_mfdb_database(..., strict_fk=True).valid == True`. Core untouched.

## 2026-12-06 - V5.9.25 PKG145: Test Coverage & Quality Audit Remediation
- **Hidden JS Family Failure Fixed (`Lib_JS/Canvas/tests/test_canvas_core.js`):** Updated stale `VERSION === '1.1.0'` assertion to `'1.2.0'` matching `lib_bejson_canvas_core.js`.
- **New Security & Upgrade Test Coverage:** Added `Lib_PY/Core/tests/test_path_guard_suite.py`, `Lib_JS/Core/tests/test_path_guard_and_upgrade.js`, and `Lib_SH/Core/tests/test_path_guard_and_upgrade.sh` covering traversal/symlink/zip-slip confinement and `104 -> 105` / `104db -> 105db` / `105SF` upgrades.
- **Bash Temp-Directory Leak Fix:** Added `trap 'rm -rf ...' EXIT` cleanup to `test_adversarial_remediation.sh`, `test_phase6_ref_integrity.sh`, and `test_validator_types.sh`.
- **Test Runner Hardening (`run_tests.sh`):** Added failure-output diagnostics to `run_js`/`run_sh` and wired `run_js_families` (`Canvas`, `Canvas_Flow`, `Gaming_Editors`) into `--families`.

## 2026-12-06 - V5.9.25 PKG144: Full Core Parity, Error Registration & Cohesion Remediation
- **81/81 4-Way Error Code Parity (`Lib_TS/Core/lib_bejson_Core_bejson_errors.ts`):** Exported all 81 canonical `E_*` Core error constants in TypeScript (matching PY/JS/SH and `BEJSON/data/errors.bejson` with 0 diffs), resolving missing-export compile errors for `sf_core.ts`, `sf_validator.ts`, `legacy_104db_core.ts`, and `legacy_104db_validator.ts`.
- **4-Way `bejson_upgrade` Parity & Bug Fix (`Lib_JS`, `Lib_TS`, `Lib_SH`):** Fixed `104db -> 105db` placing `record_uuid` at column 0 instead of column 1, added `bejson_upgrade_to_105sf` (`104db`/`105db`/`104SF` -> `105SF`) with validation across JS/TS/SH, made `Lib_SH` upgrade writes atomic via `mktemp`, and exported `lib_bejson_Core_bejson_upgrade` in `Lib_TS/Core/index.ts`.
- **Compiler Graph Cohesion (`@bejson:mod`):** Added `sf_validator` to `bejson_validator` (`PY`/`JS`/`SH`) and `bejson_validators` (`TS`) and wired `bejson_upgrade` dependencies so subset `--only` compilation pulls all transitive SF dependencies cleanly with zero cycles.

## 2026-12-06 - V5.9.25 PKG143: Red-Team Security Audit & Hardening (PY / JS / TS / SH)
- **JS/TS Prototype-Key Immunity:** Replaced plain `{}` lookup maps with `Object.create(null)` across `sf_validator` and `sf_core` (JS & TS), blocking `constructor`/`toString`/`__proto__` entity and field confusion.
- **Stack-Overflow DoS & Diamond-Restrict Fix (`PY`/`JS`/`TS`):** Replaced unbounded recursive DFS in `sf_core_delete_record` with an indexed $O(V + E)$ iterative DFS and two-pass diamond-safe `restrict` verification (verified on 1,500-deep cascade chains and diamond `A -> B/C` + `C -restrict-> B` graphs).
- **Non-Finite JSON & Corrupt-Byte Hardening (`PY`):** Enforced `math.isfinite()` on `number` cells, `allow_nan=False` on `json.dump`, `parse_constant` rejection of `NaN`/`Infinity` on `json.load`, and `UnicodeDecodeError` handling in `validate_sf_file` / `sf_core_load_file`.
- **Tempfile & Mutation Hygiene (`JS`/`TS`/`SH`/`PY`):** Replaced predictable `.tmp` names with `crypto.randomBytes(8)` (JS/TS) and `mktemp` (SH), added upfront entity validation + legacy source validation in `Lib_SH/Core/lib_bejson_Core_sf_core.sh`, and deep-cloned field descriptors in `sf_core_create_document`.

## 2026-12-06 - V5.9.25 PKG142: SF (104SF/105SF) Tempering, Optimization, 4-Way Parity Remediation & Crash Course V4
- **Crash Course 105-V4 (`docs/BEJSON_Crash_Course_105-V4.md`):** Replaced historical V3 audit guide with concise, authoritative rules set in stone for `104SF`, `105SF`, `105`/`105a`, and `MFDB 1.40` (deprecated `104db`/`105db` isolated to legacy upgrade paths).
- **Write-Time Integrity (`PY`/`JS`/`TS` `sf_core`):** Enforced cell type validation (`E_TYPE_MISMATCH = 8`) and strict UUIDv4 validation on `sf_core_define_field`, `sf_core_add_record`, and `sf_core_update_record` before mutation.
- **O(1) UUID Index Optimization (`PY`/`JS`/`TS` `sf_core`):** Replaced O(N^2) per-insert UUID/FK scans with a row-count-stamped cached `_uuid_index` inside `_bejson_field_map` (2,000-row SF insert verified in < 0.04s).
- **4-Way Parity Remediation:**
  - Wired `104SF`/`105SF` dispatch into `validate_bejson` in `Lib_JS`, `Lib_TS`, and `Lib_SH`.
  - Fixed 6 parity gaps in `Lib_SH/Core/lib_bejson_Core_sf_validator.sh` (persisted `_`-key rejection, non-object field guard, `_`-prefixed/explicit `record_uuid` field rejection, `104SF` metadata boundary, non-string FK check, orphan `fk_on_delete` check) and preserved exit codes in `lib_bejson_Core_sf_core.sh`.
  - Enforced `104SF` forbidden `field_uuid`/FK boundary across PY, JS, TS, and SH.
  - Completed `Lib_TS/Core/lib_bejson_Core_sf_core.ts` CRUD parity (`sfCoreGetRecords`, `sfCoreGetByUuid`, `sfCoreUpdateRecord`, `sfCoreLoadFile`) and temp-file cleanup on write errors in JS/TS.
- **Packaging Hygiene:** Removed stray nested 2.2 MB `SF_105_PROTOTYPE.zip` from project root and bumped `bejson_project.json` to `PKG142`.

## 2026-12-02 - V5.9.25 PKG139: Pin/Freeze/Manifest Correction
- Re-pinned `module_sha256` for all 5 `AI_Extensions` plugins (headers changed in PKG138 re-stamp; plugin discovery returned 0 plugins, 3 test failures).
- Regenerated `ai_core_freeze_manifest.105a.bejson` (35 stale entries -> 0 differences).
- Restored `.gitignore`, `.github/workflows/`, `tools/compile_core.py` (missing from PKG138).
- Converted `bejson_project.json` from the 1-column `change_log` shape to the standard v1.7.0 root-package schema (`Project_GUID: GUID_PLACEHOLDER`).
- Tests: AI_Core 115/115, AI_Extensions 31/31, Modern_Agent 5/5, Playwright 17/17, ledger parity 4/4.

## 2026-11-30 - V5.9.25 PKG137: Rev 4.1 Phase 0 & Phase 1 Remediation
- **Manifest Restoration:** Restored `bejson_project.json` from `BEJSON_Core` clobber to `libraries_105` (`Project_GUID: GUID_PLACEHOLDER`).
- **AI_Core 2.2.0 & Governance:** Verified `Playwright` registration, `errors.bejson` codes `245`/`249`, `BUBBLE_MAX_ALLOTMENTS = 12`, `interfaces`/`config_manager`/`router`, and upgraded `_frozen_files()` / `freeze_manifest_build()` / `freeze_manifest_verify()` to recursive relative POSIX keys with regenerated freeze manifest.
- **Test Runner Hardening:** Upgraded `run_tests.sh` with incremental per-series crash-safe logging, 4 merged language logs (`results_{py,js,ts,sh}.log`), and `--families` mode.


## 2026-11-23 - V5.9.21 PKG133: Canvas_Flow sync
- Lib_JS/Canvas_Flow replaced with BEJSON_Flow 1.1.0 copy (adds runtime, presets, flow_cli, `canvasMode` option, `getWorldInfo()`); default remains mode 0. Flow tests + mode tests pass.

## 2026-11-23 - V5.9.20 PKG132: Canvas Core 1.1.0 `canvas_mode` Gate (Owner-Exempted Patch)
- **`Lib_JS/Canvas/lib_bejson_canvas_core.js` 1.0.1 -> 1.1.0:** added `canvasMode` gate (0 legacy default | 1 scaled world | 2 paged 2x2), world/viewport split,
  rectangle-aware collision, per-page 8-lane/Ry=32 quantization, `pageOf/pageLocal/pageBounds`, append-only `canvas_meta` fields
  (`canvas_mode, world_width, world_height, page_cols, page_rows`; modes >= 1 only), `strictImport` SHA-256 verification, import re-clamp,
  manifest 1.32 alignment, null-prototype chunk map. Mode 0 export is structurally identical to 1.0.1 (golden test).
- **Tests:** fixed stale `test_canvas_core.js` (version, child 104a); added `test_canvas_mode0_golden.js` (+ `golden_mode0.json`) and `test_canvas_modes.js`.
- **Governance:** recorded owner-scoped exemption in `Lib_JS/Canvas/AGENTS.md` §7 (Core family still frozen).
- **Not changed:** `Lib_JS/Canvas_Flow` remains the earlier subset and is not synced with the BEJSON_Flow 1.1.0 PKG112 family (no `canvasMode` pass-through yet); `Lib_PY/Canvas` has no core port. BEJSON/ MFDB ledger rows not regenerated.

## 2026-11-22 - V5.9.19 PKG131: Canvas & Canvas_Flow Family Synchronization + Open Error Code Registration (630–669)
- **Canvas & Canvas_Flow Synchronization (`Lib_JS/Canvas`, `Lib_PY/Canvas`, `Lib_JS/Canvas_Flow`):**
  - Synchronized `Lib_JS/Canvas` (`v1.2.0`) and `Lib_JS/Canvas_Flow` (`v1.2.0`) from `BEJSON_Flow/lib/`: added `lib_bejson_Canvas_Flow_schemas.js` (BEJSON 104a schemas with $O(1)$ `FIELD_MAP_CACHE`), `lib_bejson_Canvas_Flow_templates.js` (`createLinearPipeline`, `createFeatureGate`, `createAccumulatorLoop`), extended `lib_bejson_Canvas_Flow_core.js` with reactive store (`subscribe`/`notify`, `snapshot`/`undo`/`redo`, `createNewFile`, `selectNode`, `deleteNode`, `deleteSelected`, `buildLiveSchema`, `setStageMetrics`, `setShowGrid`, `selectObject`, `moveObject`), and expanded `Lib_JS/Canvas_Flow/tests/test_canvas_flow.js` (`12/12` assertions passing).
- **Open Error Code Allocation & Registries (`630–649` & `650–669`):**
  - Claimed open error range `630–649` for `Canvas` (`630–639` `E_CANVAS_*` assigned in `Lib_JS/Canvas/lib_bejson_Canvas_errors.js` and `Lib_PY/Canvas/lib_bejson_Canvas_errors.py`).
  - Claimed open error range `650–669` for `Canvas_Flow` (`650–660` `E_CANVAS_FLOW_*` assigned in `Lib_JS/Canvas_Flow/lib_bejson_Canvas_Flow_errors.js`).
  - Updated `AGENTS.MD` §6.9 and `Libraries_105_Agent_Directive-V10101-PKG101.md` §9 error tables (`free = 190–199, 670+`).
- **Self-Tracking MFDB Ledger & Governance Suite (`BEJSON/`):**
  - Registered all 31 new error records (`10` `Canvas/PY`, `10` `Canvas/JS`, `11` `Canvas_Flow/JS`) in `BEJSON/data/errors.bejson` (`492 -> 523` rows).
  - Updated `BEJSON/data/families.bejson` (`HAS_ERRORS_FILE = "true"` for `Canvas/PY`, `Canvas/JS`, and `Canvas_Flow/JS`).
  - Updated `BEJSON/data/metadata.bejson` (`5.9.19`, plus `Canvas/PY 1.1.0`, `Canvas/JS 1.2.0`, `Canvas_Flow/JS 1.2.0` -> `16` rows) and `BEJSON/data/library_changes.bejson` (`175 -> 178` rows).
  - Synchronized `BEJSON/104a.mfdb.bejson` record counts and added `Canvas/PY`, `Canvas/JS`, and `Canvas_Flow/JS` to `Lib_PY/Core/tests/test_error_governance_and_ledger_parity.py` (`4/4` tests passing).
---

## 2026-11-22 - V5.9.18 PKG130: Phase 3 Remediation (Nov 21 Audit) — M1 Tracking Chain, M2 Template Skip-Guards, M3 Benchmark Log 105 Schema, M4 Workflow State Test Isolation
- **M1 — Tracking Chain Backfill (`BEJSON/data/library_changes.bejson`, `dev/change-log.md`, `bejson_project.json`):**
  - Registered `Browser` (PY, 1.0.0, 6 files) and `Canvas_Flow` (JS, 1.0.0, 3 files) in `BEJSON/data/library_changes.bejson`.
  - Added tracking rows for releases 5.9.16, 5.9.17, and 5.9.18 in `library_changes.bejson`.
  - Backfilled missing change-log entries for 5.9.15 (PKG127), 5.9.13 (PKG125), and 5.9.12 (PKG124) into `dev/change-log.md`.
  - Re-sequenced and verified `bejson_project.json` package tracker rows in full sequential order.
- **M2 — Gaming_Editors & Graphics External Template Resolution:**
  - Added dynamic skip-guards (`skipUnless`/`skipTest`) in `Lib_PY/Gaming_Editors/tests/test_gaming_editors.py` (`test_template_catalog_resolution`) when the external canonical templates directory (`Canvas_SVG_Capture_Templates`) or assets are not present.
  - Documented the external asset layer architecture in `Lib_PY/Gaming_Editors/lib_bejson_Gaming_Editors_templates.py` (v1.0.1).
- **M3 — Benchmark Runner Format 105 Log Schema Compliance:**
  - Updated `dev/metrics/suites/benchmark_json_vs_bejson/benchmark_tool.py` (`log_benchmark_run`): removed `record_uuid` from `Fields`, generated deterministic `field_uuid` for all fields, and mapped float types to canonical `"number"`.
  - Updated `show_historical_stats` to handle standard Format 105 column-0 `record_uuid` offset dynamically.
  - Rewrote existing `dev/metrics/suites/benchmark_json_vs_bejson/logs/benchmark_runs.105.bejson` to conform to 105 schema standards; verified with Core `validate_bejson` (`is_valid: True, errors: []`).
- **M4 — Workflow State Engine Orphan Suite Isolation:**
  - Guarded missing `workflow_state_engine` import in `dev/metrics/suites/workflow_state/test_workflow_state_engine.py` with `try...except ImportError` and decorated `TestWorkflowStateEngine` with `@unittest.skipUnless(_ENGINE_AVAILABLE, ...)`. Test loader now passes cleanly (4 skipped, 0 errors).
---

## 2026-11-22 - V5.9.17 PKG129: Phase 2 Remediation (Nov 21 Audit) — H3 Error-Range Governance & H4 Ledger Synchronization
- **H3 — Error-Range Governance Adjudication (`Libraries_105_Agent_Directive-V10101-PKG101.md` §9, `AGENTS.MD` §6.9, `lib_bejson_EBook_bejson_errors.py` v1.0.1):**
  - Adjudicated and aligned all live error-code allocations with the ecosystem ownership table: Core `1–129` (`90–109` retired, `110–114` Format 105 schema constraints), Nesting `130–159`, Extension `160–189`, AI_Core `200–249` (`ERR_AI_*`), Standards `250–269`, Cognition `270–289`, BEHTML `300–329` (BEHTML_IDE `330–359`), Terminal_Menus `360–389`, Job `390–419`, Diagrams `420–449`, Bookmaker `450–479`, EBook `480–489` (trimmed comment from `480–509` to `480–489`), Lists `490–499`, Graphics `500–519`, Gaming_Editors `520–539`, Agent Core reserved `540–579`, Metrics `580–599`, Browser `600–629`, and Free `190–199, 630+`.
- **H4 — Registry & Ledger Synchronization (`BEJSON/data/errors.bejson`, `families.bejson`, `metadata.bejson`, `104a.mfdb.bejson`):**
  - Rebuilt `BEJSON/data/errors.bejson` from live source definitions (`382 -> 492` rows): replaced fabricated `E_AI_*` names with exact `ERR_AI_*` source constants (`49/49` match) and registered `BEHTML` (`28`), `Job` (`27`), `EBook` (`10`), `Gaming_Editors` PY (`11`) & JS (`11`), `Metrics` (`5`), `Browser` (`7`), and `Automation` exit codes (`11`).
  - Expanded `BEJSON/data/families.bejson` from `16` to `26` rows, registering all 10 missing family/language pairs on disk (`Automation/PY`, `BEHTML/PY`, `Browser/PY`, `EBook/PY`, `Gaming_Editors/PY`, `Gaming_Editors/JS`, `Index/PY`, `Job/PY`, `Metrics/PY`, `Canvas_Flow/JS`).
  - Updated `BEJSON/data/metadata.bejson` ecosystem version (`5.9.18`) and `AI_Core` live anchor (`2.1.1`), synchronized record counts in `BEJSON/104a.mfdb.bejson`, and verified `validate_mfdb_database(strict_fk=True)` + `mfdb_validator_check_referential_integrity` (`0` errors).
  - Added automated ledger-vs-disk regression test suite `Lib_PY/Core/tests/test_error_governance_and_ledger_parity.py` (`4/4` passing).
---

## 2026-11-22 - V5.9.16 PKG128: Phase 1 Remediation (Nov 21 Audit) — H1 Bridge & H2 Automation Contract Fix
- **H1 — AI_Core Context Bubble Bridge Alignment (`lib_bejson_AI_Core_core_bridge.py` v2.0.0 -> v3.0.0):**
  - Exported missing Core bridge functions: `core_atomic_write_json`, `core_load_json`, `core_write_text_file`, `core_write_bytes_file`, `core_chunk_create`, `core_chunk_bump_package_version`, and `core_chunk_hash_bytes`.
  - Added backwards-compatible `Gemini_3_6_Flash` and `Gemini_3_7_Flash` identifiers to `lib_bejson_AI_Core_models.py` (`ACTIVE_TEXT_MODELS_REGISTRY`).
  - Integrated Context Bubble parameters and `ContextBubblePreParser` dispatch into `AIPreprocessor` (`lib_bejson_AI_Core_preprocessor.py`).
  - All 110 `AI_Core` unit tests now execute and pass cleanly (0 errors).
- **H2 — Automation 105a Contract & Positional Desync (`automation_framework_registry.105a.bejson` & Automation family):**
  - Rebuilt `automation_framework_registry.105a.bejson` to strictly adhere to Format 105a specifications by removing `record_uuid` from `Fields` (keeping it as implicit column 0 of 6-cell `Values` rows).
  - Aligned `AUTOMATION_FSM_MANIFEST_FIELDS` and `AUTOMATION_FRAMEWORK_REGISTRY_FIELDS` in `lib_bejson_Automation_automation_schemas.py` to omit `record_uuid` from `Fields`.
  - Updated `build_field_map_105` to assign `record_uuid -> 0` and offset each defined field by `+1` (`Fields[i] -> i + 1`), preserving true positional mapping.
  - Updated `lib_bejson_Automation_automation_validator.py` (`validate_fsm_manifest_barrier` and `validate_framework_registry_barrier`) to delegate directly to Core `validate_bejson`, while calculating expected row length as `len(fields) + 1` for 105a.
  - Verified dual validation: Core `validate_bejson` returns `True` (0 errors), and Automation barrier returns `True` (0 errors).
- **Root .nomedia Invariant:** Added root `.nomedia` file to `libraries_105`.
---

## 2026-11-21 - V5.9.15 PKG127: Lib_JS/Canvas CLI & Lib_JS/Canvas_Flow Extension Family
- Added `Lib_JS/Canvas/canvas_cli.js` CLI tool, stage restoration fix in `lib_bejson_canvas_core.js`, and Canvas `AGENTS.md` immutability headers.
- Added `Lib_JS/Canvas_Flow` extension family (`lib_bejson_Canvas_Flow_core.js`, `lib_bejson_Canvas_Flow_validator.js`, `tests/test_canvas_flow.js`) with Start/End node invariants, midpoint connector anchor dots, redirect traffic routing, and variable counter auto-incrementation.
---

## 2026-11-20 - V5.9.14 PKG126: merge onto the newer 5.9.13 tree; AI_Core docs, ledger, version hygiene
- Base is the uploaded 5.9.13 PKG125 tree (newer code kept: Release 301 `geminirest` tools + `tool_loop_enabled`, affective-feature switch, `Mode` forbidden, env_vault fallback roots, 107 AI_Core tests). Every earlier fix of mine was confirmed present (validator allow pragma and file scan, profiles deep-copy converter, runtime pragma, null-safe compiler).
- `lib_bejson_AI_Core_profiles` 2.0.1 -> 2.0.2 and `profile_compiler` 1.0.0 -> 1.0.1: both had been edited after release with no version bump; bumped with fresh RELATIONAL_ID.
- Docs: AI_Core `ARCHITECTURE.md` / `ARCHITECTURE_MAP.md` / `NEXT_STEP_PLAN.md` / `AGENTS.md` updated (Core bridge, plugin stages, profiles, governance, error block 200-249); AI_Core README gains an executed quickstart, profiles and validator-rules sections; `AI_Extensions/README.md` now lists all three plugins; root README sections 12 and 15 and the directive range table corrected (200-249 AI_Core).
- BEJSON/ MFDB ledger: Errors +49 (AI_Core 200-248), Dependencies +6, Library_Changes +6, Metadata (AI_Core, AI_Extensions, ecosystem 5.9.14); `mfdb_validator_validate_database` passes.
- Removed `chunked5/`.
---

## 2026-11-19 - V5.9.13 PKG125: AI_Core 2.1.1 & AI_Extensions Reconciliation
- AI_Core 2.1.1 / AI_Extensions reconciled across libraries_105, Release tree, and vendored lib: single DEFAULT_TEXT_MODEL_ID (`gemini-3.8-flash`), env_vault fallback roots, stale compiler tests aligned, invariant tests (107 AI_Core, 21 AI_Extensions).
---

## 2026-11-18 - V5.9.12 PKG124: Lib_PY/Metrics Family & Consolidated Benchmark Suites
- Added `Lib_PY/Metrics` family (errors 580-584, 105a schemas, collector, validator, stacked-bar Canvas/SVG renderer, automated test runner & pipeline).
- Consolidated benchmark/stress suites into `dev/metrics/`, compiled `index.html` + `results.md` + Playwright visual audit screenshots, and added headline benchmark results section to README.md.
---

## 2026-11-17 - V5.9.11 PKG123: AI_Extensions profile tests
- NEW `Lib_PY/AI_Extensions/tests/test_ai_extensions_profiles.py` (21 tests): temper engine, payload block order/invisibility invariant, null-cell tolerance, v1 rejection; model-class detection, instruction adaptation, output sanitizing, approval-gated parser dispatch; runtime static validation, fingerprinting, sandboxed run, timeout, sandbox approval gate. Mutation-checked (changed multiplier and cloud pass-through each fail tests).
- `profile_runtime` 1.0.1 -> 1.0.2: stale docstring reference fixed.
- Still open: `Test_Clients/Chat`, AI_Core README/ARCHITECTURE refresh, BEJSON/ ledger rows, AI_Core freeze.
---

## 2026-11-17 - V5.9.10 PKG122 (PARTIAL): AI_Core rename, validator, plugin registry, AI_Extensions, 105 profiles
- **`Lib_PY/AI` -> `Lib_PY/AI_Core`**, modules `lib_bejson_AI_Core_<module>.py`; BEJSON I/O only through `lib_bejson_AI_Core_core_bridge.py` (Core is the sole data layer).
- **Validator 2.1.0:** `# ai-core: allow <rule> -- <reason>` pragma (reason mandatory); fixed gap where any `.py` not named `lib_bejson_*` was skipped instead of flagged. Freeze manifest exists, AI_Core NOT frozen.
- **Plugins:** plugin_schema/base/registry (pre, post, render; `plugins_enabled` gate; SHA-pinned manifests; trusted-directory rule). Error codes 236-244; AI now owns 200-249.
- **`Lib_PY/AI_Extensions`:** 3 sample plugins, manifest tool, `profile_runtime` 1.0.1, NEW `profile_compiler` 1.0.0 (from 104 profile_2_compiler) and `profile_abstraction` 1.0.0 (from 104 profiles_abstraction).
- **105 profiles `lib_bejson_AI_Core_profiles` 2.0.1:** fixed `ai_profiles_convert_104_to_105` mutating the caller's 104 doc (Core field-map cache); never overwrites source file.
- **Tests:** AI_Core 82/82 (new: test_ai_profiles, test_ai_core_plugins_validator_bridge). Removed `chunked5/`.
- **NOT DONE:** AI_Extensions tests (compiler/abstraction/runtime), `Test_Clients/Chat` + Config, AI_Core README/ARCHITECTURE refresh, BEJSON/ ledger rows, AI_Core freeze.
---

## 2026-11-14 - V5.9.8 PKG121: Multi-AI Provider Gateway (`Lib_PY/AI` v1.5.0), Config-Gated Tooling/Parser/Extension Layers, Canvas/JS Test Suites & Architecture Documentation
- **NEW `Lib_PY/AI/` (`v1.5.0` 3-Tier Multi-AI Provider Gateway):**
  - **Tier 1 (`lib_bejson_ai_dispatcher.py`, `lib_bejson_ai_translator.py`, `lib_bejson_ai_models.py`):** Implemented `AIDispatcher` (`AI_Dispatcher`), `AI_Dispatch`, `AI_Dispatch_Async`, `AITranslator` (`AI_Translator`), and modern Gemini model catalog (`Gemini_3_1_Flash_Lite`, `Gemini_3_5_Flash_Lite`, `Gemini_3_8_Flash`, `Gemini_4_Argon`, `Gemini_4_Hydrogen`, `Resolve_Model_Identifier`, `List_Active_Gemini_Models`, `Query_Live_Gemini_Models`) with response extractors (`Get_Response_Text`, `Get_Response_JSON`, `Get_Response_Usage`, `Get_Interaction_ID`, `Get_Tool_Calls`, `Get_Turn_Continuation_Command`).
  - **Tier 2 (`lib_bejson_ai_tooling_base.py`, `lib_bejson_ai_tooling_registry.py`, `lib_bejson_ai_tooling_interactions.py`, `lib_bejson_ai_parser_base.py`, `lib_bejson_ai_parser_registry.py`, `lib_bejson_ai_extension_parser.py`, `lib_bejson_ai_preprocessor.py`, `lib_bejson_ai_postprocessor.py`, `lib_bejson_ai_features_common.py`):** Implemented persistent Format 105a configuration (`config/ai_global_config.105a.bejson`) via `AIGlobalConfigManager` (`AI_Global_Config_Manager`), config-gated `ToolingRegistry` (`Tooling_Registry`) + `InteractionsToolingSystem` (`Interactions_Tooling_System`) with autonomous multi-turn tool loop, config-gated `ParserRegistry` (`Parser_Registry`) + `BaseModularParser` (`Base_Modular_Parser`) for modular pre/post-parsers and `<request_turn>` client-turn continuation commands, and `ExtensionParserRegistry` (`Extension_Parser_Registry`) + `BaseExtensionModuleParser` (`Base_Extension_Module_Parser`) for downstream Python module/library parser extensions.
  - **Tier 3 (`lib_bejson_ai_client_base.py`, `lib_bejson_ai_client_geminirest.py`, `lib_bejson_ai_client_geminiinteractions.py`, `lib_bejson_ai_env_vault.py`, `lib_bejson_ai_key_rotator.py`, `lib_bejson_ai_jit_key_handler.py`, `lib_bejson_AI_bejson_errors.py`):** Implemented `GeminiRestClient` (`Gemini_Rest_Client`, `generateContent`) and `GeminiInteractionsClient` (`Gemini_Interactions_Client`, `v1beta/interactions` with `previous_interaction_id`), portable `AIEnvVault` (`definitions.json`/`.py` -> `secureenv_file.json`), `KeyRotator` (round-robin, 429 cooldown, 401 quarantine, Format 105a persistence), `JITKeyHandler` (silent `x-goog-api-key` delivery), and error registry codes `200-235`.
  - **Unit Tests (`Lib_PY/AI/tests/test_ai_gateway_prototypes.py`):** 18 unit tests covering config auto-export, tooling gates, switchable systems, autonomous multi-turn tool loops, 429 key rotation, parser toggles, `<request_turn>` continuation command extraction, and Python module extension parsers (18/18 passing).
- **Canvas & JS Test Suites:** Added `Lib_PY/Canvas/tests/test_canvas_schemas.py` (7/7 passing), `Lib_JS/Canvas/tests/test_canvas_schemas.js`, `Lib_JS/Graphics/tests/test_graphics_validator.js`, and `Lib_JS/External/tests/test_external_core.js`.
- **Architecture Diagrams & Documentation:** Added `images/ai_gateway/ai_gateway_part1_tiers_1_2.jpg` and `images/ai_gateway/ai_gateway_part2_tier_3.jpg`, updated `Lib_PY/AI/README.md`, `Lib_PY/AI/ARCHITECTURE.md`, `Lib_PY/AI/ARCHITECTURE_MAP.md`, `Lib_PY/AI/NEXT_STEP_PLAN.md`, extended root `README.md`, and hardened `.gitignore` to exclude logs, API keys, credentials, rotation state files, caches, and archives.
---

## 2026-11-12 - V5.9.5 PKG118: audit, harden, remediate (CMS admin server, Doc_Chunker UI, hygiene, README)
- **SECURITY (CMS admin server, `Lib_PY/CMS`):** all API paths confined to an output root; strict validation of archetype ids, entity names, prefixes, field names/types and template names; template-name guard in `lib_bejson_CMS_mtv_scaffold.py` (101); emitted `build_site.py` now HTML-escapes tokens and allow-lists URL schemes; loopback bind by default, per-process secret key, same-origin POST gate, security headers, no exception text in responses; exporter skips symlinks and writes atomically. New helpers `bejson_cms_resolve_confined_path` / `bejson_cms_validate_identifier` in `lib_bejson_CMS_mtv_core.py` (101). New `Lib_PY/CMS/tests/test_cms_admin_security.py` (11 tests; 10 fail on the V5.9.4 code).
- **SECURITY (`CLI_Doc_Chunker/Doc_Chunker_Flask.py` 1.1.1 -> 1.2.0):** loopback default + `--host/--port`, random secret key, same-origin gate, snapshot-name and doc-name validation, import-file checks (+ optional `DOC_CHUNKER_IMPORT_ROOTS`). New `CLI_Doc_Chunker/tests/test_flask_hardening.py` (6 tests; 5 fail on 1.1.1). Fresh RELATIONAL_ID (it duplicated `Doc_Chunker.py`'s).
- **Hard-coded paths removed:** Canvas PY/JS (1.0.1) and Graphics canvas templates (1.0.1) resolve template roots from `CANVAS_TEMPLATE_DIRS` / `ADMIN_DEV`; `bejson_server.py` (2.1.2) uses `Path.home()`; Core test shim shebang is `#!/usr/bin/env bash` (the Bash suite `test_auto_field_map.sh` went from 4 passed / 15 failed to all passing off-Termux); `dev/conformance/runts.sh` takes `TS_TYPES_ROOT`; admin HTML default paths are relative.
- **Headers:** RELATIONAL_ID added to 13 files that had none (CMS routes/linter, Graphics/Canvas inits and JS, three test files, presentation script); touched files carry version, changelog line and a fresh RELATIONAL_ID.
- **Docs:** README quickstarts replaced with examples that were executed (PY, JS, TS, Bash); removed `E90-E95`, `105a.mfdb.bejson`, `bejson_105_cli.py`, `upgrade_mfdb_to_105.py`, `test_bejson_core_105.py` and the declared-`record_uuid` example; repository tree and parity claims corrected. AGENTS.MD / Directive (10101): real file paths, JS vs Python return shape of `mfdb_core_add_entity_record_105`, test status. `Lib_TS/tsconfig.json` no longer lists non-existent families.
- **Package hygiene:** removed the self-embedded `libraries_105.zip`, duplicate `dev/metrics.zip`, two empty archive zips, all `__pycache__`; moved the nested tracker to `dev/legacy_trackers/`; added `.gitignore`.
- **NOT changed (Core frozen):** `lib_bejson_Core_*` untouched. Findings CORE-1 (static_backend arbitrary-file read) and CORE-2 are documented in `dev/security-notes.md` with a verified patch in `dev/proposed_core_patches/`.
- **Ledger:** `BEJSON/` Library_Changes +11 rows for the library files changed here (the 5.9.x CMS/Graphics/Standards ledger rows were never written and remain a backlog).
- **Tests:** 50 of 50 entry points pass (Python 19, JS 10, Bash 9, TS strict compile + 9 compiled tests). Baseline before this work: 49 of 50 (Bash `test_auto_field_map`), and the TS type-check only worked once `@types/node` was installed.
---

## 2026-11-06 - V5.9.4 PKG117 (backfilled from `bejson_project.json`; no entry was written at the time)
- Integrate CMS MTV Scaffolding Engine family (Lib_PY/CMS), pre-built taxonomy archetypes, 105 MFDB v1.40 models, 13 canonical BEHTML templates, and admin dashboard.
---

## 2026-11-02 - V5.9.3 PKG116 (backfilled from `bejson_project.json`)
- Add Standards stateful loaded chamber logging module, unit tests, and multi-language conformance suite.
---

## 2026-11-01 - V5.9.2 PKG115: Automated Video Presentation Export & Custom Slide Dwell Durations
- **Slide Dwell Duration Video Compilation (`Lib_PY/Graphics/lib_bejson_Graphics_graphics_core.py` 1.1.0 -> 1.2.0):** Extended `compile_frames_to_mp4()` and `compile_frames_to_webm()` to support slide dwell durations (4s, 8s, 12s, etc.) via dynamic loop + concat filter complexes, and added high-level `compile_presentation_slides_to_video()` and `async_compile_presentation_slides_to_video()`.
- **Field Map Doc Detection (`Lib_PY/Graphics/lib_bejson_Graphics_graphics_schemas.py`):** Enhanced `build_field_map_105()` to accept both raw `fields` arrays and full BEJSON document dictionaries across 104 and 105 series.
- **Unit Testing Suite (`Lib_PY/Graphics/tests/test_graphics_validator.py`):** Added `test_video_compilation_with_dwell_durations` verifying frame-accurate MP4 video compilation under custom dwell constraints (12/12 unit tests passing).

---
- **Graphics Domain Slide Archetypes & Family Registry Storage (`Lib_PY/Graphics/lib_bejson_Graphics_graphics_canvas_templates.py`, `Lib_PY/Graphics/canvas_templates_registry.105a.bejson`):** Registered 5 canonical 16:9 (`1280x720`) branding slide archetypes (`title_cover`, `architecture_3_pillar`, `feature_matrix`, `metrics_kpi_dashboard`, `summary_conclusion`) into the family registry `canvas_templates_registry.105a.bejson` with live HTML/SVG stage generation, category `branding_slide`, dynamic renderer resolution, and zero circular import overhead.
- **Procedural Branding Slide Renderers (`Lib_PY/Graphics/lib_bejson_Graphics_graphics_core.py`):** Added 5 vector renderers adhering to Policy §8.1 Tri-Color palette (`render_branding_title_slide_svg`, `render_branding_architecture_slide_svg`, `render_branding_feature_slide_svg`, `render_branding_metrics_slide_svg`, `render_branding_summary_slide_svg`).
- **Slide Timeline Schemas & Header Differentiation (`Lib_PY/Graphics/lib_bejson_Graphics_graphics_schemas.py`, `Lib_JS/Graphics/lib_bejson_Graphics_graphics_schemas.js`):** Added `GRAPHIC_SLIDE_FIELDS` with unique UUIDs (`9f6a7b8c-6666-4000-8000-000000000001`..`0013`) including `remove_frame_source` boolean column. Added `create_branding_slide_deck_105a` enforcing custom headers for Format 105a and strict entity table standard (no custom headers) for Format 105.
- **Two-Tier Barrier Validation & Records Type Expansion (`Lib_PY/Graphics/lib_bejson_Graphics_graphics_validator.py`, `Lib_JS/Graphics/lib_bejson_Graphics_graphics_validator.js`):** Added `GraphicSlideRecord` and `BrandingSlideRecord` to `VALID_GRAPHICS_RECORDS_TYPES`, passing both Core family and Graphics domain validation with 0 errors.

---

## 2026-11-01 - V5.9.0 PKG113: Graphics Domain timeline schema, frame duration quantization, Barrier of Entry validators, and procedural SVG renderers
- **Graphics Domain Timeline Schemas & MFDB Manifest (`Lib_PY/Graphics/lib_bejson_Graphics_graphics_schemas.py` 1.0.1 -> 1.1.0, `Lib_JS/Graphics/lib_bejson_Graphics_graphics_schemas.js`):** Added canonical `GRAPHIC_ANIMATION_TIMELINE_FIELDS` definition (`frame_index`, `timestamp_ms`, `frame_duration_ms`, `fps`, `seek_progress`, `rotation_deg`, `scale_factor`, `opacity`, `svg_markup`, `frame_filename`, `is_rendered`, `checksum_sha256`), `remove_frame_source` boolean column, `compute_frame_timeline_105a()`, `create_svg_animation_timeline_105a()`, and `create_graphics_mfdb_manifest_105a()` supporting `Remove_Frame_Source: true` in 104a manifest headers.
- **Two-Tier Barrier of Entry Validators & Error Codes (`Lib_PY/Graphics/lib_bejson_Graphics_graphics_validator.py`, `Lib_JS/Graphics/lib_bejson_Graphics_graphics_validator.js`, `lib_bejson_Graphics_graphics_errors.py`):** Established dedicated Graphics Domain validator sourcing Core family validators (`validate_bejson`, `validate_mfdb_database`), enforcing error codes 500-519 (`E_GRAPHICS_CORE_VALIDATION_FAILED`, `E_GRAPHICS_INVALID_DIMENSIONS`, `E_GRAPHICS_INVALID_FRAME_SEQUENCE`, `E_GRAPHICS_INVALID_SVG_MARKUP`, etc.).
- **Procedural Vector Renderers & Frame Pruning (`Lib_PY/Graphics/lib_bejson_Graphics_graphics_core.py` 1.0.1 -> 1.1.0):** Added `render_spinning_cube_svg()` (isometric 3D vector wireframe with rotating faces and Tri-Color laser accents) and `render_radar_scanner_svg()` (tactical sweep arc with concentric reticles and sweep blips), and frame source pruning via `_prune_frame_sources()` when `remove_frame_source=True`.
- **Package Exports (`Lib_PY/Graphics/__init__.py` 1.0.1 -> 1.1.0):** Exported `compute_frame_timeline_105a`, `create_svg_animation_timeline_105a`, `create_graphics_mfdb_manifest_105a`, `render_spinning_cube_svg`, `render_radar_scanner_svg`, `validate_graphics_barrier`, `bejson_graphics_validator_validate_doc`, and error constants.
---

## 2026-10-30 - V5.8.1 PKG112: review fixes after third-party audit (versioning, FK/escape parity, absolute-path hole)
- **Versioning:** bumped the 14 files edited by the V5.8.0 work without a header change (MFDB validators in PY 2.4.1 / JS 2.2.0 / TS 2.4.0 / SH 2.5.0, `mfdb_core` TS 2.3.5 / SH 2.3.1, TS types 2.9.1, Canvas/Graphics 1.0.1); each has a per-file changelog line and a fresh RELATIONAL_ID. Removed shipped `__pycache__` folders.
- **SECURITY (all languages):** an absolute `file_path` (or `Parent_Hierarchy`) pointing at an existing file outside the database root validated as VALID in the Python reference and JS. `lib_bejson_Core_bejson_path_guard.py` 1.3.1, JS/TS `_escapesRoot` and the SH validator now treat absolute paths as escaping the root. The escape error carries `[33]` in PY and SH (JS/TS already did).
- **Parity fixes found by the extended conformance corpus (98 manifest + 11 FK cases, PY/JS/TS/SH):** explicit `fk_on_delete: null` is invalid (TS/SH silently defaulted it to `restrict`; PY/JS reject); SH now stops at manifest-level errors before entity checks like PY (no cascading [34] on a duplicate); TS reports a root-escaping `Parent_Hierarchy` as [38] only (was [36]+[38]) and an orphan as [37] when `resolvedPaths` is given.
- **Cross-checked, no change needed:** JS `mfdb_validator_check_referential_integrity` equals Python on all 11 FK cases; TS empty `entity_name`/`file_path` rule (41) and path-escape rule equal Python.
- **Tests:** PY +2, JS +1, TS +4 (spec levels) +1 section (phase 6), SH +2 (spec levels) +2 (phase 6). The new TS/SH `fk_on_delete` tests and the PY absolute-path test fail on the pre-fix code.
- **Not changed (by design):** TS `checkReferentialIntegrity` is a pure function over loaded documents, so it does not report an unreadable entity file ([33]); `validateDatabase` does. Where an entity is not valid base BEJSON, each language reports it in its native registry (PY no code, JS [31], TS BEJSON numeric codes); only the verdict is compared.
- **Not done:** `BEJSON/` self-tracking MFDB ledger was not regenerated for this entry.
---

## 2026-10-30 - V5.8.0 PKG111: Taxonomies suffix-only rules, Canvas/Graphics cased module standardization & README reconciliation
- **Section 3 (`Taxonomies` suffix-only rules):** Updated `Lib_PY/Taxonomies/lib_bejson_Taxonomies_core.py` (`3.0.0` -> `3.1.0`) to register 7 additional suffix-only rules in `DEFAULT_SUFFIX_RULES` (`_amount` -> `number`, `_ratio` -> `number`, `_date` -> `string`, `_duration` -> `number`, `_hash` -> `string`, `_json` -> `string`, `_list` -> `array`) without altering `VALID_FIELD_TYPES`, and replaced positional row indexing in `bejson_taxonomies_core_read_definition` with O(1) `bejson_core_get_field_map(doc)`. Verified 22/22 `test_taxonomies.py`, 17/17 `test_fieldsets.py`, and 53/53 `Tax_Scaffolds` tests.
- **Section 4 (`Canvas` & `Graphics` cased name standardization & `Records_Type` fix):** Fixed `"Record_Type"` -> `"Records_Type"` in `Lib_PY/Canvas/lib_bejson_Canvas_canvas_schemas.py`, `Lib_JS/Canvas/lib_bejson_Canvas_canvas_schemas.js`, and `Lib_JS/Graphics/lib_bejson_Graphics_graphics_schemas.js`. Standardized all imports and removed 8 lowercase forwarding stubs (`lib_bejson_graphics_*.py`, `lib_bejson_canvas_*.{py,js}`) and 2 redundant `.104a.bejson.txt` chunk dumps in `Taxonomies/` and `Tax_Scaffolds/`.
- **Section 6 (`README.md` & `BEJSON/` reconciliation):** Reconciled all `libraries_105/README.md` discrepancies (version/package badge `V5.8.0-PKG111`, module versions across PY/JS/TS/SH, `bejson_core_define_field` signature without `fk_target_field_uuid`, canonical `E80`–`E85` error codes, `mfdb_version="1.40"` note, Nested 104 serialized string cell note, and complete directory tree including `Standards`, `Taxonomies`, `Tax_Scaffolds`, `Canvas`, and `Graphics`). Synced `BEJSON/` self-tracking MFDB (`12` families, `121` changes).
---

## 2026-10-29 - V5.7.0 PKG110: MFDB spec + 104/105 parity patch v3 & data validation
- **Applied `bejson_mfdb_spec_js_ts_sh_patch_v3`:** `Lib_JS/Core/lib_bejson_Core_bejson_validator.js` (3.4.0 -> 3.4.1), `lib_bejson_Core_mfdb_validator.js` (2.1.4 -> 2.1.5), `Lib_TS/Core/lib_bejson_Core_bejson_validators.ts` (2.3.0), `lib_bejson_Core_bejson_core_105.ts` (1.4.0), `lib_bejson_Core_bejson_core.ts` (2.3.0), `lib_bejson_Core_mfdb_validators.ts` (2.3.0), `Lib_SH/Core/lib_bejson_Core_bejson_validator.sh` (2.5.0), `lib_bejson_Core_mfdb_validator.sh` (2.4.0), `lib_bejson_Core_bejson_core.sh` (2.2.0), `lib_bejson_Core_mfdb_core.sh`, plus new SH (37 + 17) and TS (18 + 14) test suites.
- **Validated all 11 BEJSON files and `BEJSON/104a.mfdb.bejson`:** Fixed `"Record_Type"` -> `"Records_Type"` key in `Lib_PY/Graphics/canvas_templates_registry.105a.bejson`, `lib_bejson_Graphics_graphics_canvas_templates.py`, and `lib_bejson_Graphics_graphics_schemas.py`.
- **Cleaned repo:** Deleted stray `Core.zip` and `Lib_JS.zip` inside `Lib_JS/`.
---

## 2026-10-27 - V5.6.1 PKG109: package cleanup
- **Applied** the Standards family and ledger updates (V5.6.0 PKG108) on top of Libraries_1.zip. Your Graphics edits and every other file in the upload are untouched.
- **Removed (verified redundant or regenerable; all ignored by .gitignore):** all `__pycache__/` and `.pytest_cache/` folders; `Lib_JS/Core.zip` and `Lib_JS/Lib_JS.zip` (snapshots from 2026-10-17: 16/17 members identical to the tree, the other 4 are older versions, e.g. JS Core 2.2.2 vs 3.6.0 in the tree; nothing unique); `Lib_PY/Taxonomies/Chunked_Taxonomies.104a.bejson.txt` and `Lib_PY/Tax_Scaffolds/Chunked_Tax_Scaffolds.104a.bejson.txt` (every embedded file is byte-identical to the live source; regenerate with the chunker if needed).
- **Left alone, for your decision:** `Lib_PY/Graphics/` holds two naming lineages side by side (`lib_bejson_Graphics_graphics_*` and `lib_bejson_graphics_*`, both git-modified).
---

## 2026-10-27 - V5.6.0 PKG108: Standards finished (filters, export, archiving)
- **Shared filters:** one implementation (`_export.bejson_standards_export_filter_rows`) behind `read_logs` and `export_logs`: min_level, max_priority, subsystem, actor, **session, process_id, event_key, since/until** (new), category, flag. Invalid values raise 258 at call time; the public functions return [] / an error dict instead of raising.
- **NEW `lib_bejson_Standards_export.py`:** json (default, streamed array), ndjson (streamed), markdown, html. Destinations: text, stream, or file (atomic replace; 0600 from the first byte when secure; refuses to overwrite a registered log or archive file). Markdown/html escape every value, omit context unless asked; html is self-contained with no script and a CSP meta; light/dark tri-colour palette; `sort="priority"`, `limit`, `include_archives`.
- **Secure export:** `secure=True` required; destination may not be the main log or inside the main archive tree (E261); no `secure_path` => E256.
- **Archiving:** `archive_dir` + `archive_period` (daily / ISO weekly / monthly, UTC) on `configure_sink`; closed periods move to `<stem>-<key>.bejson` (104a, same schema, `Log_Is_Archive`, `Log_Archive_Period_Key`, no row cap) at flush time or via `bejson_standards_archive_now(include_current=)`; `bejson_standards_list_archives`. Row-cap overflow is archived before the trim; an archive failure aborts the write and the rows stay buffered (E260). Idempotent (exact-row de-duplication); archives written before the live commit. `archive_keep_periods` prunes only verified archives of this log and is off by default. Secure logs archive only into `secure_archive_dir` (separate tree, 0600/0700); without one they stay ring-only.
- **Validator:** period math (`period_start`, `period_key`), archive-aware audit (archives are not row-capped; header key checked), option checks. **Core:** archive write/close/list/prune, overflow hook, single clock (`bejson_standards_core_now`).
- **Error codes 258-261** (block 250-269, 250-261 assigned). Registries: libraries_105 `errors.bejson` +4 (290 rows); libraries_104 aggregate +12 (250-261, now reserved; manifest 416) with its own tracker/change-log entry (5.2.1 / PKG9).
- **Tests:** 112 (Standards); Core (11 suites) and Taxonomies (2) re-run green against this tree's Core. TS/Bash parity still deferred.

---

## 2026-10-27 - V5.5.0 PKG107: Lib_PY/Standards (standardized logging sink)
- **NEW `Lib_PY/Standards/`** (PY only; TS/Bash parity deferred): `_errors`, `_validator`, `_core`, `_registry` modules, `__init__.py`, `README.md`, `tests/test_standards.py` (67 tests). Consolidates the in-chat drafts PKG105 (v1) and PKG106 (v2); this is the first release of it in the tree.
- **Storage:** one BEJSON 104a document per log file (`Records_Type ["StandardsLogEntry"]`); header keys `Log_Row_Cap` (default 10000), `Log_Min_Level`, `Log_Schema_Version` ("3.0.0"), `Log_Is_Secure`. No `_` keys persisted.
- **Schema v3 (17 columns), domain grammar `log_<role>_<attribute>_<suffix>`:** `event` (timestamp, level, priority, key, category, subject, message, error code, context, flags, secure flag), `sender` (subsystem, actor, session, process id), `target` (uuid fk), reserved Z-space slot (always null). Required tier: timestamp, level, key, message, subsystem, process id; everything else null unless supplied, validated when present. `_text`, `_payload`, `_flag` suffixes declared locally; all 17 names pass `bejson_taxonomies_check_field_name`.
- **Priority:** integer 1-4, stored only when given; effective value derived from level at read time (FATAL 1, ERROR 2, WARN 3, INFO/DEBUG 4); `read_logs(max_priority=...)`.
- **Writes:** buffered; one PID-locked read-modify-write per batch (size 25 / 5 s / ERROR+ / flush / read / exit). Measured: 1000 logs 3.25 s unbatched vs 0.16 s at batch 25. Oldest rows trimmed past the cap.
- **Secure routing:** `secure=True` goes only to `secure_path` (own row cap, 0600 file, 0700 new directory; warns once where modes are unenforceable). No secure_path => refused (E256); engine refuses secure/non-secure mixing (E257); main log gets a redacted placeholder row unless `secure_placeholder=False`; audits enforce file kind from `Log_Is_Secure`.
- **Filters:** `read_logs(min_level, subsystem, category, actor, flag, max_priority, secure)`. **Handler:** `BEJSONLogHandler` maps stdlib records and `extra=` onto all fields.
- **Migration:** v1 (10-col) and v2 files migrate on first write BY NAME via `LEGACY_RENAMES`; audit flags legacy files.
- **Error block 250-269** (250-257 assigned). Checked against both trees: Core 1-99, Core_Nesting 130-159, Core_Extension 160-189, AI 200-235, Cognition 270-289, BEHTML 300-329, BEHTML_IDE 330-359, Terminal_Menus 360-389, Diagrams 420-435, Bookmaker 450-479, Lists 480-499. An earlier draft used 180-199, which overlaps Core_Extension.
- **Registries:** `errors.bejson` +8 rows, `families.bejson` +1, manifest counts synced (Errors 286, Families 6). libraries_104's aggregate registry was NOT touched: add the 250-257 rows there to reserve the block.
- **Core / Taxonomies / Canvas / Graphics:** untouched; Core (11 suites) and Taxonomies (2 suites) re-run green against this tree's Core.

---

## 2026-10-25 — Canvas Family & SVG Animation Studio Integration
- **NEW `Lib_PY/Canvas/`:**
  - `lib_bejson_Canvas_canvas_schemas.py`: Canonical BEJSON 105a `CanvasStudioConfig` and `CanvasFrameSequence` schemas with UUIDv4 `field_uuid` allocations, offset row caching, and sequence math.
  - `lib_bejson_Canvas_canvas_templates.py`: Catalog, discovery, and runtime HTML instantiation for 9 production canvas stages and seamless repeating texture tiles.
  - Sibling aliases `lib_bejson_canvas_schemas.py` and `lib_bejson_canvas_templates.py`.
- **NEW `Lib_JS/Canvas/`:**
  - `lib_bejson_Canvas_canvas_schemas.js`: Full Node.js/browser parity for 105a canvas config creation, field mapping, and validation.
  - `lib_bejson_Canvas_canvas_templates.js`: Template catalog, root discovery, and stage HTML renderer.
  - Sibling aliases `lib_bejson_canvas_schemas.js` and `lib_bejson_canvas_templates.js`.
- **NEW SVG Graphic Animation Studio:**
  - `playwright_canvas_studio.py`: Deterministic headless capture engine controlling animation duration, FPS, seek ratio (`window.seekProgress`), dimensions, and multi-frame sequence rendering.
- **NEW Skill `canvas-animation-studio`:**
  - Installed at `~/.gemini/config/skills/canvas-animation-studio/` and `/storage/emulated/0/Admin/Dev/Skills/agy-consolidated/canvas-animation-studio/`.

---

## 2026-10-18 — Unified 104 (v5.2.0 PKG8) + 105 (Integrity Era) Parity Build in Stage
- **Rebuilt** `libraries_105_stage` from the full `libraries_104` v5.2.0 PKG8 baseline (all 20 Python families, 8 JS families, 6 TS families, 7 SH families, plus `Lists` split and `Core` nesting merge) combined with all `libraries_105` Format 105 ("Integrity Era") and MFDB v1.40 Referential Integrity modules, functions, and test suites.
- **Core Parity (PY/JS/TS/SH):**
  - Preserved O(1) `_FieldMap` / `_BEJSON_OWNED_MAPS` / `WeakMap` field-map caching across 104/104a/104db and `by_name` / `by_uuid` / `by_name_row` self-maintaining caches across 105/105a/105db.
  - Unified validator rules across all 4 languages: reserved `_` key rejection on persisted files, in-memory `_bejson_field_map` integrity verification, strict `Format_Creator === "Elton Boehnen"` enforcement, `bejson_validator_validate_object` for nested cells, and `check_105_strict_integrity` (E90-E95 / Fail-on-Switch).
  - Unified `Core_Nesting` into `Core` (`lib_bejson_Core_bejson_core_nesting.{py,js,ts,sh}`) and `Lists` into `Lib_*/Lists/lib_bejson_Lists_list_validator.{py,js,ts,sh}` (removed obsolete `Lib_*/Core/lib_bejson_Core_bejson_list_validator.*`).
  - Merged `BEJSON/data/*.bejson` MFDB registries (`errors.bejson` = 426 rows, `dependencies.bejson` = 225 rows, `library_changes.bejson` = 178 rows, `families.bejson` = 37 rows, `metadata.bejson` = 28 rows) and synced `BEJSON/104a.mfdb.bejson`.
- **Verification:** All Python (229 tests), JavaScript (8 suites), TypeScript (8 suites), and Bash (8 suites) tests pass 100%.

---

# Change Log

## Stress-suite follow-up (2026-10-12)
- NEW `Lib_PY/Core/tests/run_stress.py`: one-click launcher, no arguments/prompts/paths. Picks a fresh seed, scale 3, runs the whole stress suite, prints a summary, writes `tests/stress_reports/` (log per run + `last_run.json`), exits 0/1. If the previous run FAILED, that seed is replayed first automatically. Optional `--scale/--seed/--runs`.
- NEW `Lib_PY/Core/tests/test_stress_suite.py` (23 tests; STRESS_SEED / STRESS_SCALE): multi-process + thread lock races, stale-reclaim storms, crashed holders, 105/105a/105db column fuzz, cascade fuzz vs independent reference model with injected commit failures, env-parser payload corpus + fuzz, parse_json fuzz and large-doc memory ratio.
- FIX (found by the suite) PY `ResilientPIDLock` 3.5.2->3.5.3: reclaim was identity-blind between observe and rename; under crash storms ~3 of 25 runs showed two processes inside the critical section or a worker dying on a vanished lock dir. Reclaimers are now serialised by a short-lived `.reclaim` guard dir and re-verify (token+pid) under it; `acquire()` retries if its lock dir vanishes before meta is written. 30/30 clean runs at STRESS_SCALE=3 afterwards.
- FIX (found by the suite) PY `mfdb_core_delete_entity_record_105` 3.0.2->3.0.3 and JS `mfdb_core_delete_entity_record_105` 2.4.2->2.4.3: snapshot/rollback now always taken. Previously a leaf delete (no cascade ops) that failed while syncing the manifest count left the entity file changed and the manifest stale. SH already snapshotted unconditionally.

## Adversarial-review remediation (2026-10-09)
Base: `533afcae-libraries_105.zip` (latest upload; the review targets this base).
No `bejson_project.json` in the archive, so no Project/Package version bump; per-file Version patch-bumped.

- F1 105db row-offset desync (PY/JS/TS/SH): absolute column = 0 for Fields[0] (Record_Type_Parent), i+1 for 105/105a, i+2 elsewhere in 105db. PY core, mfdb_core, mfdb_validator; JS core, mfdb_core; TS core_105, field_map, mfdb_core, mfdb_validators; SH core, mfdb_core, mfdb_validator. `remove_field` refuses the 105db discriminator.
- F2 non-transactional cascade delete (PY/JS/SH): plan-then-commit with byte snapshot and rollback; sibling restrict now leaves every file untouched. TS is in-memory/immutable, unaffected.
- F3 `exec()` in `source_env` (PY): replaced with ast/literal_eval parser; whole-file refusal.
- F4 `ResilientPIDLock` (PY): atomic tombstone-rename reclaim, per-acquisition token, ownership-verified release; `PermissionError` = alive.
- F5 plaintext password in PBKDF2 key cache (JS/TS): HMAC-SHA-256 fingerprint under a non-extractable per-process key; `clearKeyCache()` exported.
- Hardening: PY `parse_json` uses `raw_decode` (no full-text slice copy). JS/TS flock declined (no stdlib flock in Node).
- Tests: new `test_adversarial_remediation*` for PY (29), JS (6), TS (5), SH (6); three tests that asserted the old buggy offset corrected (PY format105, JS cache, TS/SH auto_field_map).

## V11-PKG103 — Consolidation merge (2026-10-06)
Merged the two diverged tracks: V10-PKG102 (this package's own forward work —
Phase 6 Referential Integrity, validator fixes, error codes 43-47/80-85, etc.,
all of it kept as-is) + the 7 silent-exception logging fixes from V6-PKG101
that had been reverted/lost somewhere along V10's history. Nothing from
V10-PKG102 was removed or rewritten — only logging.debug()/console.debug()
calls were re-added to the specific except/catch blocks listed below.

### Re-applied (previously lost)
- PY `lib_bejson_Core_bejson_chunking.py` 1.9.0→1.9.1: 3 sites (scan skip, sticky-manifest fast path, lock-release header-clear cleanup).
- PY `lib_bejson_Core_bejson_core.py` 3.5.0→3.5.1: 2 sites (lock-owner liveness retry, field-map cache attach).
- PY `lib_bejson_Core_bejson_env.py` 2.1.2→2.1.3: 1 site (source_env search-path loop); `import logging` restored.
- PY `lib_bejson_Core_mfdb_core.py` 3.0.0→3.0.1: 14 sites across _read_file_content, mount's sticky fast path, resurrect_file, mfdb_core_discover, _mfdb_core_repair_hierarchy, mfdb_federation_push_config cleanup, 3 debug-flag helpers, _mfdb_meta_auto_trim, _mfdb_debug_schema_snapshot (inner catch), mfdb_core_get_debug_log, mfdb_core_clear_debug_log, mfdb_core_detect_schema_drift.
- JS `lib_bejson_Core_bejson_chunking.js` 1.8.0→1.8.1: unmount's lock-release header-clear cleanup.
- JS `lib_bejson_Core_bejson_core.js` 2.2.0→2.2.1: `_bejson_hide` field-map cache attach (re-applied onto the newer Object.defineProperty implementation).
- JS `lib_bejson_Core_mfdb_core.js` 2.4.0→2.4.1: 5 sites (federation temp-cleanup, meta auto-trim, nested schema-snapshot x2, schema-drift check).

All 7 PY files re-verified with `python3 -m py_compile`, all 3 JS files with `node -c`, before packaging.

### Verified already intact from V6-PKG101 (no action needed)
- C1 error-code renumbering (90-94→110-114): superseded cleanly by 2.9.0's later removal of the schema-constraint codes; no collision.
- H1 SH `mfdb_validator_validate_database`/`validate_entity_file`: present.
- H3 (8 Gaming-labeled JS files under Lib_JS/Core): still absent.
- M2 TS index exports (`bejson_core_105`, `check105StrictIntegrity`, `check105SchemaConstraints`): present.

## V10-PKG102 (supersedes three earlier deliveries that were all mislabeled V10-PKG101; this one contains everything below)
##   (history: V10-PKG101 content) - 2026-10-03
### Fixed (verified defects)
- JS mfdb_core 2.4.0: unconditional `window.JSZip` crashed Node on load (ReferenceError).
- TS mfdb_core 2.3.3: registerEntity default record_count 0 (was null -> NaN -> "Coercion failed").
- TS mfdb_core 2.3.3 (NEW finding): debug section used un-imported `fs`/`path`; debug system could never enable in Node. Also fixed a TS2352 cast.
- SH bejson_validator 2.2.0 (NEW finding): record-length check ignored 105 row offsets, so every populated 105 file failed validation (also broke validate_database on 105 MFDBs).
- PY schema 2.3.0: extract() was a shallow copy aliasing Fields.
- JS validator 2.1.0 (NEW finding): module had NO exports, so parse.js / list_validator.js / mfdb_validator.js received undefined and JS validation was dead. Exports added.
- SH validator 2.3.0 (NEW finding): no field-type check at all, so type "any" was accepted. Closed set enforced (E_INVALID_FIELDS=6).
### Verified clean (no change needed)
- No Gaming (or any non-Core family) import/require/source in TS, JS, PY or SH; only comments mention it.
- PY and TS validators already reject type "any".
- JS validator 2.2.0: now accepts 105/105a/105db (parity with PY/TS): strict integrity (unique field_uuid, unique record_uuid, Fail-on-Switch), 105-aware row length and type checks, 105db discriminator check. 28 tests, including documents produced by the real PY upgrader.
- SH validator 2.2.0 row-length fix corrected during verification: 105db rows are fields+1, not fields+2 (real PY-upgraded 105/105a/105db docs now validate in SH, JS and TS).
### Known gap / needs your decision
- PY core (and the JS/TS/SH field-map caches mirroring it) treat 105db as a +2 offset: resolve_field_index('val') returns 3 and test_offset_is_2_for_105db asserts it. But the PY upgrader and add_record_105 produce rows [discriminator, uuid, ...Fields] where Record_Type_Parent is Fields[0], so 'val' actually lives at column 2. Result: field-index/write_cell on 105db would hit the wrong column. NOT changed (the PY test encodes it and it touches core semantics) -- confirm which layout is canonical.
### Added
- JS: 105 uuid CRUD in core 2.2.0; Phase 6 RI in mfdb_core; error codes 43-47, 80-85 (errors 2.4.0).
- SH: Phase 6 RI in mfdb_core 2.3.0; mfdb_validator_check_referential_integrity + live strict_fk (validator 2.3.0).
- PY: schema API parity. Tests: JS/SH test_phase6_ref_integrity, PY test_schema_api.
- Release_Version 300 on PY __init__, JS bejson_cache.test, TS index; showcase headers completed.
### Audit items found STALE
- "11 PY test modules use exec()": archive contains 3 PY test modules, none use exec(); all 148 tests pass. Nothing to rewrite.
- SH tests "hardcoded paths / duplicate folders": only one SH test file ships (test_auto_field_map.sh); not reproduced.
### Not done
- dependencies.bejson / families.bejson regeneration; JS/SH Phase 4 upgrade-to-105.
- Header Contact email (eltonboehnen@gmail.com) differs from policy (boehnenelton2024@gmail.com) across all files; left as-is, needs your call.

---

# libraries_104 Change Log

## 2026-10-16 — v5.2.0 PKG8: nesting_query merged into core_nesting; nesting uses Core validator/field map; Bash + cache fixes

- **Merged** `lib_bejson_Core_bejson_nesting_query.{py,js,ts,sh}` into `lib_bejson_Core_bejson_core_nesting.*` (0.6.0). Query files removed, **no alias** (breaking; nothing in the bundle used them but the tests). Query API (`bejson_nesting_query`, `_get_path`, `_query_summary`, `QueryMatch`) is now in core_nesting; JS and TS export `E_NESTING_QUERY_*` from it too.
- **Core reuse (PY/JS/TS):** nested-cell validation calls the Core validator (PY `validate_bejson`, JS new `bejson_validator_validate_object`, TS `validate104`); field maps use the Core field-map cache (key `_bejson_field_map` replaces `_nesting_field_map` / `_nestingFieldMap`). Local `_build_field_map` / `_quick_validate_104` copies removed. **Bash** keeps its local validator: the Core Bash validator is file-based and cannot validate an in-memory cell.
- **Fixed — stale cache:** with no `RELATIONAL_ID` the fingerprint hashed only `Fields`, so two different documents with the same schema shared NestMap cache entries (the second scan returned the first one's results) and same-schema nesting could look circular. Now hashes Fields + Values (all four languages).
- **Fixed — Bash:** (1) the mandatory-key jq test ran against the key string, so every nested doc was rejected and scan found 0 cells; (2) `(( valid++ )) || (( invalid++ ))` also counted every first valid cell as invalid; (3) query skipped null/false cells and returned strings — now raw JSON, 2 matches in the smoke fixture like PY/JS/TS. Both former expected-failure checks are real passing checks.
- **Core JS:** validator `Format_Creator` must equal `Elton Boehnen` (was any string; PY/TS/SH already enforced it); new `bejson_validator_validate_object` (isolated, preserves the caller's validator state).
- **Error registries:** JS +4 codes (MFDB 57-60), Bash +7 (17-19, 57-60); PY, JS, Bash, TS now agree (66 codes).
- **Tests:** two new behavior tests per language (Core validator rules reach nested cells; no cache sharing). PY 7, JS 7, TS 7, Bash 6 nesting checks pass; all other suites pass; `tsc` 0 errors.
- Registries: dependencies (6 rows replaced), library_changes (+7), manifest counts. Not touched: `MFDB_Libraries.mfdb132.bejson` snapshot, `_nestingFieldMap` allowance in the PY/TS/JS validators (harmless, kept for compatibility), `Lib_TS/Lib_TS.zip` and `Lib_TS2.zip` (old snapshots from your copy, carried over as-is).

## 2026-10-16 — v5.1.0 PKG7: nesting errors folded into Core error files; Lib_PY/AI synced to CLI_AI V2.13.2 PKG33

### 1. Core nesting error codes now live in the standard Core error file
- Codes `E_NESTING_*` 130-139 (names and values unchanged) moved into `Lib_PY/Core/lib_bejson_Core_bejson_errors.py` (2.5.0), `Lib_JS/Core/lib_bejson_Core_bejson_errors.js` (2.4.0), `Lib_SH/Core/lib_bejson_Core_bejson_errors.sh` (1.6.0) and, for TS (which has no errors file; its Core codes live in `types.ts`), `Lib_TS/Core/lib_bejson_Core_bejson_types.ts` (2.5.0, `CORE_NESTING_ERRORS`).
- **Removed:** `lib_bejson_Core_bejson_nesting_errors.{py,js,ts,sh}`. **Breaking, no shims:** anything importing/sourcing those files must use the Core error file (TS: `CORE_NESTING_ERRORS` from `lib_bejson_Core_bejson_types`). Nothing inside this bundle still references them.
- Re-pointed: `core_nesting` 0.5.0 -> 0.5.1 and `nesting_query` 0.2.0 -> 0.2.1 in all four languages (in-code VERSION constants updated to match); smoke tests 1.0.0 -> 1.0.1. JS keeps its exported `NESTING_ERRORS` as the `E_NESTING_*` subset so that API is unchanged.
- Registries: 8 `dependencies` edges re-pointed, 4 Core `families` notes reworded, 12 `library_changes` rows added, manifest record counts updated. Error-registry rows for 130-139 unchanged (still family Core).
- Verified: nesting smoke tests PY 5/5, JS 5/5, TS 5/5, SH 3 ok + 2 expected-fail (identical to the pre-change baseline); full PY/JS/SH/TS test suites green; `tsc` 0 errors.

### 2. Lib_PY/AI updated from CLI_AI V2.13.2 PKG33 (verbatim copies)
- Updated: `ai_constants` 1.0.0 -> 1.2.1, `ai_dispatch` 1.7.0 (same version number, newer content: adds `geminirest`), `bejson_grok` 2.1.0, `bejson_groq` 3.1.0, `bejson_huggingface` 2.1.0, `bejson_ollama` 1.1.0, `bejson_openrouter` 3.2.0, `bejson_tokenrouter` 1.1.0, `gemini_standard_profiles` 3.1.0.
- New: `ai_context_files` 1.0.0, `ai_structured_instruction` 1.0.0, `ai_structured_reception` 1.0.0, `bejson_geminirest` 1.1.0; config defaults `ai_constants.bejson` (15 rows), `ai_keywords.bejson`, `ai_knowledge_pool.bejson` (both empty).
- All 13 files are byte-identical to CLI_AI; all 32 `lib_bejson_AI_*` modules import cleanly.
- **Not changed (left for your decision):** `bejson_provocative.py` (CLI_AI removed this provider on 2026-08-21), `ai_tool_system.py`, `bejson_gemini_tts.py` and root `gemini_model_registry.104a.bejson` exist only here, so they stay untouched. `ai_dispatch`, `gemini_standard_profiles` and `ai_context_files` headers have no `Release_Version: 300` line (CLI_AI's content copied as-is). The library's previous `ai_dispatch` carried the same 1.7.0 / RELATIONAL_ID but lacked the `geminirest` adapter.
- Not touched: `BEJSON/MFDB_Libraries.mfdb132.bejson` snapshot (already stale before this change), `Core/__pycache__`, tracker's second `Values` row.

## 2026-10-16 — v5.0.0 PKG6: field-map integrity follow-up (five open items)
- **`_`-key rule unified** (CLI 1.4.3, PY validator 2.2.7, JS 2.0.6, TS validators 2.0.6, Bash validator 2.1.5): persisted input rejects any top-level `_` key; in-memory objects accept only `_bejson_field_map` (verified against Fields), `_nesting_field_map` (PY), `_nestingFieldMap` (JS/TS). **Behaviour change:** 104a files carrying other `_` custom headers are now rejected by the library validators (they were accepted before; the CLI already rejected them).
- **JS validator exports** its API (UMD-like). mfdb_validator, parse and Lists were receiving `undefined` functions before. The appended-export workaround in the JS test is gone; the Lists test that asserted "exports nothing" now asserts the exports exist.
- **MFDB tests added** (PY, JS, TS, Bash). Bugs they exposed and fixed: JS `mfdb_core` threw ReferenceError on load under Node (`window.JSZip` unguarded, now 2.3.5); JS `_atomicWrite` was called 13 times and never defined, so federation and debug were dead (now defined, strips `_` keys); JS `create_connected_slave_entity` called `init_entity_file` with the wrong arguments (now takes an options argument); TS validator rejected every valid `../104a.mfdb.bejson` Parent_Hierarchy (depth now starts at the entity's directory, validators 2.1.5); Bash schema snapshot piped plain-text names through `jq '.[]'` and wrote nothing, and add/remove record were never debug-logged (now 2.2.5).
- **tsc: 0 errors** with `@types/node` (`Lib_TS/tsconfig.json` added). The 35 errors were `mfdb_core.ts` using `fs`/`path` it never imported (a real bug: the debug helpers threw and `catch {}` hid it) plus one bad cast. The remaining 15 without `@types/node` were only missing Node typings.
- README section 2.4 documents the field-map rules and test commands. Tracker bumped to 5.0.0 / PKG6, Project_GUID unchanged.
- Open: tracker's second `Values` row (user's PKG5 note, 3 cells) makes the 104a tracker fail validation (pre-existing; not touched). Not fixed, out of scope: `lib_bejson_Core_bejson_bejson.js` contains ESM `export` lines (parse error under require()); `lib_bejson_Core_bejson_parse.js` line 157 uses `__filename` unguarded; TS validator does not check manifest `file_path` escaping the DB root (PY does).

## 2026-10-14 — Merge + registry/doc drift remediation
- **Merged** `libraries_104-nesting-in-core.zip` (Lists split + nesting-in-Core) onto the newer `libraries_104.zip` (env-fill / AI work of 2026-10-13). Three-way, file by file: every upstream change (Core `env` 2.3.0, AI `registry_base` 2.1.0, `genai` 2.2.0, `dev/Testing/env_fill`, `dev/change-log.md`, `checklist-20261013-223000`) kept byte-identical; nothing in Core logic altered by the merge. (The three "both changed" docs were git-untracked baseline files; content = baseline + my edits only.)
- **Registry reconciled with code** (`BEJSON/data`): families +4 (Animation SH, Bookmaker PY, Core_Extension PY, Projects PY were in the tree but unregistered); errors +35 rows (AI 220-224 transcribe / 230-235 TTS, Bookmaker 450-459, Core_Extension 160-166, Diagrams 420-421 / 431-435); Terminal_Menus 7 rows renumbered 340-346 -> 360-366 to match `lib_bejson_TerminalMenus_bejson_errors.sh`; AI `registry_base` -> Core `core`/`env` dependency rows added; library_changes +4 (env 2.3.0, registry_base 2.1.0, genai 2.2.0, this reconcile); manifest counts/Modified_At. Totals: families 33, errors 404, dependencies 215, library_changes 95.
- **Version sync:** in-code `VERSION` constants of the 7 nesting modules (PY/JS/TS core_nesting + nesting_query, SH nesting_query) now match their header versions (0.5.0 / 0.2.0); they had still said 0.4.1 / 0.1.1 after the move.
- **Docs:** README `Core_bejson_env.py` section 2.0.1 -> 2.3.0 and documents `source_env_fill()`.
- **Intended state (confirmed):** list validator = its own **Lists** family (removed from Core); nested = part of **Core** (`Lib_*/Core/lib_bejson_Core_bejson_{core_nesting,nesting_query,nesting_errors}.*`).
- **Not changed / still open:** see `BEJSON/dev/change-log.md` (2026-10-14 entries) — MFDB-132 snapshot, `.bejson_project.json` version mismatch, SH nesting `jq` defect, Core JS validator exports, 4 stale comments in frozen Core error files, README sections still describing pre-audit numbering, dependency-registry coverage gaps.

## 2026-10-14 — Core_Nesting family dissolved into Core (see BEJSON/dev/change-log.md for full detail)
12 files moved into `Lib_*/Core/` as `lib_bejson_Core_bejson_{core_nesting,nesting_query,nesting_errors}.*` (0.5.0 / 0.2.0 / 1.1.0); codes 130-139 unchanged; tests `Lib_*/Core/tests/test_nesting_smoke.*`.

## 2026-10-13 — Lists family split out of Core (see BEJSON/dev/change-log.md for full detail)
New `Lib_PY|JS|TS|SH/Lists/` (`lib_bejson_Lists_list_validator.*` 2.0.0, own errors 480-499, array-field check ported to all four); old `lib_bejson_Core_bejson_list_validator.*` removed from Core. Breaking rename, no shims. Tests: PY 12, JS 11, TS 9, SH 25.

## 2026-10-13 — Environment fill (3 files, additive)
- `Lib_PY/Core/lib_bejson_Core_bejson_env.py` 2.2.4 -> 2.3.0: new `source_env_fill()`; existing functions byte-for-byte unchanged.
- `Lib_PY/AI/lib_bejson_AI_ai_registry_base.py` 2.0.1 -> 2.1.0: fixed numbered-slot env scan being nested under `if self.env_var:`; registries now call `source_env_fill()` so secureenv_file.json keys are found; env keys de-duplicated.
- `Lib_PY/AI/lib_bejson_AI_bejson_genai.py` 2.1.5 -> 2.2.0: `GenAIKeyManager` reads `GEMINI_KEY_1..21` + secure-store fill.
- Added `dev/Testing/env_fill/test_env_fill.py` (13 tests) and `dev/checklist-20261013-223000.md`.
- Verified: all 43 Lib_PY AI/Core modules import before and after. Downstream consumers (every subclass of RoundRobinKeyRegistry: groq, openrouter, grok, huggingface, tokenrouter, ollama, ollamalocal, gemini; interactions, provocative, brain_helper) use unchanged signatures.
- Not changed: JS/TS/SH families (no equivalent code there), your uncommitted edits to Core core.py / .gitignore etc. were left exactly as uploaded.
- Tracker note: `.bejson_project.json` was NOT bumped — its header (2.0.0 / PKG 5) and its row (4.0.0 / PKG 4) already disagree, so I left the tracker for your registration CLI to reconcile.

## V5.9.25 / PKG162 (Release 320) - 2026-12-15
- **Re-Audit Closure (N1, N2, N3, N6, N7, N8)** - `REM-018` held until verified.
- **Executed Verification Counts**: `run_tests.sh --all` passed **46/46 Core suites (593 cases)** [PY 18 suites / 336 cases, JS 10 / 45, TS 9 / 130, SH 9 / 82; 0 zero-collection false greens] + **3/3 Conformance gates**: **73/73** `spec_seed` 4-language differential parity cases (`dev/metrics/parity_report.105a.bejson`, `corpus_sha256=c9ef5390c01a`), **81/81** constants (`8a78bf306731`), **13/13** `PARITY_4WAY` modules.
- **N2 (Honest Seed Label & Expansion)**: Relabeled differential corpus to `tier="spec_seed"` (pending full gate expansion) and expanded from 55 to 73 cases (added P2 register/unregister lifecycle, P3 exact/short/long row width, 12 P4 DECISION-01 coercion edges, and P5 unloaded-entity code 33 across PY/JS/TS/SH).
- **N3 (`DECISION-01`)**: Ratified strict-by-default P4 coercion in `dev/conformance/parity_contract.105a.bejson`.
- **N6 / M5 (`dist/` TS Compilation & Hash Pinning)**: Fixed `tools/compile_core.py` TS namespace re-export collisions, bare `export {...}` inside namespaces, and topological dependency ordering; added live `tsc` + `node` execution test for `dist/bejson_core_bundle.ts` and pinned all 4 `dist/` SHA-256 hashes in `BEJSON/data/metadata.bejson` (6/6 `test_dist_bundle_parity.py` passed).
- **N7 / N8 (`run_tests.sh`)**: Wired `--conformance` directly into `--all` and `--families`, added `Ran 0 tests` fail-closed guard (exit 65), logged per-case counts (`cases=<N>`), and pruned stale renamed-suite rows from `results_*.log`.
- **N4 Cleanup**: Removed dead `const isMulti = false;` branch in `Lib_JS/Core/lib_bejson_Core_mfdb_validator.js` (0 dead ternaries across all 4 languages).
