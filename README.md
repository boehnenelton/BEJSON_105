# BEJSON Libraries 105

**Zero-daemon, Git-diffable, serverless relational data and validated positional JSON across Python 3.10+, JavaScript (ES2022/Node), TypeScript 5.x, and Bash 4.4+/5.x.**

[![Repository: BEJSON_105](https://img.shields.io/badge/Repo-BEJSON__105-black.svg)](https://github.com/boehnenelton/BEJSON_105)
[![Version: 5.9.26 (PKG177)](https://img.shields.io/badge/Version-5.9.26%20PKG177-de2626.svg)](bejson_project.json)
[![Release: 350](https://img.shields.io/badge/Release__Version-350-black.svg)](BEJSON/data/metadata.bejson)
[![License: PolyForm Noncommercial 1.0.0](https://img.shields.io/badge/License-PolyForm__Noncommercial__1.0.0-black.svg)](LICENSE)
[![Enterprise Support](https://img.shields.io/badge/Support-Enterprise__Available-blue.svg)](ENTERPRISE.md)

### Plain-Language Summary

`BEJSON Libraries 105` (`libraries_105`, hosted at [github.com/boehnenelton/BEJSON_105](https://github.com/boehnenelton/BEJSON_105)) is a multi-language library ecosystem for storing structured and relational data in plain, valid JSON files without running a database server. Instead of repeating every column name on every record like standard JSON arrays of objects, BEJSON declares its schema once in a `Fields` header and stores each row as a compact positional array in `Values` with a system-generated UUIDv4 in column `0`. That design cuts token usage for AI models, reduces memory overhead, stays readable and diffable in Git, and enforces foreign-key integrity (`CASCADE`, `RESTRICT`, `SET NULL`) across multi-file databases (`MFDB v1.40`) using crash-safe POSIX atomic writes.

The repository ships **33 registered library families** (`23` in Python, `7` in JavaScript, `2` in TypeScript, and `1` in Bash), a **16-module Core stack** with 4-language behavioral parity verified by **693 automated test and conformance checks**, a self-hosted BEJSON governance ledger (`698` registered error codes), and a zero-dependency single-file compiler (`tools/compile_core.py`) that builds drop-in bundles for Python, JavaScript, TypeScript, Bash, and browser HTML.

---

## Table of Contents

- [1. Serverless Relational Data and AI-Native Efficiency](#1-serverless-relational-data-and-ai-native-efficiency)
- [2. Why BEJSON Libraries 105?](#2-why-bejson-libraries-105)
- [3. Why and When BEJSON Is Better Than SQL or JSON](#3-why-and-when-bejson-is-better-than-sql-or-json)
- [4. Core Format Architecture and Example Schemas](#4-core-format-architecture-and-example-schemas)
- [5. Repository Layout and Dependency Rules](#5-repository-layout-and-dependency-rules)
- [6. Core Module Reference (16-Module Stack)](#6-core-module-reference-16-module-stack)
- [7. Ecosystem Family Catalog (33 Registered Families)](#7-ecosystem-family-catalog-33-registered-families)
- [8. Quick Start (4 Native Runtimes)](#8-quick-start-4-native-runtimes)
- [9. MFDB v1.40 and Referential Integrity Workflow](#9-mfdb-v140-and-referential-integrity-workflow)
- [10. Single-File Compilation and Tooling](#10-single-file-compilation-and-tooling)
- [11. Running Tests and Cross-Language Conformance](#11-running-tests-and-cross-language-conformance)
- [12. Governance Ledger, Error Registry, and Security Controls](#12-governance-ledger-error-registry-and-security-controls)
- [13. Honest Pitfalls, Constraints, and Anti-Patterns](#13-honest-pitfalls-constraints-and-anti-patterns)
- [14. Verifiable Repositories, Documentation Hub, Support, License, and Changelog](#14-verifiable-repositories-documentation-hub-support-license-and-changelog)

> **Documentation Classification (`POL_WGLB_1A`):** Sections 1, 2, 3, 7, 8, and 13 serve as **USER_DOCUMENTATION** (onboarding, comparisons, family catalog, quick start, and pitfalls). Sections 4, 5, 6, 9, 10, 11, and 12 serve as the **DEVELOPER_MANUAL** (format invariants, module contracts, MFDB internals, compilation, testing, and security). This file acts as the **PROJECT_HUB** index alongside [docs/BEJSON_Crash_Course_105-V5.md](docs/BEJSON_Crash_Course_105-V5.md) and [docs/FORMAT_VS_ARCHITECTURE.md](docs/FORMAT_VS_ARCHITECTURE.md).

---

## 1. Serverless Relational Data and AI-Native Efficiency

Modern software increasingly runs in stateless functions, local-first CLI tools, mobile/Termux environments, static site generators, and AI agent sandboxes where spinning up a database daemon is unnecessary operational weight. At the same time, feeding verbose JSON object arrays into Large Language Models wastes context window tokens and dilutes model attention across thousands of repeated key strings.

### Zero-Daemon Serverless Relational Storage

BEJSON `MFDB v1.40` (Multi-File Relational Database) delivers relational tables, foreign-key validation, and deterministic delete policies (`CASCADE`, `RESTRICT` with cycle protection, and `SET NULL`) directly on the filesystem:

- **No database server or daemon:** Zero background processes, zero TCP ports, zero socket files, zero connection pools, and zero binary database engines to install or administer.
- **No external runtime dependencies:** Python uses only the standard library; JavaScript and TypeScript use standard ES2022/Node APIs; Bash requires only Bash 4.4+/5.x and `jq`.
- **Crash-safe persistence:** Every write runs through two-phase POSIX atomic staging (`.tmp.<pid>` -> `fsync` -> atomic `rename`) guarded by `ResilientPIDLock` with stale-lock recovery and a relocatable MFDB write-ahead journal.
- **Portable anywhere files exist:** Copy a folder, commit it to Git, mount it in a container, or bundle it into a static site build without dump/restore tooling.

### Token and Memory Reduction by Design

Standard JSON repeats every field name on every record. For a 100-row table with 8 columns, standard JSON repeats 800 field-name strings, 800 colons, and 1,600 key quotes. BEJSON declares each field name once in `Fields` and stores each row as a flat positional array in `Values`:

```json
// Standard JSON array of objects (keys repeated on every row)
[
  {"id": "1", "service": "auth", "status": "ok", "latency_ms": 14, "region": "us-west"},
  {"id": "2", "service": "billing", "status": "ok", "latency_ms": 22, "region": "us-west"},
  {"id": "3", "service": "search", "status": "degraded", "latency_ms": 185, "region": "us-east"}
]
```

```json
// BEJSON 105 positional matrix (schema declared once; values stored in compact rows)
{
  "Format": "BEJSON",
  "Format_Version": "105",
  "Format_Creator": "Elton Boehnen",
  "Records_Type": ["ServiceCheck"],
  "Fields": [
    {"name": "service", "type": "string", "field_uuid": "11111111-1111-4111-8111-111111111111"},
    {"name": "status", "type": "string", "field_uuid": "22222222-2222-4222-8222-222222222222"},
    {"name": "latency_ms", "type": "integer", "field_uuid": "33333333-3333-4333-8333-333333333333"},
    {"name": "region", "type": "string", "field_uuid": "44444444-4444-4444-8444-444444444444"}
  ],
  "Values": [
    ["a1000000-0000-4000-8000-000000000001", "auth", "ok", 14, "us-west"],
    ["a1000000-0000-4000-8000-000000000002", "billing", "ok", 22, "us-west"],
    ["a1000000-0000-4000-8000-000000000003", "search", "degraded", 185, "us-east"]
  ]
}
```

- **Lower LLM prompt token count:** As row count grows, key overhead approaches zero per row, leaving more of the context window for actual data and reasoning.
- **Lower parsed memory footprint:** Runtimes avoid allocating per-row hash-map/dictionary objects for every record, resolving column names in O(1) through a single shared in-memory `field_map` cache (`bejson_core_get_field_map(doc)`).

### AI-Native Understanding and Optimized Attention Focus

LLMs process structured text sequentially and allocate attention weights across every token in the prompt. Repeating identical property names hundreds of times forces transformer attention heads to burn capacity separating boilerplate keys from actual record values. BEJSON's structured text formatting gives AI models a cleaner layout:

- **Single authoritative schema header:** The model reads `Fields` (names, types, foreign-key targets, and `field_uuid` anchors) once at the top of the document.
- **Uniform row geometry:** Every row in `Values` aligns to the exact same column order with an explicit UUIDv4 identity at index `0`, reducing hallucinated field names and structural drift.
- **100% standard JSON compatibility:** Any JSON parser, CLI tool (`jq`, Python `json`, Node `JSON.parse`), or LLM structured-output validator can inspect BEJSON immediately with zero custom binary decoder.

### Call to Action: Start Using BEJSON 105 Today

Choose the fastest path for your workflow:

1. **Try it in 60 seconds:** Clone [github.com/boehnenelton/BEJSON_105](https://github.com/boehnenelton/BEJSON_105) and run the [Quick Start](#8-quick-start-4-native-runtimes) snippet in Python, Node.js, TypeScript, or Bash.
2. **Drop in a single compiled file:** Run `python3 tools/compile_core.py --lang all` to generate zero-dependency single-file bundles in `dist/` (`bejson_core_bundle.py`, `.js`, `.ts`, `.sh`, or standalone `Compiled_BEJSON.html`).
3. **Verify 4-language parity locally:** Run `bash run_tests.sh` to execute all **693 checks** across Python, JavaScript, TypeScript, Bash, and the differential conformance corpus.
4. **Watch the architecture walkthroughs:** See [JSON Is Killing AI](https://youtu.be/2ABI0mKUAZY), [How BEJSON Optimizes AI Attention and Token Costs](https://youtu.be/PfOMOQgFXx8), and [BEJSON AI Native Database (BEJSON_105)](https://youtu.be/oEiUp6pABGo).
5. **Deploying commercially?** Review [ENTERPRISE.md](ENTERPRISE.md) for SLA-backed support, commercial licensing, and compliance packaging.

---

## 2. Why BEJSON Libraries 105?

Most lightweight storage options force developers into an uncomfortable compromise between readability, safety, and portability:

- **Plain JSON files** are human-readable and Git-friendly, but they repeat keys on every object, offer zero built-in schema validation, have no foreign-key integrity, and silently corrupt files on concurrent or interrupted writes.
- **Embedded SQL databases (such as SQLite)** provide mature relational queries, but store opaque binary files that produce unreadable Git diffs, cannot be inspected directly in plain-text pipelines or LLM prompts without export steps, and require binary drivers or bindings across runtimes.
- **Single-language JSON wrappers (such as TinyDB or LowDB)** lock data logic to one runtime, omit cross-file referential integrity, and lack shell-script or compiled single-file parity.

**BEJSON Libraries 105** is engineered specifically for the intersection of plain-text transparency, relational integrity, AI efficiency, and multi-language portability:

- **Valid JSON, Positional Matrix:** Standard JSON syntax with once-declared `Fields`, positional `Values`, and O(1) field-map resolution.
- **Integrity Era Format 105:** Mandatory system-minted UUIDv4 `record_uuid` at `row[0]`, unique `field_uuid` per column, strict type coercion (rejecting booleans in numeric cells, `NaN`, and `Infinity`), and optional row-level integrity metadata.
- **Multi-File Relational Integrity (`MFDB v1.40`):** Manifest-coordinated entity files with root-confined bidirectional `Parent_Hierarchy`, Phase-6 foreign keys (`restrict`, `cascade`, `null`), and cycle-safe DFS execution.
- **True 4-Language Parity:** Identical validation rules, 81 core error constants, and MFDB behaviors verified across Python 3.10+, JavaScript (ES2022/Node), TypeScript 5.x, and Bash 4.4+/5.x.

### Video Briefings

| JSON Is Killing AI | How BEJSON Optimizes AI Attention and Token Costs |
| :---: | :---: |
| [![JSON is killing AI](https://img.youtube.com/vi/2ABI0mKUAZY/hqdefault.jpg)](https://youtu.be/2ABI0mKUAZY) | [![How BEJSON optimizes AI attention and Token costs](https://img.youtube.com/vi/PfOMOQgFXx8/hqdefault.jpg)](https://youtu.be/PfOMOQgFXx8) |
| [Watch: JSON is killing AI](https://youtu.be/2ABI0mKUAZY) | [Watch: How BEJSON optimizes AI attention and Token costs](https://youtu.be/PfOMOQgFXx8) |

---

## 3. Why and When BEJSON Is Better Than SQL or JSON

Choosing the right storage layer depends on workload shape, operational footprint, and who (or what) reads the data. This section gives a direct comparison between **BEJSON 105 / MFDB v1.40**, **Standard JSON**, and **SQL (SQLite / PostgreSQL)**, including honest boundaries where SQL or plain JSON remains the better choice.

### Head-to-Head Comparison Matrix

| Dimension | BEJSON 105 / MFDB v1.40 | Standard JSON | SQL (SQLite / PostgreSQL) |
| --- | --- | --- | --- |
| **Database Daemon Required** | No (pure flat files) | No (pure flat files) | SQLite: No; Postgres/MySQL: Yes |
| **Git Diffability and Code Review** | Line-by-line clean text diffs | Noisy repeated keys, but diffable | Opaque binary (SQLite) or external server dumps |
| **Built-In Schema Enforcement** | Yes (`Fields` types, UUIDs, P4 coercion) | No (requires external JSON Schema) | Yes (DDL tables and constraints) |
| **Relational Foreign Keys and Cascades** | Yes (`105SF` and `MFDB v1.40`: `restrict`, `cascade`, `null`) | No | Yes (native SQL FKs) |
| **LLM Token and Attention Efficiency** | High (single `Fields` header + compact rows) | Low (keys repeated on every object) | Low (requires SQL query + serialization step) |
| **Crash-Safe Atomic Writes** | Yes (`ResilientPIDLock` + temp/fsync/rename + journal) | No (raw writes can truncate on crash) | Yes (WAL / MVCC transactions) |
| **4-Language Zero-Dependency Parity** | Yes (PY, JS, TS, Bash with identical error codes) | Parsing only (no shared validation/FK engine) | Requires language-specific drivers/ORMs |
| **Human and CLI Inspection** | Direct (`cat`, `jq`, text editors, browsers) | Direct (`cat`, `jq`, text editors) | Requires `sqlite3` / `psql` client |
| **High-Concurrency Multi-Writer OLTP** | Moderate (file-level PID locks) | Poor (unsafe without custom locking) | Excellent (row-level MVCC / WAL) |
| **Multi-GB Analytical Joins and Aggregations** | Not designed for multi-GB OLAP | Not designed for multi-GB OLAP | Excellent (B-trees, query planner, indexes) |

### When BEJSON Beats Standard JSON

- **Tabular or multi-record datasets:** Once a file holds more than a handful of homogeneous records, repeating keys in plain JSON wastes storage, memory, and LLM tokens.
- **Relational records across files:** Plain JSON has no concept of referential integrity; deleting a parent record leaves orphaned references unless every application writes ad-hoc cleanup code.
- **Multi-process or crash-sensitive local tools:** Plain `json.dump()` writes directly over target files and can leave half-written JSON on power loss or concurrent writes. BEJSON enforces `ResilientPIDLock` and atomic rename persistence.
- **Cross-language contracts:** Sharing a plain JSON file between Python, Node.js, TypeScript, and Bash usually leads to drifting validation logic. BEJSON enforces identical error codes (`E1`-`E86`) across all 4 runtimes.

### When BEJSON Beats SQL (SQLite / PostgreSQL)

- **Git-tracked state, configuration, and content:** Pull requests against a `.bejson` file show exact row and field diffs in GitHub without binary merge conflicts or SQL migration scripts.
- **Serverless, edge, mobile, and Termux deployments:** Zero daemon setup, zero native C-extension compilation failures on ARM64/Android, and zero socket management.
- **AI-native agent memory and prompt injection:** An LLM can read a `.bejson` table directly as structured text with minimal token overhead and clear schema semantics, without needing a SQL query tool round-trip.
- **Polyglot shell and web pipelines:** A Bash script, a Python CLI, a Node build step, and a browser HTML bundle can all validate and read the exact same database files natively.

### Real-World Workload Fit

| Workload | Why BEJSON 105 Fits Better Than SQL or Plain JSON | Example Ecosystem Repo |
| --- | --- | --- |
| **Zero-SQL Static Site / CMS Publishing** | Stores pages, showcases, and assets in Git-diffable MFDB v1.40 tables with enforced FKs and deterministic static builds, zero database hosting cost. | [IntegrityCMS](https://github.com/boehnenelton/IntegrityCMS) |
| **AI Agent State, Profiles, and Memory** | Keeps agent configs, session ledgers, and prompt-injected tables token-compact, schema-validated, and crash-safe without a database daemon. | [Chat105](https://github.com/boehnenelton/Chat105), [Modern_Agent](https://github.com/boehnenelton/Modern_Agent), [NewAgent](https://github.com/boehnenelton/NewAgent) |
| **Repository Archiving and Chunked AI Snapshots** | Serializes entire codebases into validated `105a` chunked text archives that fit cleanly into LLM context windows and rebuild deterministically. | [CLI_Chunker_105](https://github.com/boehnenelton/cli_chunker_105) |
| **CLI Operators, Ledgers, and Governance Policies** | Self-validating error registries, policy catalogs, and automation queues readable by both Python and Bash with zero external services. | [CLI_Bejson](https://github.com/boehnenelton/CLI_Bejson), [BEJSON_105](https://github.com/boehnenelton/BEJSON_105) |
| **Local Canvas, Indexing, and File Automation** | Fast local flat-file state for canvas scenes, deduplicated image indexes, and file sorting pipelines that survive Termux/mobile restarts cleanly. | [Canvas_Suite](https://github.com/boehnenelton/Canvas_Suite), [Indexer](https://github.com/boehnenelton/Indexer), [GSorter](https://github.com/boehnenelton/GSorter) |

### Honest Boundaries: When SQL or Plain JSON Still Wins

BEJSON does not try to replace every database. Choose another tool when:

- **Use PostgreSQL or SQLite** for high-throughput concurrent OLTP (>100 concurrent writers/sec), complex ad-hoc multi-table `JOIN` / `GROUP BY` / window-function analytics, or datasets exceeding tens of megabytes per entity file.
- **Use Standard JSON** for small, one-off, deeply nested HTTP API request/response payloads where schema reuse across rows does not apply.

---

## 4. Core Format Architecture and Example Schemas

BEJSON Libraries 105 implements the **Format 105 Integrity Era (Edition 26 / 105-V6)** specification. Every document is standard UTF-8 JSON carrying an explicit format envelope (`Format`, `Format_Version`, `Format_Creator`).

### Format Matrix

| Format Version | Purpose | Structural Rules | Foreign Keys | Status |
| --- | --- | --- | --- | --- |
| **`105`** | Standard single-entity table or MFDB child entity | Implicit UUIDv4 `record_uuid` at `row[0]`; mandatory `field_uuid` per field; optional `Parent_Hierarchy`; supports nested types where declared | Yes (`_fk` in MFDB) | **Official Active** |
| **`105a`** | Strict flat-primitive table, config, manifest, or chunk archive | Primitives only (`string`, `integer`, `number`, `boolean`); `array` and `object` fields forbidden (`E6`/`E8`); custom top-level headers must be `PascalCase` | Manifest-level (`mfdb`) | **Official Active** |
| **`105SF`** | Single-file multi-entity relational database (`4 + 2N` Law) | `N >= 2` entities with exact `Fields_<Entity>` and `Values_<Entity>` keys; bare `Fields`/`Values`, `Parent_Hierarchy`, and custom headers forbidden (`E86`); document-wide unique `field_uuid` | Yes (intra-file `_fk` with `restrict`/`cascade`/`null`) | **Official Active** |
| **`MFDB v1.40`** | Multi-file relational database orchestration layer | Root manifest is `105a.mfdb.bejson` (`Records_Type: ["mfdb"]`); entity files are `105` with root-confined bidirectional `Parent_Hierarchy` and relocatable journal | Yes (Phase-6 cross-file `_fk`) | **Official Active** |
| **`104` / `104a` / `MFDB 1.31`** | Pre-105 legacy compatibility | Supported via `legacy_core` / `legacy_validator` and `tools/migrate_legacy.py` upgrade bridge | Legacy | **Maintenance / Upgrade Only** |
| **`104db`** | Legacy single-file database | Isolated in `legacy_core` / `legacy_validator`; replaced by `105SF` and `MFDB v1.40` | Deprecated | **DEPRECATED** |

### Integrity Era Invariants (Edition 26 / 105-V6)

1. **Implicit `record_uuid` at `row[0]`:** Every 105-era data row has width `len(Fields) + 1`, with a unique UUIDv4 stored at index `0`. Never declare `"record_uuid"` inside `Fields` (`E10`), and never pass it manually to `bejson_core_add_record_105`.
2. **Mandatory `field_uuid`:** Every field definition object carries a valid UUIDv4 `field_uuid` (unique across the entire document in `105SF`). Mint fields via `bejson_core_define_field`.
3. **Zero Positional Indexing:** Application code must resolve column offsets via `bejson_core_get_field_map(doc)[field_name]` and must never persist `_bejson_field_map` or any `_`-prefixed top-level key or field name (`E10`, `E86`).
4. **Strict P4 Type Coercion (`DECISION-01`):** `null` is permitted in data cells, but booleans inside `integer`/`number` fields and non-finite floats (`NaN`, `Infinity`, `-Infinity`) are strictly rejected (`E8`).
5. **Exclusive `Core -> Validator` Write Path:** Never write `.bejson` files via raw `open(..., "w")`, `json.dump()`, `fs.writeFileSync()`, or shell `>`. All persistence flows through `ResilientPIDLock` + `bejson_core_atomic_write` (or `mfdb_core_*` which locks internally).

### Example Schema 1: BEJSON `105` Entity Document

```json
{
  "Format": "BEJSON",
  "Format_Version": "105",
  "Format_Creator": "Elton Boehnen",
  "Records_Type": [
    "Task"
  ],
  "Fields": [
    {
      "name": "title",
      "type": "string",
      "field_uuid": "4c2d1f7a-9b3e-4a1c-8d6f-1e2b3c4d5e6f"
    },
    {
      "name": "priority",
      "type": "integer",
      "field_uuid": "5d3e2a8b-0c4f-4b2d-9e70-2f3c4d5e6f70"
    },
    {
      "name": "completed",
      "type": "boolean",
      "field_uuid": "6e4f3b9c-1d50-4c3e-af81-304d5e6f7081"
    }
  ],
  "Values": [
    [
      "9f1a2b3c-4d5e-4f60-8a71-112233445566",
      "Verify 4-language parity corpus",
      1,
      true
    ],
    [
      "8e2b3c4d-5e6f-4a71-9b82-223344556677",
      "Compile Release_Version 350 dist bundles",
      2,
      false
    ]
  ]
}
```

### Example Schema 2: BEJSON `105a` Strict Primitive Config Document

Notice the `PascalCase` custom top-level headers (`Environment`, `Schema_Version`) and strict primitive-only `Fields` (`POL-002`):

```json
{
  "Format": "BEJSON",
  "Format_Version": "105a",
  "Format_Creator": "Elton Boehnen",
  "Environment": "production",
  "Schema_Version": "1.0.0",
  "Records_Type": [
    "AppConfig"
  ],
  "Fields": [
    {
      "name": "setting_key",
      "type": "string",
      "field_uuid": "7f504cad-2e61-4d4f-8092-415e6f708192"
    },
    {
      "name": "setting_value",
      "type": "string",
      "field_uuid": "80615dbe-3f72-4e50-91a3-526f708192a3"
    },
    {
      "name": "is_enabled",
      "type": "boolean",
      "field_uuid": "91726ecf-4083-4f61-a2b4-63708192a3b4"
    }
  ],
  "Values": [
    [
      "a1b2c3d4-e5f6-4a7b-8c9d-0e1f2a3b4c5d",
      "Is_Debug_Enabled",
      "false",
      false
    ],
    [
      "b2c3d4e5-f6a7-4b8c-9d0e-1f2a3b4c5d6e",
      "Libraries_Rel_Path",
      "../../libraries/libraries_105/Lib_PY/Core",
      true
    ]
  ]
}
```

### Example Schema 3: BEJSON `105SF` Single-File Multi-Entity Database (`4 + 2N` Law)

A `105SF` document contains strictly `4 + 2N` top-level keys (`Format`, `Format_Version`, `Format_Creator`, `Records_Type`, plus `Fields_<Entity>` and `Values_<Entity>` for each of the `N >= 2` entities) with document-wide unique `field_uuid` values and enforced intra-file foreign keys:

```json
{
  "Format": "BEJSON",
  "Format_Version": "105SF",
  "Format_Creator": "Elton Boehnen",
  "Records_Type": [
    "Project",
    "Milestone"
  ],
  "Fields_Project": [
    {
      "name": "project_name",
      "type": "string",
      "field_uuid": "1a2b3c4d-5e6f-4789-8abc-def012345678"
    }
  ],
  "Values_Project": [
    [
      "c0000001-1111-4222-8333-444444444444",
      "BEJSON_105"
    ]
  ],
  "Fields_Milestone": [
    {
      "name": "project_fk",
      "type": "string",
      "fk_target_entity": "Project",
      "fk_on_delete": "cascade",
      "field_uuid": "2b3c4d5e-6f70-489a-9bcd-ef0123456789"
    },
    {
      "name": "label",
      "type": "string",
      "field_uuid": "3c4d5e6f-7081-49ab-acde-f0123456789a"
    }
  ],
  "Values_Milestone": [
    [
      "d0000001-1111-4222-8333-555555555555",
      "c0000001-1111-4222-8333-444444444444",
      "Release_Version 350"
    ]
  ]
}
```

---

## 5. Repository Layout and Dependency Rules

```text
libraries_105/ (https://github.com/boehnenelton/BEJSON_105)
├── .github/workflows/    # Automated CI for Python, JS, TS, Bash, and Conformance
├── BEJSON/               # Self-hosted MFDB v1.40 governance ledger
│   ├── 105a.mfdb.bejson  # Root manifest (33 families, 698 errors, 23 metadata pins)
│   └── data/             # families.bejson, errors.bejson, metadata.bejson, library_changes.bejson
├── Lib_PY/               # 23 Python 3.10+ library families (Core + 22 feature families)
│   ├── Core/             # 16 stdlib-only Core modules + 20 test suites (355 cases)
│   └── <Family>/         # AI_Core, AI_Decisions, AI_Managed_Agents, Browser, Playwright, ...
├── Lib_JS/               # 7 JavaScript (ES2022/Node) families (Core + 6 feature families)
│   └── Core/             # 15 JS Core modules + 10 test suites (45 cases)
├── Lib_TS/               # 2 TypeScript 5.x strictly typed families (Core + AI_Core)
│   └── Core/             # 18 TS Core modules + index.ts + tsconfig.json + 9 test suites (130 cases)
├── Lib_SH/               # 1 Bash 4.4+/5.x family (Core)
│   └── Core/             # 16 Bash Core modules + 9 test suites (82 cases)
├── tools/                # 6 maintainer & build scripts (compile_core, parity, migrate, preflight)
├── dist/                 # Gitignored compiled single-file bundles (generated by compile_core.py)
├── docs/                 # Format 105 crash course (MD + HTML), architecture spec, BEHTML rules
├── dev/conformance/      # Cross-language differential corpus generator & regression probes
├── bejson_project.json   # RootPackage manifest (V5.9.26, Package_Version "177")
├── pyproject.toml        # Zero-dependency Python packaging metadata
├── package.json          # Zero-dependency JS/TS packaging metadata
├── run_tests.sh          # Unified portable test runner (--all, --py, --js, --ts, --sh, --families, --conformance)
├── ENTERPRISE.md         # Enterprise support tiers and commercial licensing
├── SUPPORT.md            # Community vs. commercial support routing
├── SECURITY.md           # Private vulnerability disclosure and security controls
└── LICENSE               # PolyForm Noncommercial License 1.0.0
```

### Strict Leaf-Dependency Rule

Every feature family in `libraries_105` obeys an enforceable unidirectional architecture:

- **`Core` is a strict leaf dependency:** Every feature family (`AI_Core`, `BEHTML`, `Browser`, `Canvas`, `Graphics`, `IntegrityCMS`, `Metrics`, `Playwright`, `Standards`, etc.) imports **from** `Core`; `Core` never imports from any feature family.
- **Delegated I/O and locking:** Feature families implement their own `lib_bejson_<Family>_core` and `lib_bejson_<Family>_validator`, which delegate all disk reads, atomic writes, `ResilientPIDLock` acquisition, and base validation to main `Core` (`lib_bejson_Core_*`).
- **Central read-only vs. vendored consumption:** Internal system tools consume a central `libraries_105` installation read-only via a relative `Libraries_Rel_Path`, while standalone distributable apps vendor byte-identical copies into their local `./lib/` directory.

---

## 6. Core Module Reference (16-Module Stack)

The Core layer is split into 16 focused modules in Python (`Lib_PY/Core/`) with 4-language behavioral parity tracked continuously by [tools/module_matrix.py](tools/module_matrix.py).

| Module ID (`@bejson:mod`) | Python Module (`Lib_PY/Core/`) | Primary Responsibility | 4-Way Parity (`module_matrix.py`) |
| --- | --- | --- | --- |
| `bejson_env` | `lib_bejson_Core_bejson_env.py` | Runtime environment detection, platform path helpers, and constants | `PARITY_4WAY` (PY/JS/TS/SH) |
| `bejson_errors` | `lib_bejson_Core_bejson_errors.py` | 81 canonical Core error codes (`E1`-`E86`), `knownVersions`, and `fk_on_delete` enums | `PARITY_4WAY` (PY/JS/TS/SH) |
| `bejson_path_guard` | `lib_bejson_Core_bejson_path_guard.py` | Root-confined path validation, traversal blocking, and symlink containment | `PARITY_4WAY` (PY/JS/TS/SH) |
| `bejson_schema` | `lib_bejson_Core_bejson_schema.py` | Schema definition helpers, `field_uuid` minting, and structural inspection | `PARITY_4WAY` (PY/JS/TS/SH) |
| `bejson_static_backend` | `lib_bejson_Core_bejson_static_backend.py` | Read-only static backend provider for bundled or immutable assets | Python Core |
| `bejson_secure_zip` | `lib_bejson_Core_bejson_secure_zip.py` | Zip-slip safe archive extraction and deterministic packaging | `PARITY_4WAY` (PY/JS/TS/SH) |
| `bejson_validator` | `lib_bejson_Core_bejson_validator.py` | Full `105`, `105a`, and `105SF` validation, P4 coercion, UUIDv4 and header checks | `PARITY_4WAY` (PY/JS/TS/SH) |
| `bejson_core` | `lib_bejson_Core_bejson_core.py` | Document creation, CRUD, `field_map` O(1) cache, `ResilientPIDLock`, and atomic writes | `PARITY_4WAY` (PY/JS/TS/SH) |
| `legacy_validator` | `lib_bejson_Core_legacy_validator.py` | Isolated validator for legacy `104`/`104a`, `Nested_Core`, and deprecated `104db` | `PARITY_4WAY` (PY/JS/TS/SH) |
| `bejson_parse` | `lib_bejson_Core_bejson_parse.py` | Strict JSON parsing (`allow_nan=False`) and malformed payload rejection | `EXCLUDED(2027-06-30)` (PY/JS/SH) |
| `bejson_provider` | `lib_bejson_Core_bejson_provider.py` | Abstract storage provider interface for pluggable persistence backends | Python Core |
| `bejson_state_management` | `lib_bejson_Core_bejson_state_management.py` | Durable application state persistence and safe state transitions (`bejson_state`) | `PARITY_4WAY` (PY/JS/TS/SH) |
| `legacy_core` | `lib_bejson_Core_legacy_core.py` | Isolated legacy `104`/`104a`/`104db` & `Nested_Core` operations + upgrade helpers | `PARITY_4WAY` (PY/JS/TS/SH) |
| `bejson_chunking` | `lib_bejson_Core_bejson_chunking.py` | Deterministic `105a` / `mfdb140` file chunking and reassembly with col-1 offsets | `PARITY_4WAY` (PY/JS/TS/SH) |
| `mfdb_validator` | `lib_bejson_Core_mfdb_validator.py` | `MFDB v1.40` manifest, `Parent_Hierarchy`, FK target, and journal integrity checks | `PARITY_4WAY` (PY/JS/TS/SH) |
| `mfdb_core` | `lib_bejson_Core_mfdb_core.py` | Multi-file relational CRUD, relocatable journal, and Phase-6 `restrict`/`cascade`/`null` | `PARITY_4WAY` (PY/JS/TS/SH) |

---

## 7. Ecosystem Family Catalog (33 Registered Families)

All 33 library families are tracked in the self-hosted [BEJSON/data/families.bejson](BEJSON/data/families.bejson) ledger (`23` Python, `7` JavaScript, `2` TypeScript, `1` Bash).

### Python Families (`Lib_PY/` - 23 Families)

#### Core, Storage, Standards, and CLI

| Family | Path | Purpose |
| --- | --- | --- |
| `Core` | `Lib_PY/Core` | Official `105`/`105a`/`105SF` Core, Validator, `MFDB v1.40`, locking, chunking, and isolated legacy support |
| `Standards` | `Lib_PY/Standards` | Standardized BEJSON `105a` logging sink (batched, PID-locked, row-capped, secure routing; errors 250-269) |
| `Standardized_Entities` | `Lib_PY/Standardized_Entities` | Core and Validator for the universal 14-field Format 105 entity schema (replaces deprecated `Taxonomies` and `Tax_Scaffolds`) |
| `CLI_Ext` | `Lib_PY/CLI_Ext` | CLI extension helpers (`cli_ext_core`, `cli_ext_grid`) delegating all I/O and locking to main `Core` |
| `Index` | `Lib_PY/Index` | BEJSON file indexing and fast search registry |
| `Metrics` | `Lib_PY/Metrics` | Format `105a` benchmark telemetry collector, validator, and stacked-bar SVG/Canvas renderer (errors 580-599) |
| `Taxonomies` | `Lib_PY/Taxonomies` | Deprecated taxonomy layer; replaced by `Standardized_Entities` |
| `Tax_Scaffolds` | `Lib_PY/Tax_Scaffolds` | Deprecated scaffold layer; replaced by `Standardized_Entities` |

#### AI, Agents, and Decisions

| Family | Path | Purpose |
| --- | --- | --- |
| `AI_Core` | `Lib_PY/AI_Core` | 3-tier multi-AI provider gateway (Gemini REST and Interactions, model catalog, config-gated tooling, plugin registry) |
| `AI_Decisions` | `Lib_PY/AI_Decisions` | Zero-dependency Gemini Decisions API (`/v1beta/decisions`), stdlib Files API helper, and `DecisionDispatcher` |
| `AI_Managed_Agents` | `Lib_PY/AI_Managed_Agents` | Zero-dependency Gemini Managed Agents (`/v1beta/agents`) CRUD, `AGENTS.md`/`SKILL.md` bundler, and BEJSON 105 state |
| `AI_Extensions` | `Lib_PY/AI_Extensions` | SHA-256 pinned AI extension plugins (`pre_cognitive_hydrate`, `post_cognitive_commit`, `post_think_stripper`, `pre_whitespace_normalizer`, `render_plain_text`) and profile compiler |
| `Modern_Agent` | `Lib_PY/Modern_Agent` | Modern Agent Design Core runtime, provider interfaces, and event loop (errors 540-579) |

#### Browser, Automation, and Workflows

| Family | Path | Purpose |
| --- | --- | --- |
| `Browser` | `Lib_PY/Browser` | Playwright/Termux browser playbook execution engine, SSRF route guards, and schema validator (errors 600-629) |
| `Playwright` | `Lib_PY/Playwright` | Playwright browser automation, Termux ARM64 support, site recon (`105SF`), and recipe dry-run tooling (errors 607-610) |
| `Automation` | `Lib_PY/Automation` | 3-zone automation FSM pipeline engine, barrier validator, and chunked framework registry |
| `Job` | `Lib_PY/Job` | JobMaker Format `105a`/`105` workflow job validator and lifecycle manager (errors 390-419) |

#### Publishing, Layout, Canvas, Graphics, and Gaming

| Family | Path | Purpose |
| --- | --- | --- |
| `IntegrityCMS` | `Lib_PY/IntegrityCMS` | Format 105 taxonomy-driven MTV scaffolding engine and admin dashboard backed by `MFDB v1.40` |
| `BEHTML` | `Lib_PY/BEHTML` | 8-lane deterministic spatial layout compiler, validator, and bootstrap (errors 300-329) |
| `Canvas` | `Lib_PY/Canvas` | Format `105a` SVG canvas studio configuration and frame sequence schemas (errors 630-649) |
| `Graphics` | `Lib_PY/Graphics` | Format `105a` blank-slate stages, row-per-frame animation ledgers, and multi-format export engine |
| `Gaming_Editors` | `Lib_PY/Gaming_Editors` | Format `105a` Sprite Studio, Tilemap Palette, HUD Stage, and Animation Studio core and validators |
| `EBook` | `Lib_PY/EBook` | Multi-chapter HTML technical e-book compiler and validator (errors 480-489) |

### JavaScript, TypeScript, and Bash Families (`Lib_JS/`, `Lib_TS/`, `Lib_SH/` - 10 Families)

| Language | Family | Path | Purpose |
| --- | --- | --- | --- |
| `JS` | `Core` | `Lib_JS/Core` | ES2022/Node BEJSON `105`/`105a`/`105SF`, `MFDB v1.40`, locking, and chunking runtime |
| `JS` | `BEHTML` | `Lib_JS/BEHTML` | 8-lane deterministic spatial layout compiler and validator (JS parity; errors 300-329) |
| `JS` | `Canvas` | `Lib_JS/Canvas` | Universal Canvas Core (reactive store, MTV collision engine, 8-lane spatial math, `mfdb140` packaging) |
| `JS` | `Canvas_Flow` | `Lib_JS/Canvas_Flow` | Flowchart extension built on `Lib_JS/Canvas` with Start/End invariants and midpoint connectors |
| `JS` | `Graphics` | `Lib_JS/Graphics` | Format `105a` blank-slate stages and row-per-frame animation ledgers (JS parity) |
| `JS` | `Gaming_Editors` | `Lib_JS/Gaming_Editors` | Format `105a` Gaming Editors JavaScript mirror (errors 520-539) |
| `JS` | `External` | `Lib_JS/External` | Vendored third-party dependency (`jszip.min.js`) |
| `TS` | `Core` | `Lib_TS/Core` | Strictly typed TypeScript 5.x Core, Validator, and `MFDB v1.40` runtime (`index.ts`) |
| `TS` | `AI_Core` | `Lib_TS/AI_Core` | TypeScript parity of `Lib_PY/AI_Core` (models, core bridge, profiles, pipeline, local guard) |
| `SH` | `Core` | `Lib_SH/Core` | Pure Bash 4.4+/5.x + `jq` Core, Validator, and `MFDB v1.40` runtime |

---

## 8. Quick Start (4 Native Runtimes)

All examples below use **Format 105** (`record_uuid` minted automatically at `row[0]`, `field_uuid` minted via field definition helpers, zero positional indexing, and crash-safe persistence).

### Python 3.10+ (Stdlib Only)

```python
from Lib_PY.Core.lib_bejson_Core_bejson_core import (
    ResilientPIDLock,
    bejson_core_add_record_105,
    bejson_core_atomic_write,
    bejson_core_create_105,
    bejson_core_define_field,
    bejson_core_get_field_map,
    bejson_core_load_file,
)
from Lib_PY.Core.lib_bejson_Core_bejson_validator import validate_bejson

doc = bejson_core_create_105("Task", [])
bejson_core_define_field(doc, "title", "string")
bejson_core_define_field(doc, "done", "boolean")

# Never pass record_uuid manually; Core mints a UUIDv4 at row[0]
row_uuid = bejson_core_add_record_105(doc, ["Ship BEJSON_105", False])

result = validate_bejson(doc)
assert result.valid, result.errors

# Resolve columns via O(1) field_map (zero hardcoded column offsets)
fmap = bejson_core_get_field_map(doc)
print("UUID:", row_uuid, "Title:", doc["Values"][0][fmap["title"]])

# Persist exclusively via ResilientPIDLock + atomic write
target = "tasks.105.bejson"
with ResilientPIDLock(target):
    bejson_core_atomic_write(target, doc)

# Reload cleanly (automatically strips any persisted cache keys at ingress)
loaded = bejson_core_load_file(target)
```

### JavaScript (ES2022 / Node.js)

```js
const core = require("./Lib_JS/Core/lib_bejson_Core_bejson_core.js");
const validator = require("./Lib_JS/Core/lib_bejson_Core_bejson_validator.js");

const doc = core.create105(["Task"], [
  core.defineField("title", "string"),
  core.defineField("done", "boolean"),
]);

const rowUuid = core.addRecord105(doc, ["Ship BEJSON_105", false]);
const result = validator.validateBEJSON(doc);
if (!result.valid) {
  throw new Error(JSON.stringify(result.errors));
}

const fmap = core.getFieldMap(doc);
console.log("UUID:", rowUuid, "Title:", doc.Values[0][fmap.title]);
```

### TypeScript 5.x

```ts
import {
  create105,
  addRecord105,
  defineField,
  getFieldMap,
  validateDocument,
} from "./Lib_TS/Core";

const doc = create105(["Task"], [
  defineField("title", "string"),
  defineField("done", "boolean"),
]);

addRecord105(doc, ["Ship BEJSON_105", false]);
const report = validateDocument(doc);
if (!report.valid) {
  throw new Error(`Validation failed: ${JSON.stringify(report.errors)}`);
}

const fmap = getFieldMap(doc);
console.log(doc.Values[0][fmap["title"]]);
```

### Bash 4.4+/5.x (Requires `jq`)

```bash
#!/usr/bin/env bash
set -euo pipefail

source ./Lib_SH/Core/lib_bejson_Core_bejson_core.sh
source ./Lib_SH/Core/lib_bejson_Core_bejson_validator.sh

# Validate an existing Format 105 or 105a file from shell pipelines
bejson_validate_file "./BEJSON/105a.mfdb.bejson"
```

---

## 9. MFDB v1.40 and Referential Integrity Workflow

**MFDB v1.40** (Multi-File Relational Database) coordinates multiple `.bejson` entity tables inside a directory without a database daemon:

1. **Root manifest (`105a.mfdb.bejson`):** A strict `105a` document with `Records_Type: ["mfdb"]` and `MFDB_Version: "1.40"` that registers every entity table (`entity_name`, `file_path`, `description`, `record_count`, `schema_version`, `primary_key`).
2. **Child entity files (`105`):** Each registered table is a Format `105` document storing a root-confined bidirectional `Parent_Hierarchy` pointer back to the manifest. All paths are validated by `bejson_path_guard` to prevent directory traversal or symlink escape.
3. **Phase-6 Referential Integrity:** Foreign-key columns declare `fk_target_entity` and `fk_on_delete` (`"restrict"`, `"cascade"`, or `"null"`). Deletes run an iterative O(V + E) cycle-safe graph traversal with two-pass diamond-safe `restrict` checks before mutating any file.
4. **Relocatable Journal and Clean-Journal Gate:** Every MFDB write logs relative paths to a crash-recovery journal and enforces a clean-journal gate on all writers so interrupted multi-file cascades recover deterministically.
5. **Internal Locking Rule:** Python `mfdb_core_*` APIs acquire their own `ResilientPIDLock` internally. Never wrap `mfdb_core_*` calls in an outer `ResilientPIDLock` on the same file, or you will self-deadlock.

### Example Schema 4: `105a.mfdb.bejson` Root Manifest

```json
{
  "Format": "BEJSON",
  "Format_Version": "105a",
  "Format_Creator": "Elton Boehnen",
  "MFDB_Version": "1.40",
  "DB_Name": "WorkspaceTracker",
  "DB_Description": "Serverless relational project and task store.",
  "Schema_Version": "1.0.0",
  "Records_Type": [
    "mfdb"
  ],
  "Fields": [
    {"name": "entity_name", "type": "string", "field_uuid": "a1111111-1111-4111-8111-111111111101"},
    {"name": "file_path", "type": "string", "field_uuid": "a1111111-1111-4111-8111-111111111102"},
    {"name": "description", "type": "string", "field_uuid": "a1111111-1111-4111-8111-111111111103"},
    {"name": "record_count", "type": "integer", "field_uuid": "a1111111-1111-4111-8111-111111111104"},
    {"name": "schema_version", "type": "string", "field_uuid": "a1111111-1111-4111-8111-111111111105"},
    {"name": "primary_key", "type": "string", "field_uuid": "a1111111-1111-4111-8111-111111111106"}
  ],
  "Values": [
    ["f0000001-0000-4000-8000-000000000001", "Projects", "data/projects.bejson", "Active projects", 1, "1.0.0", "record_uuid"],
    ["f0000001-0000-4000-8000-000000000002", "Tasks", "data/tasks.bejson", "Tasks linked to projects", 1, "1.0.0", "record_uuid"]
  ]
}
```

### Example Schema 5: MFDB Child Entity (`data/tasks.bejson`) with `Parent_Hierarchy` and `_fk`

```json
{
  "Format": "BEJSON",
  "Format_Version": "105",
  "Format_Creator": "Elton Boehnen",
  "Parent_Hierarchy": {
    "manifest_path": "../105a.mfdb.bejson",
    "entity_name": "Tasks"
  },
  "Records_Type": [
    "Tasks"
  ],
  "Fields": [
    {
      "name": "project_fk",
      "type": "string",
      "fk_target_entity": "Projects",
      "fk_on_delete": "cascade",
      "field_uuid": "b2222222-2222-4222-8222-222222222201"
    },
    {
      "name": "title",
      "type": "string",
      "field_uuid": "b2222222-2222-4222-8222-222222222202"
    }
  ],
  "Values": [
    [
      "e0000001-0000-4000-8000-000000000001",
      "c0000001-0000-4000-8000-000000000001",
      "Verify MFDB cascade delete"
    ]
  ]
}
```

---

## 10. Single-File Compilation and Tooling

The [tools/](tools/) directory provides 6 maintainer scripts for compilation, parity auditing, legacy upgrades, and CI preflight checks:

| Script (`tools/`) | Purpose |
| --- | --- |
| [compile_core.py](tools/compile_core.py) | Compiles tagged `@bejson:mod` Core modules into zero-dependency single-file bundles and executable templates in `dist/` (`Release_Version: 350`) |
| [run_parity_corpus.py](tools/run_parity_corpus.py) | Executes the 73-case 4-language differential spec parity corpus (`P2`-`P8`) and writes validated `dev/metrics/parity_report.105a.bejson` |
| [gen_parity_constants.py](tools/gen_parity_constants.py) | Verifies (`--check`) all 81 Core error constants, `knownVersions`, and `fk_on_delete` enums match identically across PY/JS/TS/SH |
| [module_matrix.py](tools/module_matrix.py) | Audits the 4-language Core module parity matrix (`13` `PARITY_4WAY`, `1` `EXCLUDED(2027-06-30)`) |
| [migrate_legacy.py](tools/migrate_legacy.py) | Upgrades legacy `104`/`104a`/`104db` documents to Format `105`/`105a`/`105SF` |
| [preflight.sh](tools/preflight.sh) | Portable environment and preflight verification script |

### Compiling Single-File Drop-In Bundles (`dist/`)

Every Core module declares `@bejson:mod id=<name> deps=<...>`, allowing full-runtime or minimal dependency-resolved extraction:

```bash
# Compile all 4 runtimes + standalone executable templates into dist/
python3 tools/compile_core.py --lang all

# Inspect all tagged modules and dependency graphs
python3 tools/compile_core.py --lang all --list

# Extract only specific modules + transitive dependencies into one drop-in file
python3 tools/compile_core.py --lang py --only bejson_core,bejson_validator -o my_bejson.py
python3 tools/compile_core.py --lang js --only bejson_core,bejson_validator -o my_bejson.js
python3 tools/compile_core.py --lang sh --only bejson_core,bejson_validator -o my_bejson.sh
python3 tools/compile_core.py --lang ts --only bejson_core,bejson_validators -o my_bejson.ts

# Run generated standalone templates
./dist/Compiled_BEJSON.py --self-test
./dist/Compiled_BEJSON.sh --self-test
```

Compiling `--lang all` generates 7 outputs in `dist/`: `bejson_core_bundle.py`, `bejson_core_bundle.js`, `bejson_core_bundle.ts`, `bejson_core_bundle.sh`, `Compiled_BEJSON.py`, `Compiled_BEJSON.sh`, and `Compiled_BEJSON.html`. Their SHA-256 digests are pinned in [BEJSON/data/metadata.bejson](BEJSON/data/metadata.bejson) and verified by `test_dist_bundle_parity.py`.

---

## 11. Running Tests and Cross-Language Conformance

Run the entire 4-language Core and differential conformance suite with one portable command via [run_tests.sh](run_tests.sh):

```bash
# Run Python Core, JS Core, TS Core, Bash Core, and 4-Language Conformance
bash run_tests.sh

# Run a targeted runtime or feature-family suite
bash run_tests.sh --py
bash run_tests.sh --js
bash run_tests.sh --ts
bash run_tests.sh --sh
bash run_tests.sh --conformance
bash run_tests.sh --families

# Permit a missing toolchain in minimal CI containers
bash run_tests.sh --all --allow-missing=ts
```

### Verified Baseline (`V5.9.26` / `PKG177-patch` / `Release_Version: 350`)

| Stage | Suites / Gates | Passed Cases / Checks | Failed |
| --- | :---: | :---: | :---: |
| **Python Core** | `20` | `355` | `0` |
| **JavaScript Core** | `10` | `45` | `0` |
| **TypeScript Core** | `9` | `130` | `0` |
| **Bash Core** | `9` | `82` | `0` |
| **4-Language Conformance and Registry Gates** | `4` | `81` (`73/73` corpus + `81` constants + `13` modules + `6/6` ledger) | `0` |
| **Total (`bash run_tests.sh`)** | **`52`** | **`693`** | **`0`** |

Merged per-language test logs are written to `dev/metrics/logs/results_{py,js,ts,sh,conformance}.log` (gitignored).

---

## 12. Governance Ledger, Error Registry, and Security Controls

`libraries_105` dogfoods its own storage engine. The [BEJSON/](BEJSON/) directory is a live, validated `MFDB v1.40` database ([BEJSON/105a.mfdb.bejson](BEJSON/105a.mfdb.bejson)) containing:

- **[BEJSON/data/families.bejson](BEJSON/data/families.bejson):** `33` registered library family records across PY, JS, TS, and SH.
- **[BEJSON/data/errors.bejson](BEJSON/data/errors.bejson):** `698` registered error codes across Core and feature families, checked for duplicates and ledger parity by `test_error_governance_and_ledger_parity.py`.
- **[BEJSON/data/metadata.bejson](BEJSON/data/metadata.bejson):** `23` release metadata records including `Release_Version: 350` anchors and SHA-256 `DIST_HASH` pins.
- **[BEJSON/data/library_changes.bejson](BEJSON/data/library_changes.bejson):** Structured change tracking across library revisions.

### Built-In Security Controls

- **Path Traversal and Symlink Confinement:** `bejson_path_guard` blocks `..` escapes, null bytes, and symlink escapes across PY/JS/TS/SH.
- **Zip-Slip Protection:** `bejson_secure_zip` validates archive member paths before extraction.
- **Prototype-Pollution Defense (JS/TS):** Field-map caches use `Object.create(null)` maps so keys such as `__proto__` or `constructor` cannot confuse lookups.
- **Fail-Closed Parsing and Coercion:** Non-finite numbers (`NaN`, `Infinity`) and malformed UTF-8 are rejected across all runtimes.
- **Browser and Playwright SSRF Guard:** `Lib_PY/Browser` and `Lib_PY/Playwright` enforce post-DNS SSRF blocking for private IPs, RFC-6598 CGNAT, IPv4-mapped IPv6, `*.localhost`, and `page.route()` redirects when `allow_private_ips=False`.
- **AI Extension Integrity:** All 5 `Lib_PY/AI_Extensions` plugins carry SHA-256 pinned manifests verified before loading.
- **Vulnerability Disclosure:** Report security issues privately per [SECURITY.md](SECURITY.md).

---

## 13. Honest Pitfalls, Constraints, and Anti-Patterns

Avoid these common mistakes when integrating `libraries_105`:

1. **Never declare `"record_uuid"` in `Fields`:** `row[0]` is an implicit system-managed UUIDv4 column in Format `105`/`105a`/`105SF`. Declaring it in `Fields` raises `E10`, and passing it to `bejson_core_add_record_105` shifts every column by one.
2. **Never bypass `Core` with raw file writes:** Writing `.bejson` files via `open(..., "w")`, `json.dump()`, `fs.writeFileSync()`, or shell `>` skips locking, validation, and atomic rename safety. Always use `ResilientPIDLock` + `bejson_core_atomic_write` (or `mfdb_core_*`).
3. **Never double-lock `mfdb_core_*` calls in Python:** `mfdb_core_*` acquires `ResilientPIDLock` internally on the manifest and entity files; wrapping it in your own outer lock on the same path causes lock contention or timeout.
4. **Never persist `_`-prefixed cache keys:** `_bejson_field_map` is an in-memory O(1) lookup cache. Persisting any `_`-prefixed top-level key or field name fails validation (`E10`/`E86`). Treat `bejson_core_strip_persisted_cache(doc)` as load-ingress only.
5. **Respect `105a` primitive-only boundaries:** Format `105a` forbids `array` and `object` field types (`E6`/`E8`) and requires `PascalCase` for any custom top-level header. Use Format `105` when nested column values are genuinely required.
6. **Recompile `dist/` after `git pull`:** Because `dist/` is gitignored, pulling new Core updates requires running `python3 tools/compile_core.py --lang all` so local `dist/bejson_core_bundle.*` bundles match the updated `metadata.bejson` SHA-256 pins.
7. **Bash version requirement:** `Lib_SH/Core` requires **Bash 4.4+/5.x** (associative arrays) plus `jq`. It is intentionally not POSIX `/bin/sh` compatible.

---

## 14. Verifiable Repositories, Documentation Hub, Support, License, and Changelog

### Verifiable BEJSON Ecosystem Repositories

All repositories below are hosted under [github.com/boehnenelton](https://github.com/boehnenelton) and built on or paired with `BEJSON_105`:

| Repository | Verified URL | Role in the BEJSON Ecosystem |
| --- | --- | --- |
| **`BEJSON_105` (`libraries_105`)** | [github.com/boehnenelton/BEJSON_105](https://github.com/boehnenelton/BEJSON_105) | This repository: 33-family multi-language BEJSON 105 & MFDB v1.40 library ecosystem |
| **`IntegrityCMS`** | [github.com/boehnenelton/IntegrityCMS](https://github.com/boehnenelton/IntegrityCMS) | Zero-SQL static publishing CMS backed by `BEJSON_105` and `MFDB v1.40` |
| **`CLI_Bejson`** | [github.com/boehnenelton/CLI_Bejson](https://github.com/boehnenelton/CLI_Bejson) | Command-line BEJSON `105`/`105a`/`105SF`/`MFDB` operator and validation suite |
| **`cli_chunker_105`** | [github.com/boehnenelton/cli_chunker_105](https://github.com/boehnenelton/cli_chunker_105) | BEJSON 105 project chunker, deterministic rebuilder, and web workstation (`v3.0.0`) |
| **`Chat105`** | [github.com/boehnenelton/Chat105](https://github.com/boehnenelton/Chat105) | BEJSON 105 profile chat and AI interface built on `Core`, `AI_Core`, and `AI_Extensions` |
| **`Modern_Agent`** | [github.com/boehnenelton/Modern_Agent](https://github.com/boehnenelton/Modern_Agent) | Config-routed, fail-closed agent runtime with process supervision and hash-chained sessions |
| **`NewAgent`** | [github.com/boehnenelton/NewAgent](https://github.com/boehnenelton/NewAgent) | Async agent terminal client with dual REST and Interactions engines (`v4.1.0`) |
| **`Canvas_Suite`** | [github.com/boehnenelton/Canvas_Suite](https://github.com/boehnenelton/Canvas_Suite) | BEJSON-backed Canvas, Graphics, and Flowchart studio suite |
| **`Indexer`** | [github.com/boehnenelton/Indexer](https://github.com/boehnenelton/Indexer) | BEJSON file/image deduplication, indexing, viewer, and CLI (`v2.4.0`) |
| **`GSorter`** | [github.com/boehnenelton/GSorter](https://github.com/boehnenelton/GSorter) | BEJSON-backed automated file and document sorting utility |

### Documentation Hub (`USER_DOCUMENTATION` vs. `DEVELOPER_MANUAL`)

- **USER_DOCUMENTATION:**
  - [docs/BEJSON_Crash_Course_105-V5.md](docs/BEJSON_Crash_Course_105-V5.md) - Authoritative BEJSON 105, 105a, 105SF, and MFDB 1.40 crash course (also rendered at [docs/BEJSON_Crash_Course_105-V5.html](docs/BEJSON_Crash_Course_105-V5.html))
  - [SUPPORT.md](SUPPORT.md) - Community vs. commercial support routing
  - [ENTERPRISE.md](ENTERPRISE.md) - SLA-backed enterprise support tiers, commercial licensing, and compliance packaging
- **DEVELOPER_MANUAL:**
  - [docs/FORMAT_VS_ARCHITECTURE.md](docs/FORMAT_VS_ARCHITECTURE.md) - File format specifications vs. MFDB orchestration layer
  - [docs/BEHTML_Z_RULES.md](docs/BEHTML_Z_RULES.md) and [docs/BEHTML_RULEBOOK_PROPOSAL.md](docs/BEHTML_RULEBOOK_PROPOSAL.md) - 8-lane deterministic spatial layout rules
  - [BEJSON/105a.mfdb.bejson](BEJSON/105a.mfdb.bejson) - Live self-hosted MFDB v1.40 governance ledger
  - [SECURITY.md](SECURITY.md) - Security controls and private vulnerability disclosure policy

### Video Walkthroughs

[![BEJSON AI Native Database (BEJSON_105)](https://img.youtube.com/vi/oEiUp6pABGo/hqdefault.jpg)](https://youtu.be/oEiUp6pABGo)

- **BEJSON AI Native Database (`BEJSON_105`):** [https://youtu.be/oEiUp6pABGo](https://youtu.be/oEiUp6pABGo)
- **How BEJSON Optimizes AI Attention and Token Costs:** [https://youtu.be/PfOMOQgFXx8](https://youtu.be/PfOMOQgFXx8)
- **JSON Is Killing AI:** [https://youtu.be/2ABI0mKUAZY](https://youtu.be/2ABI0mKUAZY)

### Author and License

Created by **Elton Boehnen** (`boehnenelton2024@gmail.com` - [boehnenelton2024.pages.dev](https://boehnenelton2024.pages.dev) - [github.com/boehnenelton](https://github.com/boehnenelton)).

Released under the [PolyForm Noncommercial License 1.0.0](LICENSE). Commercial usage and SLA support agreements are available via [ENTERPRISE.md](ENTERPRISE.md).

### Changelog

- `2026-11-23 (PKG133)`: Synced `Canvas_Flow` 1.1.0 into `Lib_JS`.
- `2026-12-01 (PKG138)`: Synced refactored `libraries_105` and standardized `Release_Version` headers across Core and families.
- `2026-12-02 (PKG139)`: Re-pinned `AI_Extensions` SHA-256 manifests, regenerated `AI_Core` freeze manifest, and standardized `bejson_project.json`.
- `2026-12-06 (PKG143-145)`: Completed red-team security hardening (`Object.create(null)` maps, iterative O(V + E) FK cascades, `path_guard` suites) and achieved 81/81 4-way error constant parity across PY/JS/TS/SH.
- `2026-12-10 (PKG151-154)`: Completed pure Format 105 Integrity Era migration, converged `105SF` into official Core, isolated deprecated `104db`/`Nested_Core` into `legacy_core`/`legacy_validator`, and updated `docs/FORMAT_VS_ARCHITECTURE.md`.
- `2026-12-22 (PKG165)`: Completed cross-layer drift audit remediation, aligned PolyForm Noncommercial 1.0.0 docs, and wired error governance into `run_tests.sh`.
- `2026-12-27 (PKG171-173)`: Hardened `Lib_PY/Browser` and `Lib_PY/Playwright` recipe systems with SSRF post-DNS and `page.route()` guards, TTL-bounded DNS cache, and pre-flight validation.
- `2026-12-31 (PKG177)`: Added `Lib_PY/AI_Decisions` (`v1.1.0`) and `Lib_PY/AI_Managed_Agents` (`v1.0.0`), bumped `Release_Version` to `350`, and fixed self-referencing FK deletes, journal recovery, fail-closed reads, and symlink confinement.
- `2026-12-31 (PKG177-patch)`: Remediated nightly9 audit findings F1-F9 across PY/JS/TS/SH Core, added relocatable MFDB journal + clean-journal gate, recompiled/re-pinned `Release_Version: 350` dist bundles (`bcc65b6c...`), and verified 693/693 checks passing.

*Author: Elton Boehnen - License: PolyForm Noncommercial 1.0.0*
