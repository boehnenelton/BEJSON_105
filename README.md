# BEJSON Core (`BEJSON_Core`)

**A zero-dependency, Git-diffable, flat-file relational database and validated positional JSON format with 4-language parity across Python, JavaScript, TypeScript, and Bash 4.4+/5.x.**

[![License: PolyForm Noncommercial 1.0.0](https://img.shields.io/badge/License-PolyForm_Noncommercial_1.0.0-black.svg)](LICENSE)
[![Enterprise Support](https://img.shields.io/badge/Support-Enterprise_Available-blue.svg)](ENTERPRISE.md)

---

## Table of Contents

- [Why BEJSON Core?](#why-bejson-core)
- [Repository Layout](#repository-layout)
- [Quick Start](#quick-start)
- [Running the Test Suites](#running-the-test-suites)
- [Single-File Compilation (`tools/compile_core.py`)](#single-file-compilation-toolscompile_corepy)
- [Enterprise Support & Security](#enterprise-support--security)
- [Documentation](#documentation)
- [Video Walkthroughs](#video-walkthroughs)
- [Author & License](#author--license)
- [Changelog](#changelog)

---

## Why BEJSON Core?

Most lightweight data tools force an awkward trade-off:
- **Standard JSON arrays of objects** repeat every key on every row and provide no schema enforcement, foreign-key integrity, or crash-safe writes.
- **SQLite** is fast and mature, but stores opaque binary files that cannot be cleanly diffed in Git or inspected directly in plain-text pipelines.
- **Pure-language JSON stores** (like TinyDB) are single-language NoSQL wrappers without relational cascades, tamper detection, or shell-script parity.

**BEJSON Core** fills that specific intersection:
- **Valid JSON, Positional Matrix:** Declares `Fields` once at the top of the file and stores records as positional arrays in `Values`—valid standard JSON readable by any JSON parser, with an O(1) in-memory field-map cache (`by_name_row`).
- **Multi-File Relational Integrity (MFDB v1.40):** Coordinates multiple entity `.bejson` files via a manifest with enforced foreign keys (`_fk`) and deterministic `ON DELETE CASCADE`, `RESTRICT` (with cycle protection), and `SET NULL`.
- **Integrity Era Format 105:** System-minted `record_uuid` (UUIDv4 at column 0), per-column `field_uuid`, and optional per-row SHA-256 tamper digests.
- **Crash-Safe POSIX Atomicity:** Two-phase staged writes (`.tmp.<pid>` -> `fsync` -> atomic `rename`) plus stale-lock recovery (`ResilientPIDLock`).
- **True Zero Dependencies, 4 Native Runtimes:** Identical validation, error codes, and MFDB behavior across **Python 3.10+**, **JavaScript (Node/ES2022)**, **TypeScript 5.x**, and **Bash 4.4+/5.x (non-POSIX; requires Bash >= 4.0)** (`jq` only for Bash).

### Why Positional Matrices Beat Repeated Object Keys

| JSON Is Killing AI | How BEJSON Optimizes AI Attention & Token Costs |
| :---: | :---: |
| [![JSON is killing AI](https://img.youtube.com/vi/2ABI0mKUAZY/hqdefault.jpg)](https://youtu.be/2ABI0mKUAZY) | [![How BEJSON optimizes AI attention and Token costs](https://img.youtube.com/vi/PfOMOQgFXx8/hqdefault.jpg)](https://youtu.be/PfOMOQgFXx8) |
| [Watch: JSON is killing AI](https://youtu.be/2ABI0mKUAZY) | [Watch: How BEJSON optimizes AI attention and Token costs](https://youtu.be/PfOMOQgFXx8) |

---

## Repository Layout

```text
BEJSON_Core/
├── .github/workflows/    # Automated CI for Python, JS, Bash & Conformance
├── Lib_PY/Core/          # Python 3.10+ stdlib-only runtime, upgrade CLI + tests
├── Lib_JS/Core/          # JavaScript (ES2022 / Node) runtime + unit tests
├── Lib_TS/               # TypeScript 5.x strictly typed runtime + index.ts + tsconfig.json
├── Lib_SH/Core/          # Pure Bash 4.4/5.x runtime + unit tests
├── dev/conformance/      # Cross-language conformance corpus generator & drivers
├── docs/                 # Format 105 crash course & architecture spec
├── pyproject.toml        # Zero-dependency Python packaging
├── package.json          # Zero-dependency JS/TS packaging
├── run_tests.sh          # Unified portable test runner
├── ENTERPRISE.md         # Enterprise support tiers & commercial services
├── SUPPORT.md            # Community vs. commercial support routing
├── SECURITY.md           # Vulnerability disclosure & security controls
└── LICENSE               # PolyForm Noncommercial 1.0.0 License
```

---

## Quick Start

### Python
```python
from Lib_PY.Core.lib_bejson_Core_bejson_core import (
    bejson_core_create_104,
    bejson_core_add_record,
    bejson_core_get_field_map,
    bejson_core_write_atomic,
)
from Lib_PY.Core.lib_bejson_Core_bejson_validator import validate_bejson

doc = bejson_core_create_104(
    records_type=["Task"],
    fields=[
        {"name": "title", "type": "string"},
        {"name": "done", "type": "boolean"},
    ],
)
bejson_core_add_record(doc, ["Ship BEJSON_Core", False])

is_valid, errors = validate_bejson(doc)
assert is_valid, errors

fmap = bejson_core_get_field_map(doc)
print(doc["Values"][0][fmap["title"]])  # "Ship BEJSON_Core"
bejson_core_write_atomic("tasks.105.bejson", doc)
```

### JavaScript / Node.js
```js
const core = require("./Lib_JS/Core/lib_bejson_Core_bejson_core.js");
const validator = require("./Lib_JS/Core/lib_bejson_Core_bejson_validator.js");

const doc = core.create105(["Task"], [
  { name: "title", type: "string" },
  { name: "done", type: "boolean" },
]);
core.addRecord105(doc, ["Ship BEJSON_Core", false]);
const result = validator.validateBEJSON(doc);
console.log("Valid:", result.valid);
```

### TypeScript
```ts
import { validateDocument } from "./Lib_TS";
```

### Bash
```bash
source ./Lib_SH/Core/lib_bejson_Core_bejson_core.sh
source ./Lib_SH/Core/lib_bejson_Core_bejson_validator.sh
```

---

## Running the Test Suites

Run all available runtime test suites (Python, JavaScript, Bash, Conformance) with one command:

```bash
bash run_tests.sh
```

Or run a single runtime:
```bash
bash run_tests.sh --py
bash run_tests.sh --js
bash run_tests.sh --sh
bash run_tests.sh --conformance
```

---


---

## Single-File Compilation (`tools/compile_core.py`)

Every Core module carries a single-line `@bejson:mod id=<name> deps=<...>` tag so you can compile either an entire runtime or a dependency-resolved subset into a single drop-in file:

```bash
# Compile all 4 runtimes (Python, JavaScript, Bash, TypeScript) + executable templates into dist/
python3 tools/compile_core.py --lang all

# Inspect tagged modules & dependencies across all 4 languages
python3 tools/compile_core.py --lang all --list

# Extract only specific modules + transitive dependencies into one file
python3 tools/compile_core.py --lang py --only bejson_core,bejson_validator -o my_bejson.py
python3 tools/compile_core.py --lang js --only bejson_core,bejson_validator -o my_bejson.js
python3 tools/compile_core.py --lang sh --only bejson_core,bejson_validator -o my_bejson.sh
python3 tools/compile_core.py --lang ts --only bejson_core,bejson_validators -o my_bejson.ts

# Run generated executable app templates standalone
./dist/Compiled_BEJSON.py --self-test
./dist/Compiled_BEJSON.sh --self-test
# Open dist/Compiled_BEJSON.html in any browser and click "Run BEJSON Core Self-Test" 
```

## Enterprise Support & Security

- **Enterprise Support & Commercial Agreements:** See [`ENTERPRISE.md`](ENTERPRISE.md) for SLA-backed support, air-gapped compliance packaging, priority security advisories, and custom migration consulting.
- **Support Routing:** See [`SUPPORT.md`](SUPPORT.md).
- **Security Policy:** See [`SECURITY.md`](SECURITY.md) for private vulnerability reporting.

---

## Documentation

- [`docs/BEJSON_Crash_Course_105-V5.md`](docs/BEJSON_Crash_Course_105-V5.md) - Authoritative BEJSON 105, 105SF, and MFDB 1.40 crash course
- [`docs/FORMAT_VS_ARCHITECTURE.md`](docs/FORMAT_VS_ARCHITECTURE.md) — File formats vs. MFDB orchestration layer
- [`dev/conformance/README.md`](dev/conformance/README.md) — Cross-language validator and foreign-key conformance harness

### Video Walkthroughs

[![BEJSON AI Native Database (BEJSON_105)](https://img.youtube.com/vi/oEiUp6pABGo/hqdefault.jpg)](https://youtu.be/oEiUp6pABGo)

- **BEJSON AI Native Database (`BEJSON_105`):** [https://youtu.be/oEiUp6pABGo](https://youtu.be/oEiUp6pABGo)
- **How BEJSON Optimizes AI Attention and Token Costs:** [https://youtu.be/PfOMOQgFXx8](https://youtu.be/PfOMOQgFXx8)
- **JSON Is Killing AI:** [https://youtu.be/2ABI0mKUAZY](https://youtu.be/2ABI0mKUAZY)

---

## Author & License

Created by **Elton Boehnen** (`boehnenelton2024@gmail.com` · `github.com/boehnenelton`).  
Released under the [PolyForm Noncommercial License 1.0.0](LICENSE).

## Changelog
- **2026-12-22 (PKG165)**: Completed cross-layer drift audit remediation (synced metadata.bejson version anchors & dist hashes, aligned PolyForm Noncommercial 1.0.0 license docs, repointed moved demo paths, wired error governance into run_tests.sh, backfilled Release_Version: 320 headers).
- **2026-12-02 (PKG139)**: Re-pinned AI_Extensions plugin hashes, regenerated AI_Core freeze manifest, restored .gitignore/.github/tools, standardized bejson_project.json.
- **2026-12-01 (PKG138)**: Synced refactored Libraries_105 from FinalVerified; updated non-310 Release_Version headers to 311 (201 files), preserved 310 (109 files).
