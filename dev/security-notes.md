# Security Notes Timeline (libraries_105)
- Domains: `[global, docs, security, libraries_105]`

- 2026-10-06 | Core | Blocked persisted `_bejson_field_map` poisoning to prevent cross-column reads.
- 2026-10-09 | Core | Closed adversarial-review findings across validators, locking, and atomic I/O.
- 2026-10-16 | Core | Enforced field-map cache isolation, reserved `_` prefixes, and TS manifest root-escape checks (resolved in PKG112).
- 2026-10-27 | Standards | Hardened standardized logging sink, export filtering, and archiving paths.
- 2026-11-12 | PKG118 | Audited and hardened CMS admin server, Doc_Chunker UI, and repository hygiene.
- 2026-12-17 | PKG166 | Applied BEHTML 1.1.0 adversarial hardening across Python and JS.
- 2026-12-18 | PKG167 | Applied BEHTML 1.1.1 round-2 red-team fixes across Python and JS.
- 2026-12-28 | PKG172 | Closed Browser/Playwright SSRF bypasses on resume and route interception, blocking private/mapped/CGNAT/loopback targets.
- 2026-12-28 | PKG173 | Unified validator paths, added bounded 60s SSRF DNS cache, and replaced silent exception swallows with debug logs.
- 2026-12-31 | PKG177 | Confined symlinked entity paths, made FK deletes fail closed, repaired cascade journal recovery (Python).

## 2026-12-31 — nightly9 PKG177 Audit Security Remediation (F1-F3, F8)
- **F3 (Critical — Path Traversal on Chunk Unpack):** Added `bejson_path_guard_resolve_confined` / `bejson_path_guard_is_within_root` and absolute-path rejection before every file write in `Lib_JS/Core/lib_bejson_Core_bejson_chunking.js`, `Lib_TS/Core/lib_bejson_Core_bejson_chunking.ts`, and `Lib_SH/Core/lib_bejson_Core_bejson_chunking.sh` (including `unchunk`, `resurrect_file`, and `mfdb_unchunk`), matching Python's `bejson_safe_join`.
- **F1/F2 (Critical — 105a Chunk Schema & Row-Width Confusion):** Stamped `field_uuid` and `row[0]` `record_uuid` in JS/TS/SH chunk creators, applied the `105`/`105a` `+1` column offset on unpack, and rejected rows whose width does not match `len(Fields) + off` across all four languages.
- **F8 (Low — 105SF Unvalidated Delete Integrity):** Enforced valid `fk_on_delete` (`restrict`/`cascade`/`null`) during 105SF field-map construction and delete planning in Python, JS, and TS so unvalidated in-memory dicts cannot silently leave dangling references.
