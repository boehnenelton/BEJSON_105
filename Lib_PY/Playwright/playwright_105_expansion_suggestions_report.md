# Playwright `libraries_105` & External Tooling Expansion Report

**Author:** Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton  
**Date:** 2026-12-09  
**Target Family:** `/storage/emulated/0/Admin/Libraries/libraries_105/Lib_PY/Playwright/` (`Release_Version: 311`)  
**Related External Tools:** `Playwright_Recon_Tool`, `playwright_monitor`  
**License:** `PolyForm-Noncommercial-1.0.0`

---

## 1. Executive Summary & Current State Grounding

Per `/storage/emulated/0/Admin/Libraries/libraries_105/Lib_PY/Playwright/agents.md`, the `Playwright` library family is undergoing an architectural transition around the **Recon-First -> Automate-Second** workflow:

1. **Reconnaissance (`105SF`):** Visit or parse target URLs to capture `SiteProfile`, `PageRoute`, `ElementLocator`, `NetworkEndpoint`, and `GuardSignal` entities into a validated BEJSON `105SF` blueprint (`site_blueprint.105sf.bejson`).
2. **Automation (`105a`):** Compile and execute validated `PlaywrightActionList` playbooks against those discovered locators, routes, and guard signals.

### Current Library Inventory (On-Disk Ground Truth)

At present, `Lib_PY/Playwright/` is split into two loosely coupled layers exported by `__init__.py` (`v1.2.0`, 56 symbols):

| Layer | Module | Role | Current Coupling |
| :--- | :--- | :--- | :--- |
| **Action-List (`105a`)** | `lib_bejson_Playwright_playwright_errors.py` | Error codes `0`, `601–610` + `PlaywrightLibraryError` | Imports `601–606` from `Lib_PY/Browser/` |
| **Action-List (`105a`)** | `lib_bejson_Playwright_playwright_schemas.py` | `PLAYWRIGHT_ACTION_ROW_FIELDS`, `create_empty_playbook` | Thin alias over `Lib_PY/Browser/` |
| **Action-List (`105a`)** | `lib_bejson_Playwright_playwright_validator.py` | Two-tier `validate_playwright_action_list` | Delegates constants/helpers to `Lib_PY/Browser/` |
| **Action-List (`105a`)** | `lib_bejson_Playwright_playwright_core.py` | `PlaywrightActionList`, `BrowserSession`, `playwright_core_write_validated` | Delegates execution to `Lib_PY/Browser/` |
| **Action-List (`105a`)** | `lib_bejson_Playwright_playwright_recipes.py` | `export_playwright_recipe[_json]`, `import_*`, `run_*` | Wraps `playwright_core` |
| **CLI Exemplar** | `generate_bejson_105_playwright.py` | Generates & runs sample `105a` playbook | Uses positional `row[11]` & `print()` |
| **Recon (`105SF`)** | `lib_bejson_Playwright_recon_schemas.py` | 5-entity `105SF` schema & `build_recon_blueprint_from_scan` | Uses `Lib_PY/Core/lib_bejson_Core_sf_core.py` |
| **Recon (`105SF`)** | `lib_bejson_Playwright_recon_validator.py` | `validate_recon_blueprint`, `recon_write_validated` | Uses `sf_core_atomic_write` + `validate_sf_document` |
| **Recon (`105SF`)** | `lib_bejson_Playwright_recon_core.py` | `extract_recon_from_html`, `scan_urls_with_playwright`, `package_recon_bundle_zip`, `validate_recon_zip` | Self-contained (`termux_playwright` / `playwright.sync_api`) |

### Observed Gaps Blocking Full Integration

1. **No Bridge Between Recon (`105SF`) and Automation (`105a`):** `PlaywrightActionList` cannot yet consume a `site_blueprint.105sf.bejson` to resolve `element_key` references, auto-select `locator_strategy` / `fallback_strategy`, or react to `GuardSignal` rows.
2. **Source Drift Between `libraries_105` and `Playwright_Recon_Tool`:** `/storage/emulated/0/Admin/Dev/Repos/Playwright_Recon_Tool/lib/Playwright/` has newer additions in `recon_core.py` (`_extract_request_keys`, `_capture_aria_snapshot_text`) and updated `recon_schemas.py` / `recon_validator.py` logic not yet synced back into `libraries_105`.
3. **Live Feed Monitor Gap in `recon_core.py`:** `Lib_PY/Browser/lib_bejson_Browser_browser_core.py` calls `_attach_monitor_live_feed(page)`, whereas `scan_urls_with_playwright` in `recon_core.py` opens pages without attaching `feed_helper.attach_live_feed(page)`.
4. **Standalone Test Path Bug & Minor Policy Drift:** `tests/test_playwright_recipes.py` fails when invoked directly (`ModuleNotFoundError: No module named 'lib_bejson_Core_bejson_core'`) because it omits `Lib_PY/Core` from `sys.path`; `generate_bejson_105_playwright.py` uses `row[11]` instead of `bejson_core_get_field_map`.

---

## 2. Part I — Restructuring & Extending Core `Lib_PY/Playwright` Modules

All additions below must respect `libraries_105/AGENTS.MD` §6–§7 and `Playwright/agents.md`:
- Do **not** alter `Lib_PY/Core` validators or `sf_core` without explicit permission.
- Every new schema must be constructed with `bejson_core` / `sf_core` and validated before and after disk writes.
- Every new error code must stay inside the allocated `600–629` Browser/Playwright block (`611–629` are currently free) and be registered in `BEJSON/data/errors.bejson`.

### 2.1 Sync `Playwright_Recon_Tool` Additions Back to `libraries_105`

Before building new modules, eliminate the drift between `Playwright_Recon_Tool/lib/Playwright/` and `libraries_105/Lib_PY/Playwright/`:

1. **Port `_extract_request_keys` and `_capture_aria_snapshot_text`:** Merge the request-key extraction and resilient ARIA snapshot capture helpers from `Playwright_Recon_Tool/lib/Playwright/lib_bejson_Playwright_recon_core.py` into `libraries_105`.
2. **Align `recon_schemas.py` and `recon_validator.py`:** Reconcile field definitions and validation checks so `libraries_105` is the single canonical upstream source, and `Playwright_Recon_Tool/lib/Playwright/` becomes a clean vendored mirror.
3. **Fix `test_playwright_recipes.py` `sys.path`:** Add `Lib_PY/Core` and `Lib_PY/Browser` to `sys.path` at the top of `tests/test_playwright_recipes.py` so all three test files (`test_lib_bejson_Playwright_core.py`, `test_playwright_recipes.py`, `test_playwright_recon.py`) pass standalone with zero `PYTHONPATH` overrides.
4. **Clean `generate_bejson_105_playwright.py`:** Replace `row[11]` with `bejson_core_get_field_map(executed_doc)["is_completed"]` and route CLI output through `logging` rather than `print()`.

### 2.2 Recon-to-Playbook Compiler (`lib_bejson_Playwright_recon_compiler.py`)

To fulfill the `agents.md` directive (*"recon to collect domain data then automate"*), add a compiler module that bridges `105SF` Recon Blueprints and `105a` Playbooks:

- **Input:** A validated `105SF` blueprint dict (or path to `site_blueprint.105sf.bejson` / `.zip`) plus a target `route_name` or `url` and a declarative list of high-level intent steps referencing `element_key`s (e.g., `{"action": "fill", "element_key": "input_email", "value": "..."}`).
- **Resolution Logic (O(1) Field Maps via `sf_core_get_field_map`):**
  1. Look up the matching `PageRoute` row by `url` or `route_name` and extract its `record_uuid`.
  2. Index all `ElementLocator` rows where `page_fk == page_uuid` by `element_key`.
  3. For each step, populate a `PlaywrightActionList` row with the discovered `locator_strategy`, `locator_value`, and attach `fallback_strategy` / `fallback_value` metadata in `metadata_json` (or an optional playbook extension column).
  4. Inspect `GuardSignal` rows for that `page_fk`:
     - If `captcha_frame` is present, emit a validation warning/halt flag (`ERR_PLAYWRIGHT_GUARD_BLOCKED`) rather than generating a blind click sequence.
     - If `cookie_banner` is present and `auto_dismiss_cookies=True`, prepend a safe conditional dismiss step or flag it for the runner.
- **Output:** A validated `105a` `PlaywrightActionList` document passing `validate_playwright_action_list()`.

### 2.3 Self-Healing Locator Execution & Fallback Chaining

Currently, `BrowserSession` / `run_browser_playbook` executes each action row with a single `locator_strategy` and `locator_value`. When a dynamic frontend changes a `data-testid` or ARIA label, the step fails immediately with `ERR_PLAYWRIGHT_LOCATOR_NOT_FOUND` (`603`).

**Suggested Addition (`lib_bejson_Playwright_playwright_core.py` + `Browser`):**
- Extend action execution to accept optional `fallback_strategy` and `fallback_value` (populated automatically by the Recon Compiler from `ElementLocator`).
- Implement `_resolve_locator_with_fallback(page, primary_strategy, primary_value, fallback_strategy, fallback_value, timeout_ms)`:
  1. Attempt primary locator with `70%` of `timeout_ms` (or configurable split).
  2. On timeout/not-found, if `fallback_strategy != "none"` and `fallback_value` is non-empty, log a structured warning (`"Primary locator failed; attempting fallback"`) and retry with `fallback_strategy` / `fallback_value`.
  3. Record which strategy succeeded in the executed `105a` row's `result_json` / `error_message` column so downstream tooling can trigger a targeted re-recon when fallbacks are hit repeatedly.

### 2.4 Guard-Aware Execution Interceptors

`recon_schemas.py` already defines `RECON_GUARD_SIGNAL_TYPES = {"auth_redirect", "captcha_frame", "cookie_banner", "rate_limit", "modal_overlay"}`, but nothing in the automation runner consumes them at runtime.

**Suggested Addition (`lib_bejson_Playwright_guard_handler.py`):**
- **Pre-Action & Post-Navigation Guard Scanner:** Lightweight JS check (reusing the guard detection block from `_DOM_RECON_JS`) that runs after `goto` or on `ERR_PLAYWRIGHT_ACTION_TIMEOUT` (`604`).
- **Deterministic Policies per Signal Type:**
  - `captcha_frame`: **Hard Halt.** Raise `PlaywrightLibraryError(ERR_PLAYWRIGHT_GUARD_BLOCKED, ...)` immediately. Never attempt to click, solve, or bypass anti-bot challenges.
  - `auth_redirect`: Pause execution cleanly, emit `ERR_PLAYWRIGHT_AUTH_REQUIRED`, and optionally invoke a user-supplied `storage_state` refresh callback.
  - `rate_limit` (HTTP 429): Respect `Retry-After` header or exponential backoff (capped at `max_backoff_ms`), then retry idempotent `goto` / `extract_*` actions.
  - `cookie_banner` / `modal_overlay`: Only if explicitly opted in (`dismiss_guards=True`), attempt a non-destructive close/accept locator from a known safe selector list and log the action.

### 2.5 Live Feed Monitor Integration in `recon_core.py`

In `Lib_PY/Browser/lib_bejson_Browser_browser_core.py`, `_attach_monitor_live_feed(page)` automatically hooks `playwright_monitor/feed_helper.py` when `feed_state.json` has `"active": true`. However, `scan_urls_with_playwright()` in `lib_bejson_Playwright_recon_core.py` does not call `_attach_monitor_live_feed(page)`.

**Suggested Addition:**
- Add `auto_attach_monitor: bool = True` to `ReconConfig`.
- Inside `scan_urls_with_playwright()`, right after `page = context.new_page()`, call `_attach_monitor_live_feed(page)` when `cfg.auto_attach_monitor` is `True`.
- Also ensure `feed_helper.py` is resolved dynamically via `$DEFINITIONS_FILE` (`PLAYWRIGHT_MONITOR_ROOT`) or the standard sibling path, failing gracefully if `playwright_monitor` is not present.

### 2.6 Proposed New Error Codes (`611–616`)

Extend `lib_bejson_Playwright_playwright_errors.py` and register in `BEJSON/data/errors.bejson` within the `600–629` allocation:

| Code | Constant | Description |
| :--- | :--- | :--- |
| `611` | `ERR_PLAYWRIGHT_RECON_DIFF_INVALID` | Recon blueprint diff failed structural or schema comparison |
| `612` | `ERR_PLAYWRIGHT_GUARD_BLOCKED` | Execution halted by a blocking guard signal (e.g., `captcha_frame`) |
| `613` | `ERR_PLAYWRIGHT_AUTH_REQUIRED` | Navigation redirected to an authentication wall without valid `storage_state` |
| `614` | `ERR_PLAYWRIGHT_RATE_LIMITED` | Target returned HTTP 429 and exceeded configured retry budget |
| `615` | `ERR_PLAYWRIGHT_VISUAL_AUDIT_FAILED` | Visual/layout audit detected overflow, broken media, or contrast/palette violations |
| `616` | `ERR_PLAYWRIGHT_SESSION_STATE_INVALID` | Saved `storage_state` file is missing, expired, or failed JSON/schema validation |

---

## 3. Part II — New Reusable Library Modules for `Lib_PY/Playwright`

### 3.1 Recon Blueprint Diffing (`lib_bejson_Playwright_recon_diff.py`)

When re-scanning a site after a deployment, developers need to know *what changed* before running automated playbooks.

- **Function:** `diff_recon_blueprints(baseline_doc, current_doc) -> Dict[str, Any]`
- **Tracked Deltas (stored as a validated BEJSON `105a` `ReconDiffReport`):**
  - `PageRoute` changes: added/removed routes, `http_status` changes, `content_sha256` mutations.
  - `ElementLocator` changes: added/removed `element_key`s, changed `locator_strategy` or `locator_value`, visibility flips (`is_visible: True -> False`).
  - `NetworkEndpoint` changes: new XHR/fetch endpoints, changed HTTP status codes, added/removed JSON keys in `sample_keys_json`.
  - `GuardSignal` changes: newly appearing `captcha_frame`, `cookie_banner`, or `auth_redirect` signals.
- **Benefit:** Enables CI/CD and local QA scripts to fail fast or auto-recompile playbooks when UI locators drift.

### 3.2 Visual & Layout Audit Engine (`lib_bejson_Playwright_visual_audit.py`)

Currently, `playwright-visual-testing` workflows rely on ad-hoc scripts. A reusable library module under `Lib_PY/Playwright` standardizes visual QA across `BEJSON_CMS`, `Flask` apps, and static HTML outputs:

- **Capabilities:**
  - Multi-viewport sweep (default mobile portrait `360x800`, tablet `768x1024`, desktop `1280x800`).
  - Horizontal overflow check (`document.documentElement.scrollWidth > window.innerWidth`).
  - Broken image / SVG check (`img.complete && img.naturalWidth === 0`).
  - Console error & uncaught `pageerror` capture.
  - Optional Tri-Color palette / contrast audit (`#FFFFFF`, `#000000`, `#DE2626`) for BEHTML/CMS pages.
- **Output:** Returns a validated BEJSON `105a` `VisualAuditReport` document + optional PNG screenshots saved to a caller-specified directory.

### 3.3 Session & Storage-State Vault (`lib_bejson_Playwright_session_vault.py`)

`ReconConfig` already accepts `storage_state_path: Optional[str]`, and `BrowserSession` supports context reuse, but there is no standardized manager for Playwright `storage_state` JSON files.

- **Capabilities:**
  - `save_session_state(context, profile_key, vault_dir)` -> writes `<profile_key>.state.json` atomically (`0600` permissions) outside any Git repo (defaulting to `$APPDATA/playwright_sessions/` resolved via `definitions.json`).
  - `load_session_state(profile_key, vault_dir, max_age_hours=24)` -> checks file existence, JSON validity, and cookie expiration timestamps before passing `storage_state` to `BrowserSession` or `ReconConfig`.
  - `purge_expired_sessions(vault_dir)` -> cleans stale session files cleanly.
- **Security Invariant:** Never store `storage_state` inside `libraries_105/` or active Git repositories; enforce `.gitignore` / `$APPDATA` isolation.

### 3.4 Network Endpoint Schema Harvester (`lib_bejson_Playwright_network_harvester.py`)

`NetworkEndpoint` rows already capture `method`, `url`, `resource_type`, `http_status`, `content_type`, `is_json`, and `sample_keys_json`.

- **Capabilities:**
  - Group captured `NetworkEndpoint` rows by normalized path pattern (collapsing numeric/UUID path segments like `/api/items/123` -> `/api/items/{id}`).
  - Merge `sample_keys_json` across multiple responses to infer a candidate BEJSON `105a` `Fields` definition (`[{"name": key, "type": "string", ...}]`).
  - Export an API surface summary for `BEJSON_CMS` or external REST tools.

### 3.5 Recon-to-Action-List Code Generator (`lib_bejson_Playwright_codegen.py`)

Complements `recon_compiler.py`:
- Generates human-readable, policy-compliant Python starter scripts (using `PlaywrightActionList` fluent builders, `logging`, and `bejson_core_get_field_map`) from any `105SF` `site_blueprint.105sf.bejson`.
- Includes literal placeholders (`{{TARGET_INPUT_VALUE}}`) rather than filler data, honoring the Zero-Filler Skeleton Law.

---

## 4. Part III — External Tooling Additions & Integrations

### 4.1 `Playwright_Recon_Tool` (`playwright_recon_tool.py`) Enhancements

Inspecting `/storage/emulated/0/Admin/Dev/Repos/Playwright_Recon_Tool/playwright_recon_tool.py` shows `DEFAULT_CONFIG_DEFAULTS` already declares three un-wired configuration keys (lines 70–72):
- `"crawl_depth": 0`
- `"max_pages": 10`
- `"scan_iframes": True`

**Concrete Additions to `Playwright_Recon_Tool`:**
1. **Wire Same-Origin BFS/DFS Crawler (`--crawl-depth`, `--max-pages`):**
   - Extract same-origin `<a href>` links from `PageRoute` scans, normalize URLs (stripping fragments, deduplicating trailing slashes), and crawl up to `crawl_depth` / `max_pages`.
   - Respect `GuardSignal` (`rate_limit`, `captcha_frame`, `auth_redirect`) as immediate circuit breakers during crawls.
2. **Wire `scan_iframes` Extraction:**
   - When `scan_iframes=True`, inspect accessible same-origin `frame.evaluate(_DOM_RECON_JS)` in addition to the top-level document, tagging `ElementLocator` rows with frame context.
3. **Add `--compile-playbook` Subcommand:**
   - Read an existing `site_blueprint.105sf.bejson` or recon `.zip`, invoke `lib_bejson_Playwright_recon_compiler.py`, and write a starter `<site_key>_actions.105a.bejson` alongside the blueprint.
4. **Add `--diff <baseline_zip> <current_zip>` Subcommand:**
   - Invoke `lib_bejson_Playwright_recon_diff.py` and output a 49-column terminal summary table (`DIVIDER_49 = "=" * 49`) plus a validated `recon_diff.105a.bejson` artifact.
5. **Sync Vendored `./lib/Playwright/`:**
   - Once `libraries_105/Lib_PY/Playwright` absorbs the newer helpers, re-vendor `Playwright_Recon_Tool/lib/Playwright/` from `libraries_105` so both stay byte-identical.

### 4.2 `playwright_monitor` (`/storage/emulated/0/Admin/System/playwright_monitor/`) Enhancements

Currently `feed_helper.py` wraps 15 synchronous/async `Page` methods (`goto`, `click`, `fill`, etc.) and atomically updates `current_state/image_feed.png` and `current_state/feed_state.json`.

**Concrete Additions:**
1. **Recon Overlay Mode in `app.py` / `feed_helper.py`:**
   - Allow an optional `blueprint_path` in `feed_state.json` so the web monitor UI (`app.py`) can display discovered `ElementLocator` keys, `NetworkEndpoint` counts, and `GuardSignal` warnings alongside the live screenshot feed.
2. **Event Ring Buffer (`feed_history.105a.bejson`):**
   - Optionally log the last `N` (e.g., 50) Playwright actions (`action`, `locator`, `elapsed_ms`, `url`, `error`) into a capped BEJSON `105a` ring-buffer file for post-mortem debugging when an automation run stalls.
3. **Automatic `recon_core.py` Hook:**
   - Ensure `scan_urls_with_playwright()` calls `attach_live_feed(page)` automatically whenever `PLAYWRIGHT_MONITOR_STATE_DIR/feed_state.json` has `"active": true`, matching `BrowserSession` behavior.

### 4.3 New Standalone External Tools (Termux ARM64 Ecosystem)

1. **`Playwright_Recipe_Runner` (`$ADMIN_TOOLS` / `$ADMIN_DEV/Repos/`):**
   - **Purpose:** Execute any `*.105a.bejson` playbook or `recon + playbook` pair from the CLI with `--headless / --headed`, `--vault-profile <name>`, `--fallback-heal`, and `--log-to-registry` (writing run telemetry via `logging_tool.py`).
   - **Why:** Separates reusable execution from `generate_bejson_105_playwright.py` (which is currently only an exemplar generator).
2. **`Playwright_Visual_QA` (`$ADMIN_TOOLS` / `$ADMIN_DEV/Repos/`):**
   - **Purpose:** Point at a local Flask dev server (e.g., `BEJSON_CMS` on `127.0.0.1:5000` or `playwright_monitor`) or static HTML directory, run `lib_bejson_Playwright_visual_audit.py` across `360x800`, `768x1024`, and `1280x800`, and emit a pass/fail exit code (`0` clean, `30` layout/console failure) + report in `$ADMIN_REPORTS`.
   - **Why:** Gives `playwright-visual-tester` subagents and pre-delivery gates a deterministic, zero-boilerplate CLI backed by `libraries_105`.

---

## 5. Part IV — Phased Implementation Roadmap & Verification Gates

### Phase 1: Stabilization & Drift Elimination (Zero Breaking Changes)
1. Sync `_extract_request_keys`, `_capture_aria_snapshot_text`, and schema/validator updates from `Playwright_Recon_Tool/lib/Playwright/` into `libraries_105/Lib_PY/Playwright/`.
2. Fix `tests/test_playwright_recipes.py` `sys.path` to include `Lib_PY/Core` and `Lib_PY/Browser`.
3. Fix `generate_bejson_105_playwright.py` (`row[11]` -> `bejson_core_get_field_map`, `print()` -> `logging`).
4. Add `auto_attach_monitor` live-feed hook to `scan_urls_with_playwright()` in `recon_core.py`.
5. Run all 3 test files in `Lib_PY/Playwright/tests/` + `validate_mfdb_database('BEJSON/104a.mfdb.bejson')`.

### Phase 2: Recon-to-Automation Bridge (Core `agents.md` Mandate)
1. Register error codes `611–616` in `lib_bejson_Playwright_playwright_errors.py` and `BEJSON/data/errors.bejson`.
2. Implement `lib_bejson_Playwright_recon_compiler.py` (`105SF` -> `105a`) with unit tests.
3. Add fallback locator resolution (`_resolve_locator_with_fallback`) and `lib_bejson_Playwright_guard_handler.py` (strict halt on `captcha_frame`).
4. Update `__init__.py` exports and `BEJSON/data/library_changes.bejson`.
5. Once the refactor around Recon is verified complete, remove the temporary instructions in `Lib_PY/Playwright/agents.md` per its explicit instruction (*"when completed erase these instructions"*).

### Phase 3: Value-Add Libraries & External Tooling
1. Add `lib_bejson_Playwright_recon_diff.py`, `lib_bejson_Playwright_visual_audit.py`, `lib_bejson_Playwright_session_vault.py`, and `lib_bejson_Playwright_network_harvester.py` with full `tests/` coverage.
2. Upgrade `Playwright_Recon_Tool` (`--crawl-depth`, `--max-pages`, `scan_iframes`, `--compile-playbook`, `--diff`) and re-vendor `./lib/Playwright/` from `libraries_105`.
3. Build `Playwright_Recipe_Runner` and `Playwright_Visual_QA` CLIs and upgrade `playwright_monitor` with Recon overlay + event ring buffer.

### Mandatory Verification Checklist (Before Any Delivery)
- [ ] All modified files have bumped `VERSION`, rotated `RELATIONAL_ID`, and `PolyForm-Noncommercial-1.0.0` header.
- [ ] All `Lib_PY/Playwright/tests/test_*.py` pass standalone (`PYTHONDONTWRITEBYTECODE=1 python3 ...`).
- [ ] `BEJSON/104a.mfdb.bejson` passes `validate_mfdb_database(...).valid == True` with all new `611–616` error codes registered in `BEJSON/data/errors.bejson`.
- [ ] `Playwright_Recon_Tool` tests and `--dry-run` / offline HTML `--from-html` smoke checks pass.
- [ ] No credentials, cookies, or `storage_state` artifacts committed inside `libraries_105/` or `Playwright_Recon_Tool/`.

---

## 6. Part V — Concrete BEJSON `105a` / `105SF` Schema & API Specifications

To keep every proposed addition compliant with `libraries_105/AGENTS.MD` §6 (implicit `record_uuid`, O(1) `bejson_core_get_field_map`, `bejson_core_define_field` / `sf_core_define_field`, and locked atomic writes), below are the exact field contracts for the new modules.

### 6.1 `ReconDiffReport` (`105a` — `lib_bejson_Playwright_recon_diff.py`)

Each row represents a single structural or behavioral delta between a `baseline` `105SF` blueprint and a `current` `105SF` blueprint:

| Column Name | Type | Description |
| :--- | :--- | :--- |
| `entity_type` | `string` | `PageRoute`, `ElementLocator`, `NetworkEndpoint`, or `GuardSignal` |
| `change_kind` | `string` | `added`, `removed`, `modified`, or `visibility_changed` |
| `route_name` | `string` | Target route path (e.g., `/login`, `/dashboard`) |
| `target_key` | `string` | `element_key`, `url`, or `signal_type` identifying the changed item |
| `field_name` | `string` | Specific attribute that changed (e.g., `locator_value`, `http_status`, `content_sha256`) |
| `baseline_value` | `string` | Serialized value in baseline blueprint (`""` if `added`) |
| `current_value` | `string` | Serialized value in current blueprint (`""` if `removed`) |
| `severity` | `string` | `info`, `warning`, or `breaking` (e.g., `breaking` when an interactive `ElementLocator` disappears) |

**Public API Contract:**
```python
def diff_recon_blueprints(
    baseline_doc: Dict[str, Any],
    current_doc: Dict[str, Any],
    *,
    ignore_timestamps: bool = True,
) -> Dict[str, Any]:
    """Compare two validated 105SF blueprints and return a validated 105a ReconDiffReport."""
```

### 6.2 `VisualAuditReport` (`105a` — `lib_bejson_Playwright_visual_audit.py`)

Each row represents one viewport audit pass against a target URL or local `file://` HTML artifact:

| Column Name | Type | Description |
| :--- | :--- | :--- |
| `target_url` | `string` | Audited HTTP/HTTPS or local `file://` URL |
| `viewport_label` | `string` | `mobile_360x800`, `tablet_768x1024`, or `desktop_1280x800` |
| `viewport_w` | `integer` | Viewport width in CSS pixels |
| `viewport_h` | `integer` | Viewport height in CSS pixels |
| `horizontal_overflow_px` | `integer` | `max(0, scrollWidth - innerWidth)`; `0` required to pass |
| `broken_image_count` | `integer` | Count of `<img>` elements with `complete && naturalWidth === 0` |
| `console_error_count` | `integer` | Count of `console.error` + uncaught `pageerror` events |
| `tricolor_violations` | `integer` | Count of off-palette hex colors when `enforce_tricolor=True` |
| `screenshot_path` | `string` | Relative or absolute path to captured PNG screenshot |
| `passed` | `boolean` | `True` iff overflow == 0, broken images == 0, console errors == 0, and tricolor violations == 0 |

**Public API Contract:**
```python
def run_visual_audit(
    urls: Sequence[str],
    *,
    viewports: Sequence[Tuple[str, int, int]] = (
        ("mobile_360x800", 360, 800),
        ("tablet_768x1024", 768, 1024),
        ("desktop_1280x800", 1280, 800),
    ),
    enforce_tricolor: bool = False,
    output_dir: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Run multi-viewport Playwright visual checks and return a validated 105a VisualAuditReport."""
```

### 6.3 `ReconCompiler` (`lib_bejson_Playwright_recon_compiler.py`)

**Public API Contract:**
```python
def compile_playbook_from_recon(
    blueprint_doc: Dict[str, Any],
    route_or_url: str,
    intent_steps: Sequence[Dict[str, Any]],
    *,
    playbook_name: str = "compiled_playbook",
    headless: bool = True,
    auto_dismiss_cookies: bool = False,
    halt_on_captcha: bool = True,
) -> Dict[str, Any]:
    """
    Resolve intent_steps referencing ElementLocator.element_key values from a 105SF
    Recon Blueprint into a validated BEJSON 105a PlaywrightActionList document.
    """
```

### 6.4 `SessionVault` (`lib_bejson_Playwright_session_vault.py`)

**Public API Contract:**
```python
def save_session_state(
    context: Any,
    profile_key: str,
    *,
    vault_dir: Optional[Union[str, Path]] = None,
) -> Path:
    """Persist Playwright context.storage_state() atomically with 0600 permissions under $APPDATA."""

def load_session_state(
    profile_key: str,
    *,
    vault_dir: Optional[Union[str, Path]] = None,
    max_age_hours: float = 24.0,
) -> Optional[Path]:
    """Validate existence, JSON structure, and age of a saved storage_state file; raise 616 on corruption."""
```

---

## 7. Part VI — Termux ARM64 Runtime & Security Hardening Notes

Because the primary runtime environment is **Android Termux ARM64** (`termux_playwright` + native Chromium), any new library or external tool must account for the following operational invariants:

1. **System Chromium Binary & Driver Resolution:**
   - Always prefer `termux_playwright.sync_playwright_termux` + `launch_sync` first for `chromium` on ARM64, falling back to `playwright.sync_api.sync_playwright` on desktop/CI environments (as already implemented in `lib_bejson_Playwright_recon_core.py` lines 466–484).
   - Never bundle browser binaries or `node_modules` inside `libraries_105/` or `Playwright_Recon_Tool/`.
2. **Temporary Files & Bytecode Hygiene:**
   - Never write temporary files to `/tmp/` (read-only rootfs on Termux); always use `tempfile.gettempdir()` (`$TMPDIR`) or the target directory's parent for atomic `os.replace()` staging (as `package_recon_bundle_zip` does at line 668).
   - Keep `PYTHONDONTWRITEBYTECODE=1` in test/CLI invocations so `__pycache__/` is not left behind.
3. **Zero-Bypass Compliance for `GuardSignal`:**
   - `captcha_frame` detection in `recon_core.py` and `guard_handler.py` is strictly for **early detection and clean halting** (`ERR_PLAYWRIGHT_GUARD_BLOCKED` `612`). Automated CAPTCHA solving, anti-bot evasion, or proof-of-work bypassing must never be added to `libraries_105` or `Playwright_Recon_Tool`.
4. **Live Feed Monitor Persistence (`playwright_monitor`):**
   - Whenever `PLAYWRIGHT_MONITOR_STATE_DIR/feed_state.json` has `"active": true`, both `BrowserSession` playbooks and `scan_urls_with_playwright` recon scans must attach `feed_helper.attach_live_feed(page)` so `current_state/image_feed.png` reflects every step in real time.
5. **CLI Width & Output Discipline:**
   - All external CLI tools (`Playwright_Recon_Tool`, `Playwright_Recipe_Runner`, `Playwright_Visual_QA`) must clamp terminal banners, tables, and summaries to **49 columns max** (`DIVIDER_49 = "=" * 49`) and use `logging` rather than `print()` for runtime diagnostics.
