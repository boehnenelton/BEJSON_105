# Enterprise Support & Commercial Services

`BEJSON_Core` is open-source under the [PolyForm Noncommercial License 1.0.0](LICENSE) so engineering teams can evaluate, audit, and deploy it without licensing friction. For organizations running BEJSON 105 and MFDB v1.40 in regulated, air-gapped, or mission-critical environments, commercial support and engineering services are available directly from the author.

## Why Enterprises Adopt BEJSON Core

- **Zero Supply-Chain Footprint:** Zero third-party PyPI or npm runtime dependencies. Simplifies SBOM audits, air-gapped deployments, and strict InfoSec approvals.
- **Cryptographic Tamper Evidence:** Integrity Era Format 105 supports system-minted column-0 UUIDv4 (`record_uuid`), immutable column identifiers (`field_uuid`), and per-record SHA-256 digests (`E90`–`E95` tamper gates).
- **Crash-Safe POSIX Durability:** Two-phase staged writes (`.tmp.<pid>` -> `fsync` -> atomic `rename`) with `ResilientPIDLock` stale-lock recovery and path-traversal guards.
- **Polyglot Parity:** Identical validation, error codes, and relational cascade rules across Python 3.10+, JavaScript, TypeScript, and POSIX Bash—verified by an automated cross-language conformance harness.

## Support Tiers

| Capability | Community (PolyForm Noncommercial) | Enterprise Support | Dedicated / Custom |
|---|---|---|---|
| Core 4-Language Runtimes + MFDB v1.40 | Included | Included | Included |
| Public Issue Tracker & Discussions | Best-effort | Priority Triage | Dedicated Channel |
| Security Advisories & Patching | Public releases | Coordinated Early Notice | Custom Patch SLA |
| Architecture & Migration Consulting | — | Included | Embedded / On-Demand |
| Air-Gapped Packaging & Compliance Sign-Off | Self-service | Assisted | Full Turnkey |
| Commercial Agreement / Custom Licensing | — | Available | Available |

## Contact

To request an Enterprise Support agreement, commercial SLA, security questionnaire response, or custom adapter/migration work:

- **Email:** `boehnenelton2024@gmail.com` (Subject: `[BEJSON_Core Enterprise] <Organization>`)
- **Web:** `https://boehnenelton2024.pages.dev`
- **GitHub:** `https://github.com/boehnenelton`
