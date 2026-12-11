# BEJSON 105SF vs MFDB 1.40 — Read This Before Analyzing Any Core Library

Source of truth: BEJSON + MFDB Crash Course (Edition 25 / `BEJSON_Crash_Course_105-V5.md`). Author: Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton

Every Core library file has a `Format_Scope:` header line. Trust it over filename guesses.

## One-Sentence Definitions
- **BEJSON 105 / 105a / 105SF** are the three **Integrity Era file formats** (`Format_Version`) supported directly by Official BEJSON Core (`lib_bejson_Core_bejson_core` and `lib_bejson_Core_bejson_validator`).
- **105SF** is a single-file multi-entity format: ONE file holding 2+ entity types with separate `Fields_<Entity>` / `Values_<Entity>` sections, zero null-padding, document-wide unique `field_uuid` and `record_uuid`, and declarative foreign keys (`restrict | cascade | null`).
- **MFDB 1.40** is NOT a format version. It is a **multi-file database architecture** built from `105a` + `105`: one `105a.mfdb.bejson` manifest plus dense `105` entity files linked by `Parent_Hierarchy`.
- **104db (DEPRECATED)** and **Nested BEJSON** are isolated in `lib_bejson_Core_legacy_core` and `lib_bejson_Core_legacy_validator`. Do NOT start new projects with `104db`; use `105SF` or `MFDB 1.40`.

## Side by Side
| | BEJSON 105SF | MFDB 1.40 |
|---|---|---|
| What it is | File format (`Format_Version: "105SF"`) | Architecture on top of `105a` + `105` |
| Files | One file | Manifest `105a.mfdb.bejson` + one dense `105` entity file per entity (`data/<entity>.bejson`) |
| Entities | 2+ in `Records_Type` with strict `4 + 2N` top-level keys (`Fields_<E>`, `Values_<E>`) | Manifest `Records_Type` is `["mfdb"]`; each entity file has one type |
| Row Identity | Implicit `record_uuid` (UUIDv4) at column 0 of every `Values_<E>` row | Implicit `record_uuid` (UUIDv4) at column 0 of every entity row |
| Field Identity | Mandatory `field_uuid` (UUIDv4) on every field; document-wide unique | Mandatory `field_uuid` (UUIDv4) on every field; per-entity unique |
| Null-padding | None (each entity has its own dense `Values_<E>` table) | None (records are dense) |
| Custom top-level keys | Forbidden (strict `4 + 2N` contract) | Manifest (`105a`) carries `MFDB_Version`, `DB_Name`, ...; entity files (`105`) carry `Parent_Hierarchy` |
| Back-reference | None | `Parent_Hierarchy`: relative path from entity file to manifest (mandatory) |
| Foreign keys | Built-in `fk_target_entity` + `fk_on_delete` (`restrict`, `cascade`, `null`) | Built-in `fk_target_entity` + `fk_on_delete` (`restrict`, `cascade`, `null`) when `Ref_Integrity` enabled |
| Best for | Portable single-file relational data, configs, LLM-editable multi-entity stores | Larger / multi-file relational databases with independent entity tables |
| Detection | `Format_Version == "105SF"` | `105a` + filename ends `.mfdb.bejson` (manifest); `105` + `Parent_Hierarchy` (entity) |

## Related Terms
- **mfdb140**: an entire MFDB 1.40 database packed into one `Chunked-105a` document. Packaging/transport only.
- **Chunked-105a**: a directory tree stored in one `105a` document (`*_chunking` modules).
- **Legacy Modules (`legacy_core` / `legacy_validator`)**: hold deprecated `104db` (single-table `Record_Type_Parent` + null-padding, maintained for legacy projects only) and moved `Nested_Core` (complete `105` document embedded inside a cell of a `105` document).
