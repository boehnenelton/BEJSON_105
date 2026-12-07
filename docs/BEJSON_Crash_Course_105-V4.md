# BEJSON + SF + MFDB Crash Course - 105 Edition

**Version:** 105-V4 | **Formats:** `104` / `104a` / `104SF` / `105` / `105a` / `105SF` | **MFDB:** `1.40` | **Chunking:** `1.32`
**Format Creator:** Elton Boehnen - [https://boehnenelton2024.pages.dev](https://boehnenelton2024.pages.dev)
**Date:** 2026-12-06

This document defines the authoritative rules for BEJSON 105, Single-File Multi-Entity (`104SF` / `105SF`), and MFDB `1.40`. Learn the layout, obey the invariants, ship valid data.

---

## 1. Core Invariants (All BEJSON Formats)

BEJSON is a positional tabular JSON format. Column definitions live in `Fields`; row data lives in `Values` in the exact same order.

### Mandatory Top-Level Keys
Every standard BEJSON file (`104`, `104a`, `105`, `105a`) requires these 6 keys:

```json
{
  "Format": "BEJSON",
  "Format_Version": "105",
  "Format_Creator": "Elton Boehnen",
  "Records_Type": ["SensorReading"],
  "Fields": [ ... ],
  "Values": [ ... ]
}
```

- `Format`: Must equal `"BEJSON"`.
- `Format_Creator`: Must equal `"Elton Boehnen"`.
- `Format_Version`: One of `"104"`, `"104a"`, `"104SF"`, `"105"`, `"105a"`, `"105SF"`. (`"104db"` and `"105db"` are deprecated; see Section 5.)
- `_`-prefixed top-level keys (such as `_bejson_field_map`) are runtime-only and **forbidden on disk** (`E_RESERVED_KEY_COLLISION = 10` / `E_SF_ENTITY_KEY_MISMATCH = 86`). Always strip them on serialize.

### The Six Data Types
Field `type` must be one of these six lowercase strings:

| Type | Valid JSON Values | Notes |
| :--- | :--- | :--- |
| `string` | `"text"`, `null` | Also used for UUIDs and ISO-8601 UTC timestamps (`2026-12-06T12:00:00Z`). |
| `integer` | `42`, `-7`, `null` | Booleans (`true`/`false`) and floats (`1.5`) are rejected. |
| `number` | `42`, `3.14`, `null` | Booleans (`true`/`false`) and `NaN`/`Infinity` are rejected. |
| `boolean` | `true`, `false`, `null` | Strict JSON boolean only. |
| `array` | `[...]`, `null` | Allowed in `104`, `105`, `104SF`, `105SF`. **Forbidden in `104a` / `105a`.** |
| `object` | `{...}`, `null` | Allowed in `104`, `105`, `104SF`, `105SF`. **Forbidden in `104a` / `105a`.** |

- `null` is valid in any data column to represent a missing value.
- Field names must be unique per entity, non-empty, and never start with `_`.
- Never reorder, retype, or remove columns in place on live data; append new fields at the end and pad existing rows with `null`.

---

## 2. Single-Entity 105 Formats (`105` and `105a`)

BEJSON 105 adds **UUIDv4 identity** to every column (`field_uuid`) and every row (`record_uuid`).

### Row Offset Rule
`record_uuid` lives in a reserved leading column (`row[0]`) that is **not** declared in `Fields`:

| Format | Row Layout | Row Length | `Fields[i]` Row Index |
| :--- | :--- | :---: | :---: |
| `104` / `104a` | `[v0, v1, ...]` | `len(Fields)` | `i` |
| `105` / `105a` | `[record_uuid, v0, v1, ...]` | `len(Fields) + 1` | `i + 1` |

Use `bejson_core_get_field_map(doc)` to get row indices automatically. Never hard-code offsets.

### BEJSON `105` (Single Entity, All Six Types)
- `Records_Type`: Exactly 1 entity name.
- Custom top-level headers: **Forbidden** (only optional `Parent_Hierarchy` is permitted for MFDB entity files).
- Every field requires a unique UUIDv4 `field_uuid`.
- Every row requires a unique UUIDv4 `record_uuid` at `row[0]`.

```json
{
  "Format": "BEJSON",
  "Format_Version": "105",
  "Format_Creator": "Elton Boehnen",
  "Records_Type": ["SensorReading"],
  "Fields": [
    {"name": "sensor_id", "type": "string", "field_uuid": "a1b2c3d4-0001-4000-8000-000000000001"},
    {"name": "reading_c", "type": "number", "field_uuid": "a1b2c3d4-0002-4000-8000-000000000002"},
    {"name": "tags",      "type": "array",  "field_uuid": "a1b2c3d4-0003-4000-8000-000000000003"}
  ],
  "Values": [
    ["9f8e7d6c-0001-4000-8000-000000000001", "S001", 23.5, ["indoor"]]
  ]
}
```

### BEJSON `105a` (Config and Metadata)
- `Records_Type`: Exactly 1 entity name.
- Custom top-level headers: **Allowed** (`PascalCase` metadata keys).
- Field types: **Primitives only** (`string`, `integer`, `number`, `boolean`). `array` and `object` are rejected.
- Note: MFDB manifests remain `104a` (never `105a`).

---

## 3. Single-File Multi-Entity Formats (`104SF` and `105SF`) - Rules Set in Stone

`104SF` and `105SF` are the canonical single-file multi-entity BEJSON formats. They replace `104db`/`105db` completely using a **flat-suffix topology** (`Fields_<ENTITY>` / `Values_<ENTITY>`) with **zero null-padding** and **no `Record_Type_Parent` column**.

### 3.1 Top-Level Key Contract (`4 + 2N` Law)
An SF document with `N` entities in `Records_Type` must have **exact** top-level keys on disk:

1. `Format`: `"BEJSON"`
2. `Format_Version`: `"104SF"` or `"105SF"`
3. `Format_Creator`: `"Elton Boehnen"`
4. `Records_Type`: Array of `N >= 2` unique entity names
5. For every entity `<E>` in `Records_Type`:
   - `Fields_<E>`: Non-empty array of field objects
   - `Values_<E>`: 2D array of dense rows

**Hard Rules:**
- Total persisted top-level keys **must** equal `4 + 2N`. Missing pairs, orphaned `Fields_*`/`Values_*` keys, bare `Fields`/`Values`, custom headers, or persisted `_`-prefixed keys are rejected (`E_SF_ENTITY_KEY_MISMATCH = 86`).
- Every entity identifier in `Records_Type` must match `^[A-Za-z][A-Za-z0-9_]*$` and be unique (`E_SF_INVALID_ENTITY_NAME = 87`).
- `Records_Type` must list **at least 2 entities** (`E_INVALID_RECORDS_TYPE = 5`). Use `104` or `105` for single-entity files.

### 3.2 `104SF` vs. `105SF` Rules

| Rule | `104SF` (Foundational Era) | `105SF` (Integrity Era) |
| :--- | :--- | :--- |
| Row layout | `[v0, v1, ...]` (0-offset) | `[record_uuid, v0, v1, ...]` (`+1` uniform offset) |
| Row length | `len(Fields_<E>)` | `len(Fields_<E>) + 1` |
| `field_uuid` on fields | **Forbidden** (`E_INVALID_FIELDS = 6`) | **Required**, valid UUIDv4, unique **document-wide** (`80` / `85`) |
| `record_uuid` at `row[0]` | None | **Required**, valid UUIDv4, unique **document-wide** (`82` / `88`) |
| Field named `record_uuid` | Allowed | **Forbidden** (`E_RESERVED_KEY_COLLISION = 10`) |
| Field starting with `_` | **Forbidden** (`10`) | **Forbidden** (`10`) |
| Field names unique | Per entity (`6`) | Per entity (`84`) |
| Foreign Keys (`fk_*`) | **Forbidden** (`47`) | **Supported and enforced** (Section 3.3) |
| Allowed data types | All 6 (`string`, `integer`, `number`, `boolean`, `array`, `object`) | All 6 (`string`, `integer`, `number`, `boolean`, `array`, `object`) |

### 3.3 Cross-Entity Foreign Keys (`105SF` Only)
A `105SF` field declares a foreign key pointing to another entity's `record_uuid`:

```json
{
  "name": "dept_uuid_fk",
  "type": "string",
  "field_uuid": "22222222-0002-4000-8000-000000000002",
  "fk_target_entity": "Department",
  "fk_on_delete": "cascade"
}
```

**Hard FK Rules:**
1. `fk_target_entity` must name an entity present in `Records_Type` (`E_MFDB_FK_TARGET_ENTITY_UNKNOWN = 43`). Self-references (an entity targeting itself) are allowed.
2. An FK field must have `"type": "string"` (`E_MFDB_FK_INVALID_ON_DELETE = 47`).
3. `fk_on_delete` is **mandatory** whenever `fk_target_entity` is declared and must be one of `"restrict"`, `"cascade"`, or `"null"` (`47`). Declaring `fk_on_delete` without `fk_target_entity` is rejected (`47`).
4. `null` cell values are always valid (no relationship). Any non-null FK cell must match an existing `record_uuid` in `Values_<fk_target_entity>` (`E_MFDB_FK_UNRESOLVED = 39`).
5. **Write-time enforcement:** `sf_core_add_record` and `sf_core_update_record` validate field names, cell data types (`8`), UUIDv4 syntax (`82`), document-wide `record_uuid` uniqueness (`88`), and FK resolution (`39`) **before** mutating the document.
6. **Atomic deletes:** `sf_core_delete_record` executes a two-phase plan-then-commit graph traversal in memory:
   - `restrict`: Aborts with `E_MFDB_FK_RESTRICT_VIOLATION = 44`; document remains untouched.
   - `cascade`: Deletes child records recursively; aborts with `E_MFDB_FK_CASCADE_CYCLE = 45` on cycles; document remains untouched.
   - `null`: Sets referencing FK cells on surviving child rows to `null`.

### 3.4 Complete `105SF` Example

```json
{
  "Format": "BEJSON",
  "Format_Version": "105SF",
  "Format_Creator": "Elton Boehnen",
  "Records_Type": ["Department", "Employee"],
  "Fields_Department": [
    {"name": "dept_name", "type": "string", "field_uuid": "11111111-0001-4000-8000-000000000001"}
  ],
  "Values_Department": [
    ["aaaaaaaa-0001-4000-8000-000000000001", "Engineering"]
  ],
  "Fields_Employee": [
    {"name": "emp_name", "type": "string", "field_uuid": "22222222-0001-4000-8000-000000000001"},
    {
      "name": "dept_uuid_fk",
      "type": "string",
      "field_uuid": "22222222-0002-4000-8000-000000000002",
      "fk_target_entity": "Department",
      "fk_on_delete": "cascade"
    }
  ],
  "Values_Employee": [
    ["bbbbbbbb-0001-4000-8000-000000000001", "Alice Vance", "aaaaaaaa-0001-4000-8000-000000000001"]
  ]
}
```

### 3.5 Runtime Cache and Serialization Rules
- `sf_core_create_document` and `sf_core_load_file` return documents **born warm** with an in-memory `_bejson_field_map` (two-level entity map + global `field_uuid` index + `reverse_fks` + `by_col_type` + row-count-stamped UUID index).
- `sf_core_get_field_map(doc)` verifies the structural schema fingerprint on every call and transparently rebuilds if stale.
- `sf_core_transaction(doc)` batches schema mutations into a single cache rebuild on exit.
- `sf_core_serialize(doc)` and `sf_core_atomic_write(path, doc)` strip all `_` and `*` runtime keys before writing atomically (`temp -> fsync -> replace`).

### 3.6 Working with `105SF` (Python)

```python
from lib_bejson_Core_sf_core import (
    sf_core_define_field, sf_core_create_document, sf_core_add_record,
    sf_core_get_records, sf_core_get_by_uuid, sf_core_update_record,
    sf_core_delete_record, sf_core_atomic_write, sf_core_load_file,
)

doc = sf_core_create_document({
    "Department": [sf_core_define_field("dept_name", "string")],
    "Employee": [
        sf_core_define_field("emp_name", "string"),
        sf_core_define_field("dept_uuid_fk", "string", fk_target_entity="Department", fk_on_delete="cascade"),
    ],
})
dept_id = sf_core_add_record(doc, "Department", {"dept_name": "Engineering"})
emp_id  = sf_core_add_record(doc, "Employee", {"emp_name": "Alice", "dept_uuid_fk": dept_id})
sf_core_update_record(doc, "Employee", emp_id, {"emp_name": "Alice Vance"})
sf_core_atomic_write("org.105sf.bejson", doc)

# Cascade delete removes Department + dependent Employee atomically in memory
report = sf_core_delete_record(doc, "Department", dept_id)
```

---

## 4. MFDB `1.40` (Multi-File Database)

Use MFDB when datasets grow too large for a single `105SF` file or require per-entity file isolation.

```text
mydb/
  104a.mfdb.bejson      <- Manifest (always 104a, always at DB root)
  data/
    customer.bejson     <- Entity file (104 or 105)
    order.bejson        <- Entity file (104 or 105)
```

### Manifest Rules (`104a.mfdb.bejson`)
- `Format_Version`: `"104a"` (never `105a`).
- `Records_Type`: `["mfdb"]`.
- `MFDB_Version`: `"1.40"` for 105 / `Ref_Integrity` databases.
- `Network_Role`: Optional; if present must be `"Master"`, `"Slave"`, or `"Standalone"` (`30`).
- `Ref_Integrity`: `"true"` or `"false"` (string; off by default). Enable with `mfdb_core_enable_ref_integrity(manifest)`.
- Required fields: `entity_name` and `file_path` (unique, non-null, relative, confined inside DB root; absolute paths and `..` escapes fail with `33`).

### Entity File Rules
- Format: `"104"` or `"105"` only (`104a`, `105a`, `104db`, `105db`, `104SF`, `105SF` are rejected as MFDB entities).
- `Parent_Hierarchy`: Required relative path from the entity file's directory back to the manifest (e.g. `"../104a.mfdb.bejson"`), confined inside the DB root.
- `Records_Type`: Exactly 1 string matching the manifest's `entity_name` (case-sensitive, `34`).
- Bidirectional link: Manifest must list the entity file AND the entity's `Parent_Hierarchy` must point back to that exact manifest (`38`).
- `record_count` mismatch in the manifest is a non-fatal warning; sync with `mfdb_core_sync_all_counts(manifest)`.

### Referential Integrity (`1.40`)
- Declared on `105` entity fields via `fk_target_entity` and `fk_on_delete` (`restrict` | `cascade` | `null`; absent defaults to `restrict`, explicit `null` is rejected with `47`).
- Enforced at write time by `mfdb_core_add_entity_record_105`, `mfdb_core_update_entity_record_105`, and `mfdb_core_delete_entity_record_105` when `Ref_Integrity == "true"`.
- Audit any MFDB with `validate_mfdb_database(manifest, strict_fk=True)` or `mfdb_validator_check_referential_integrity(manifest)`.

### MFDB-132 Single-File Archive
`bejson_core_chunking_create_mfdb132_package(mfdb_root_dir, db_name)` packs an entire MFDB directory (104 or 105 entities) into one Chunked-104a container (`Schema_Name: "MFDB-132"`, lock file `.mfdb132_lock`). Commits are validation-gated.

---

## 5. Upgrades and Deprecated Formats

### Upgrading to `105` / `105SF`
- Single-entity (`104` -> `105`, `104a` -> `105a`): `bejson_core_upgrade_to_105(doc, source_path)` (dry run: `bejson_core_upgrade_dry_run`).
- Multi-entity (`104db`, `105db`, `104SF` -> `105SF`): `bejson_core_upgrade_to_105sf(doc, source_path)` (dry run: `bejson_core_upgrade_to_105sf_dry_run`).
- Both paths validate the source first (`E_UPGRADE_VALIDATION_FAILED = 83`), preserve valid `105db` UUIDs, strip `Record_Type_Parent` and null-padding, validate the output, back up the original to `Backups/`, and swap atomically.
- Never hand-edit `Format_Version` on a 104 file to `105` or `105SF`.

### Deprecated: `104db` and `105db`
`104db` and `105db` (single-table multi-entity with `Record_Type_Parent` at column 0 and sparse null-padding) are **deprecated** and isolated in `legacy_104db_core` / `legacy_104db_validator` strictly for reading and migrating legacy files to `105SF`. Do not create new `104db` or `105db` files.

### Nested `104` (104-Only)
A `string` cell in a `104` document may embed a serialized `104` JSON string (max depth `16`, uniform schema per column, `E130-E139`). Not used in `105` or `105SF`.

---

## 6. Cheat Sheets

### 6.1 Format Matrix

| Feature | `104` | `104a` | `104SF` | `105` | `105a` | `105SF` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Entities (`Records_Type`) | 1 | 1 | 2+ | 1 | 1 | 2+ |
| Top-level data keys | `Fields`/`Values` | `Fields`/`Values` | `Fields_<E>`/`Values_<E>` | `Fields`/`Values` | `Fields`/`Values` | `Fields_<E>`/`Values_<E>` |
| Custom headers | No | Yes | No | No | Yes | No |
| `array` / `object` types | Yes | No | Yes | Yes | No | Yes |
| `field_uuid` per field | No | No | Forbidden | Yes | Yes | Yes (doc-wide unique) |
| `record_uuid` per row | No | No | No | `row[0]` | `row[0]` | `row[0]` (doc-wide unique) |
| Row length | `len(Fields)` | `len(Fields)` | `len(Fields_<E>)` | `len(Fields)+1` | `len(Fields)+1` | `len(Fields_<E>)+1` |
| Declarative FKs + cascades | No | No | Forbidden | MFDB only | No | Yes (built-in) |
| Valid MFDB manifest | No | Yes | No | No | No | No |
| Valid MFDB entity | Yes | No | No | Yes | No | No |

### 6.2 Canonical Error Codes

| Code | Constant | Meaning |
| :-: | :--- | :--- |
| 1-7 | `E_INVALID_JSON` .. `E_INVALID_VALUES` | Syntax, missing key, bad `Format`/`Format_Creator`/`Format_Version`, bad `Records_Type`/`Fields`/`Values` |
| 8 | `E_TYPE_MISMATCH` | Cell value does not match declared field type (e.g. `bool` in `integer`/`number`) |
| 9 | `E_RECORD_LENGTH_MISMATCH` | Row length != expected width (`len(Fields)` or `len(Fields)+1`) |
| 10 | `E_RESERVED_KEY_COLLISION` | Persisted `_`-prefixed key, `_`-prefixed field name, or explicit `record_uuid` field |
| 11 | `E_INVALID_RECORD_TYPE_PARENT` | Legacy `104db`/`105db` discriminator rule violation |
| 30-38 | `E_MFDB_*` | MFDB manifest/entity structure, path confinement (`33`), name match (`34`), duplicates (`35`), `Parent_Hierarchy` (`36`/`37`), bidirectional link (`38`) |
| 39 | `E_MFDB_FK_UNRESOLVED` | Dangling FK value (target `record_uuid` does not exist) |
| 43-47 | `E_MFDB_FK_*` | Unknown FK target (`43`), restrict violation (`44`), cascade cycle (`45`), entity referenced (`46`), invalid `fk_on_delete` or non-string FK (`47`) |
| 80-85 | `E_FIELD_INTEGRITY_MISMATCH` .. `E_DUPLICATE_FIELD_UUID` | 105-series UUID integrity, format unsupported (`81`), record not found / bad `record_uuid` (`82`), upgrade failed (`83`), duplicate field name (`84`) / `field_uuid` (`85`) |
| 86 | `E_SF_ENTITY_KEY_MISMATCH` | SF top-level keys violate exact `4 + 2N` contract |
| 87 | `E_SF_INVALID_ENTITY_NAME` | Invalid or duplicate SF entity name in `Records_Type` |
| 88 | `E_SF_DUPLICATE_RECORD_UUID` | Duplicate document-wide `record_uuid` across SF entities |
| 89 | `E_SF_DEPRECATED_DB_REDIRECT` | Legacy `104db`/`105db` routed to isolated legacy module |
| 130-139 | `E_NESTING_*` | Nested `104` depth/schema errors |

### 6.3 Essential APIs (Python Reference, Mirrored in JS / TS / SH)

| Task | Function |
| :--- | :--- |
| Validate any BEJSON (`104`/`105`/`SF`) | `validate_bejson(doc_or_path, is_file=...)` |
| Validate SF directly | `validate_sf_document(doc, persisted=..., strict_fk=True)` / `validate_sf_file(path)` |
| Create / load / save SF | `sf_core_create_document`, `sf_core_load_file`, `sf_core_atomic_write` |
| SF CRUD + cascades | `sf_core_add_record`, `sf_core_get_records`, `sf_core_get_by_uuid`, `sf_core_update_record`, `sf_core_delete_record` |
| Upgrade to `105` / `105SF` | `bejson_core_upgrade_to_105`, `bejson_core_upgrade_to_105sf` |
| Single-entity `105` CRUD | `bejson_core_define_field`, `bejson_core_add_record_105`, `bejson_core_write_cell`, `bejson_core_delete_record` |
| MFDB `1.40` CRUD + validate | `mfdb_core_create_database`, `mfdb_core_enable_ref_integrity`, `mfdb_core_add/update/delete_entity_record_105`, `validate_mfdb_database` |

### 6.4 Naming Conventions
- Entity names: `PascalCase` (`SensorReading`, `Department`).
- Field names: `snake_case` (`reading_c`, `created_at`, `dept_uuid_fk`).
- Custom headers (`104a`/`105a`): `PascalCase` (`Server_ID`, `Schema_Version`).
- UUIDs: Always generated with standard cryptographic UUIDv4 (`uuid.uuid4()` / `crypto.randomUUID()` / `/proc/sys/kernel/random/uuid`).
- Timestamps: ISO-8601 UTC strings (`2026-12-06T12:00:00Z`).
