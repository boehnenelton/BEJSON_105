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
