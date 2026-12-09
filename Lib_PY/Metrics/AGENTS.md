# AGENTS.md - Lib_PY/Metrics (v2.2.0)

**Description:** Standing engineering rules, architectural boundaries, and methodology rationale for the ground-up BEJSON 105 `Lib_PY/Metrics` benchmarking family.
**Author:** Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
**Release_Version:** 310
**License:** PolyForm-Noncommercial-1.0.0

## 1. Why the Equal-Footing Fair Testing Methodology Was Chosen

The legacy `Lib_PY/Metrics` v1.0.0 implementation ingested pre-computed static JSON summaries (`test_series_1..3`) into a flat ledger (`primary_value`, `baseline_value`, `reduction_pct`, `speedup_factor`). While adequate for early smoke checks, that design introduced six structural blind spots that can produce misleading or indefensible benchmark claims:

1. **Uncalibrated Capability Comparisons (Apples-to-Oranges):**
   BEJSON `104a` and `105a` (`libraries_105` Release 310) carry embedded schema headers, positional type checking, `field_uuid` / `record_uuid` identity columns (`105a`), and `fsync`-backed atomic replacement (`bejson_core_atomic_write`). Timing raw `json.dump()` (no validation, no `fsync`) against validated atomic BEJSON writes penalizes BEJSON for doing strictly more work—just as timing an in-memory dictionary lookup against an unindexed disk scan unfairly penalizes disk formats.
   - **Methodology Solution:** Every format driver must execute two isolated tracks: **Mode A (Raw I/O)** and **Mode B (Validated & Durable with atomic `fsync`)**, and formats are partitioned into four explicit parity tracks (`T1` Text/Tabular, `T2` Schema-Enforced Text, `T3` Binary/Columnar, `T4` Embedded Transactional Store).

2. **Parser Implementation Misattributed to Format Design:**
   Comparing a C/Rust-accelerated third-party library (`pyarrow`, `msgpack`, `PyYAML` `CSafeLoader`) against pure-Python code measures C-extension overhead rather than wire/storage format efficiency.
   - **Methodology Solution:** Every driver declares its `impl_tier` (`stdlib_c`, `stdlib_pure`, `third_party_c_rust`, `third_party_pure`). Cross-tier results are never collapsed into an unlabeled ranking.

3. **Single-Run Means Masking Variance & Mobile Thermal Throttling:**
   Reporting a single timing or arithmetic mean hides GC pauses, OS page-cache state, and ARM64 Android Termux DVFS thermal throttling. Running formats sequentially in a fixed order causes later formats to execute on a hotter, lower-clocked SoC.
   - **Methodology Solution:** Fixed deterministic seed (`42`), `3` warmup iterations + `10` measured iterations, round-robin interleaved execution order across formats, and distribution reporting (`p50`, `IQR`, `p95`, `p99`, `min`, `max`, `cv_iqr_ratio`).

4. **Shared-Process Memory Contamination:**
   Python's allocator retains arenas and Linux `VmHWM` is a process-lifetime high-water mark. Measuring peak RAM for multiple formats inside one Python interpreter contaminates later formats with earlier allocations and misses C-extension buffers (`sqlite3`, `pyarrow`, `_json`) if only `tracemalloc` is used.
   - **Methodology Solution:** `MEM-01` (and `MEM-02`) execute each `(format, scale)` pair in an isolated child subprocess, capturing both OS `VmHWM` RSS delta and `tracemalloc` Python heap peak.

5. **Single-Shape & Uncompressed Storage Bias:**
   Testing only narrow flat tables hides JSON/YAML key-repetition bloat; testing only wide flat tables favors BEJSON/CSV over hierarchical formats; omitting `gzip`/`zstd` hides how much text overhead disappears under transport compression.
   - **Methodology Solution:** Canonical deterministic generators cover `flat`, `wide_50` (50+ columns), `sparse_40` (40% nulls), and `adversarial` payloads, and `STR-01` always measures uncompressed + `gzip -6` (+ `zstd -3` when available). Under `libraries_105` Policy POL-002, `104a`/`105a` forbid `array`/`object` columns; nested and multi-table relational tests are explicitly separated into labeled sub-tracks rather than silently omitted or approximated.

6. **Silent Round-Trip Coercion & Unvalidated Runs:**
   CSV coerces all values to strings; TOML lacks native `null`; YAML 1.1 can coerce bare tokens. Without automated pre-timing verification and post-run validity gates, lossy or throttled runs enter published reports undetected.
   - **Methodology Solution:** `verify_canonical_roundtrip()` runs before timing begins, and `evaluate_validity_gates()` marks any run `INVALID` or `WARN_VARIANCE` if round-trip, parity, variance (`cv_iqr_ratio > 0.15` x86_64 / `> 0.25` ARM64 Termux), CPU frequency drop (`> 20%`), filesystem mount consistency, or subprocess isolation gates fail.

## 2. Standing Engineering Rules

- **Allocated Error Range (§7.5):** `Lib_PY/Metrics` owns codes `580 - 584` strictly (`lib_bejson_Metrics_errors.py`). Never emit raw integer error codes or borrow codes from other families.
- **Header & Release Discipline:** Every Python module carries the canonical metadata header with `Release_Version: 310` and a unique UUIDv4 `RELATIONAL_ID`. Never define `RELEASE_VERSION = 310` as a runtime executable variable outside `Lib_PY/Core/lib_bejson_Core_bejson_core.py`.
- **Zero Hard Third-Party Dependencies:** Core harness, stats, schemas, validators, and stdlib drivers (`bejson_104a`, `bejson_105a`, `json`, `jsonl`, `csv`, `sqlite`, `toml`) must run on stock Python 3.10+ + `Lib_PY/Core` with zero pip installs. Third-party drivers (`msgpack`, `parquet`, `yaml`, `zstandard`) are optional and auto-detected.
- **No Fabricated Metrics:** Never hardcode or estimate benchmark figures in docs, tests, or fallback paths. Every recorded row in `benchmark_results.105a.bejson` must come from an executed measurement.
- **Logging Hygiene:** Use `logging.getLogger("lib_bejson_Metrics.<module>")`; no `print()` in library modules (CLI entrypoints only).
- **Atomic 105a Persistence:** All persisted ledgers (`run_metadata.105a.bejson`, `benchmark_results.105a.bejson`) must be Format `105a`, validated via `validate_bejson()` before commit, and written via `ResilientPIDLock` + `bejson_core_atomic_write()`.
- **Verification Gate:** Run `python3 -m unittest discover -s Lib_PY/Metrics/tests -v` before reporting any change complete, and mutation-check at least one fairness gate when modifying validation logic.

## 3. Module Architecture (v2.0.0)

| Module | Responsibility |
| :--- | :--- |
| `lib_bejson_Metrics_errors.py` | Centralized error registry (`580–584`) and `MetricsLibraryError`. |
| `lib_bejson_Metrics_schemas.py` | Canonical BEJSON `105a` ledger factories (`BenchmarkRunMetadata`, `BenchmarkResultLedger`). |
| `lib_bejson_Metrics_validator.py` | `105a` schema validation + 5 mandatory Fairness Validity Gates. |
| `lib_bejson_Metrics_datasets.py` | Deterministic `seed=42` canonical dataset generators (`flat`, `wide_50`, `sparse_40`, `adversarial`) and strict round-trip verifier. |
| `lib_bejson_Metrics_stats.py` | Distribution statistics (`p50`, `iqr`, `p95`, `p99`, `min`, `max`, `cv_iqr_ratio`) and OS/CPU/Termux environment telemetry. |
| `lib_bejson_Metrics_drivers.py` | Equal-footing format drivers implementing Mode A (Raw) and Mode B (Validated + Atomic `fsync`) with explicit track & `impl_tier` metadata. |
| `lib_bejson_Metrics_harness.py` | Interleaved Tier 1 benchmark runner (`STR-01`, `SER-01`, `SER-02`, `SER-05`, `MEM-01`, `SHP-01`, `MUT-01`) with subprocess memory worker and `105a` ledger writer. |
| `tests/test_metrics_v2.py` | Unit, fairness-gate, driver round-trip, and end-to-end Tier 1 smoke test suite. |

## 4. Phased Build Status

- **Phase 1 (Implemented — v2.0.1, Post-Red-Team Hardened):** Fixed TOML UTF-8 surrogate encoding (`ensure_ascii=False`), SQLite warm-connection `SER-05` parity & `VACUUM` storage prep, Mode A/B single-pass pre-built native serialization parity, live Gate 3 CPU frequency wiring, multi-trial `parse_rss_delta_mb` primary `MEM-01` metric, decoupled `SER-02` warm/cold `posix_fadvise` cache support, dynamic `Lib_PY/Core` version detection, and auto-detected optional `msgpack`/`yaml`/`parquet` drivers. Originally built in v2.0.0 as: Ground-up foundation, `AGENTS.md`, error registry (`580–584`), `105a` metadata & result schemas, 5 validity gates, deterministic dataset suite (`seed=42`), stats + environment collector, stdlib + optional third-party drivers (Mode A & Mode B), Tier 1 harness (`7` baseline tests + subprocess `MEM-01`), and `unittest` suite.
- **Phase 2 (Implemented — v2.1.0):** Tier 2 Standard Production Suite (`lib_bejson_Metrics_tier2.py`: `STR-02`, `SER-03`, `SER-04`, `SHP-02`, `MUT-02`, `INT-01`), Tri-Color (`#000000`/`#FFFFFF`/`#DE2626`) distribution SVG & HTML report renderer (`lib_bejson_Metrics_renderer.py`), and zero-dependency CLI entrypoint (`lib_bejson_Metrics_cli.py`).
- **Phase 3 (Implemented — v2.2.0):** Tier 3 Exhaustive Stress & Edge-Case Suite (`lib_bejson_Metrics_tier3.py`: `MEM-02` isolated subprocess serialization RSS/heap, `SHP-03` adversarial cell-level fidelity & escape overhead, `SHP-04` 3-level nested sub-track with BEJSON 105, `SHP-05` 3-table relational FK sub-track comparing SQLite vs BEJSON 105 MFDB vs JSON multi-file, and `MUT-03` crash-recovery + 4-worker locked concurrency). All 18 catalog tests across Tiers 1–3 are now live and exposed via `lib_bejson_Metrics_cli.py --tier 1|2|3`.
- **Phase 4 (Implemented — v2.3.0):** Equal-Footing LLM Token & Context-Window Efficiency Suite (`lib_bejson_Metrics_tokens.py`: `TOK-01` zero-pip `cl100k_regex` + optional `tiktoken` total tokens & chars/token, `TOK-02` payload signal-to-noise ratio & structural key-tax overhead, `TOK-03` records per 128k context window under `mode_token`), exposed via `lib_bejson_Metrics_cli.py --tokens`.
