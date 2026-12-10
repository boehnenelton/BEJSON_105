# BEJSON 105SF vs MFDB 1.40 — read this before analyzing any Core library

Source of truth: BEJSON + MFDB Crash Course (v23). Author: Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton

Every Core library file (including the nesting modules) has a `Format_Scope:` header line. Trust it over filename guesses.

## One-sentence definitions
- **BEJSON 104 / 105a / 105SF** are the three **file formats** (`Format_Version`).
- **105SF** is a format: ONE file holding 2+ entity types.
- **MFDB** is NOT a format version. It is a **database architecture** built from existing formats: one 105a manifest + many 104 entity files.

## Side by side
| | BEJSON 105SF | MFDB |
|---|---|---|
| What it is | File format (`Format_Version: "105SF"`) | Architecture on top of 105a + 104 |
| Files | One file | Manifest `105a.mfdb.bejson` + one entity file per entity (`data/<entity>.bejson`) |
| Entities | 2+ in `Records_Type` | Manifest `Records_Type` is exactly `["mfdb"]`; each entity file has one type |
| Discriminator | `Record_Type_Parent` in column 0 of every record | None; the file itself is the entity |
| Field ownership | Every field (except the discriminator) carries `Record_Type_Parent` | Plain 104 fields |
| Null-padding | Required (fields owned by other entities are `null`) | Not used; records are dense |
| Custom top-level keys | Forbidden | Manifest (105a) carries `MFDB_Version`, `DB_Name`, ...; entity files (104) only `Parent_Hierarchy` |
| Back-reference | None | `Parent_Hierarchy`: relative path from entity file to manifest (mandatory) |
| Foreign keys | Convention: `_fk` suffix | Convention: `_fk` suffix; no enforcement |
| Best for | Small relational data in one file, LLM-editable | Larger / multi-file databases |
| Detection | `Format_Version == "105SF"` | `105a` + filename ends `.mfdb.bejson` (manifest); `104` + `Parent_Hierarchy` (entity) |

## Related terms (also not 105SF)
- **mfdb140**: a whole MFDB packed into one Chunked-105a document (sticky mounts via `.mfdb132_lock`). Packaging only.
- **Chunked-105a**: a directory tree stored in one 105a document (`*_chunking` modules).
- **Nested 104** (Core nesting modules): a complete 104 document embedded in a cell of a 104 document; max depth 16. Neither 105SF nor MFDB.
- **Standardization vs validation** (MFDB v1.31): structural failures are hard errors; convention failures are warnings.

## Naming traps in the code
- Error names such as `E_MFDB_CORE_LOCK_FAILED` live in the shared registry; modules outside MFDB may raise them.
- `bejson_core_create_105SF` / `createEmpty105SF` / `validate105SF` are the 105SF-only entry points in otherwise generic modules.
- `SCHEMA_MFDB_ENTITY_v5` / `SCHEMA_MFDB_MANIFEST_v5` describe MFDB entity and manifest rows. `SCHEMA_PROJECT_v140` uses a lowercase `record_type_parent` column that is not a valid 105SF discriminator (the spec name is `Record_Type_Parent`).
- `Doc_Chunker` (cli) stores its documents as real 105SF files (`*.105SF.bejson`).
