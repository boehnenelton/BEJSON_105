# BEJSON 105 + SF + MFDB 1.40 Official Crash Course

**Edition:** 25 (105-V5) | **Formats:** `105` · `105a` · `105SF` · `Nested 105` | **MFDB:** `1.40` | **Chunking:** `Chunked-105a` · `mfdb140`
**Format Creator:** Elton Boehnen · [boehnenelton2024.pages.dev](https://boehnenelton2024.pages.dev)
**Date:** 2026-12-09

Authoritative format rulebook for the BEJSON 105 Integrity Era. Zero legacy `104`, `104a`, `104db`, `105db`, `104SF`, or `MFDB-132` formats.

## 1. Universal Rules (All 105 Formats)

BEJSON is a positional tabular JSON format. Schema columns live in `Fields`; row data lives in `Values` in identical order.

### Mandatory Top-Level Envelope
- `Format`: Must equal `"BEJSON"` (`E3`).
- `Format_Version`: Must be `"105"`, `"105a"`, or `"105SF"` (`E4`).
- `Format_Creator`: Must equal `"Elton Boehnen"` (`E16`).
- `Records_Type`: Non-empty array of unique entity names matching `^[A-Za-z][A-Za-z0-9_]*$` (`E5`, `E87`).
- Persisted `_`-prefixed top-level keys (such as `_bejson_field_map`) are **forbidden on disk** (`E10`, `E86`).

### Six Data Types

| Type | Valid JSON Values | Restrictions |
| :--- | :--- | :--- |
| `string` | `"text"`, `null` | UUIDv4 strings and ISO-8601 UTC timestamps (`YYYY-MM-DDTHH:MM:SSZ`). |
| `integer` | `42`, `-7`, `null` | Booleans (`true`/`false`) and floats (`1.5`) are rejected (`E8`). |
| `number` | `42`, `3.14`, `null` | Booleans (`true`/`false`), `NaN`, and `Infinity` are rejected (`E8`). |
| `boolean` | `true`, `false`, `null` | Strict JSON boolean only (`E8`). |
| `array` | `[...]`, `null` | Allowed in `105` and `105SF`. **Forbidden in `105a`** (`E6`, `E8`). |
| `object` | `{...}`, `null` | Allowed in `105` and `105SF`. **Forbidden in `105a`** (`E6`, `E8`). |

### Identity & Row Offset Law
- Every field definition object **must** declare `"name"`, `"type"`, and a valid UUIDv4 `"field_uuid"` (`E6`, `E80`).
- Field names must be non-empty, unique per entity (`E84`), never start with `_`, and never equal `"record_uuid"` (`E10`).
- `field_uuid` values must be unique within the entity (and document-wide in `105SF`) (`E85`).
- Every row in `Values` **must** carry a valid, unique UUIDv4 `record_uuid` at `row[0]`. `record_uuid` is **never** declared in `Fields`.
- Row width is strictly `len(Fields) + 1` (`E9`). `Fields[i]` maps to `row[i + 1]`.
- `null` is valid in any data cell (`row[1..]`). `row[0]` (`record_uuid`) can never be `null` (`E82`).
- Schema evolution: append new fields at the end of `Fields` and pad existing rows with `null`. Never reorder, retype, or drop columns in place on live data.

## 2. Single-Entity Formats (`105` & `105a`)

### BEJSON `105` (Single-Entity Data)
- `Records_Type`: Exactly 1 entity name (`E5`).
- Top-level keys: `Format`, `Format_Version` (`"105"`), `Format_Creator`, `Records_Type`, `Fields`, `Values`, plus optional `Parent_Hierarchy` (MFDB entity files only). Custom headers are **forbidden**.
- Allowed field types: All 6 (`string`, `integer`, `number`, `boolean`, `array`, `object`).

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

### BEJSON `105a` (Config, Metadata, Manifests & Chunks)
- `Records_Type`: Exactly 1 entity name (`E5`).
- Custom `PascalCase` top-level headers: **Allowed**.
- Allowed field types: **Primitives only** (`string`, `integer`, `number`, `boolean`). `array` and `object` are **forbidden** (`E6`, `E8`).

```json
{
  "Format": "BEJSON",
  "Format_Version": "105a",
  "Format_Creator": "Elton Boehnen",
  "Schema_Name": "AppConfig",
  "Schema_Version": "1.0.0",
  "Records_Type": ["Setting"],
  "Fields": [
    {"name": "key",     "type": "string",  "field_uuid": "b1b2c3d4-0001-4000-8000-000000000001"},
    {"name": "value",   "type": "string",  "field_uuid": "b1b2c3d4-0002-4000-8000-000000000002"},
    {"name": "enabled", "type": "boolean", "field_uuid": "b1b2c3d4-0003-4000-8000-000000000003"}
  ],
  "Values": [
    ["c1c2c3d4-0001-4000-8000-000000000001", "mode", "production", true]
  ]
}
```

## 3. Single-File Multi-Entity (`105SF`)

`105SF` is the sole single-file multi-entity format (replaces deprecated `104db`/`105db`). Uses a flat-suffix topology (`Fields_<E>` / `Values_<E>`) with zero null-padding and no `Record_Type_Parent` column.

### `4 + 2N` Top-Level Key Law
A `105SF` document with `N` entities in `Records_Type` (`N >= 2`, `E5`) must have **exact** top-level keys on disk:
1. `Format`: `"BEJSON"`
2. `Format_Version`: `"105SF"`
3. `Format_Creator`: `"Elton Boehnen"`
4. `Records_Type`: Array of `N >= 2` unique valid entity names (`E87`)
5. For every `<E>` in `Records_Type`: `Fields_<E>` (non-empty array) and `Values_<E>` (2D array)

Total persisted top-level keys **must** equal `4 + 2N`. Bare `Fields`/`Values`, custom headers, orphaned pairs, or `_`-prefixed keys are rejected (`E86`).

### `105SF` Identity & Foreign Key Rules
- Allowed field types: All 6.
- `field_uuid`: Required UUIDv4, unique **document-wide** across all `Fields_<E>` (`E80`, `E85`).
- `record_uuid`: Required UUIDv4 at `row[0]`, unique **document-wide** across all `Values_<E>` (`E82`, `E88`).
- Cross-entity Foreign Keys:
  1. `"type"` must be `"string"` (`E47`).
  2. `"fk_target_entity"` must name an entity in `Records_Type` (`E43`; self-reference allowed).
  3. `"fk_on_delete"` is mandatory whenever `"fk_target_entity"` is present, and forbidden without it (`E47`). Valid values: `"restrict"`, `"cascade"`, `"null"`.
  4. Any non-null FK cell must match an existing `record_uuid` in `Values_<fk_target_entity>` (`E39`).
  5. Delete semantics (atomic): `"restrict"` aborts (`E44`); `"cascade"` deletes dependents recursively and aborts on cycles (`E45`); `"null"` sets referencing child FK cells to `null`.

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

## 4. Nested `105`

A `string` cell inside a `105` document may store a JSON-serialized `105` document.
- Outer and inner documents must both be `Format_Version: "105"` (`E136`).
- Maximum nesting depth: `16` (`E132`).
- Every non-null nested cell in the same column must share an identical schema (`E134`).
- Circular document references are forbidden (`E135`).

## 5. MFDB `1.40` (Multi-File Database)

```text
mydb/
  105a.mfdb.bejson        <- Root manifest (strictly 105a)
  data/
    department.bejson     <- Entity file (strictly 105)
    employee.bejson       <- Entity file (strictly 105)
```

### Manifest Rules (`105a.mfdb.bejson`)
- Filename: `105a.mfdb.bejson` at the database root.
- `Format_Version`: `"105a"` (`E30`).
- `Records_Type`: `["mfdb"]` (`E32`).
- `MFDB_Version`: `"1.40"`.
- Optional headers: `DB_Name`, `Schema_Version`, `Network_Role` (`"Master"` | `"Slave"` | `"Standalone"`, `E30`), `Ref_Integrity` (`"true"` | `"false"`, string).
- Required fields: `entity_name` (`string`) and `file_path` (`string`, unique, non-null, relative, confined inside DB root; absolute paths and `..` escapes rejected with `E33`). Optional: `record_count` (`integer`), `description` (`string`).
- Standard `105a` UUID rules apply: every manifest field has `field_uuid`, every row has `record_uuid` at `row[0]`.

```json
{
  "Format": "BEJSON",
  "Format_Version": "105a",
  "Format_Creator": "Elton Boehnen",
  "MFDB_Version": "1.40",
  "DB_Name": "OrgDB",
  "Schema_Version": "1.0.0",
  "Network_Role": "Master",
  "Ref_Integrity": "true",
  "Records_Type": ["mfdb"],
  "Fields": [
    {"name": "entity_name",  "type": "string",  "field_uuid": "33333333-0001-4000-8000-000000000001"},
    {"name": "file_path",    "type": "string",  "field_uuid": "33333333-0002-4000-8000-000000000002"},
    {"name": "record_count", "type": "integer", "field_uuid": "33333333-0003-4000-8000-000000000003"}
  ],
  "Values": [
    ["dddddddd-0001-4000-8000-000000000001", "Department", "data/department.bejson", 1],
    ["dddddddd-0002-4000-8000-000000000002", "Employee",   "data/employee.bejson",   1]
  ]
}
```

### Entity File Rules
- `Format_Version`: Strictly `"105"` (`105a` and `105SF` are forbidden as MFDB entity files, `E31`).
- `Parent_Hierarchy`: Required relative path from the entity file's directory back to `105a.mfdb.bejson` (e.g., `"../105a.mfdb.bejson"`), confined inside DB root (`E36`, `E37`).
- `Records_Type`: Exactly 1 string matching manifest `entity_name` (case-sensitive, `E34`).
- Bidirectional link: Manifest must list the entity file AND the entity's `Parent_Hierarchy` must resolve to that exact manifest (`E38`).
- Referential Integrity (`Ref_Integrity == "true"`): Declared on `105` entity fields via `fk_target_entity` and `fk_on_delete` (`"restrict"` | `"cascade"` | `"null"`). Enforces `E39`, `E43`–`E47`.

```json
{
  "Format": "BEJSON",
  "Format_Version": "105",
  "Format_Creator": "Elton Boehnen",
  "Parent_Hierarchy": "../105a.mfdb.bejson",
  "Records_Type": ["Employee"],
  "Fields": [
    {"name": "emp_name", "type": "string", "field_uuid": "44444444-0001-4000-8000-000000000001"},
    {
      "name": "dept_uuid_fk",
      "type": "string",
      "field_uuid": "44444444-0002-4000-8000-000000000002",
      "fk_target_entity": "Department",
      "fk_on_delete": "restrict"
    }
  ],
  "Values": [
    ["eeeeeeee-0001-4000-8000-000000000001", "Alice Vance", "aaaaaaaa-0001-4000-8000-000000000001"]
  ]
}
```

## 6. Chunking Containers (`Chunked-105a` & `mfdb140`)

Both containers are `105a` files sharing the exact 8 `field_uuid`-stamped columns plus `row[0]` `record_uuid`:

| Col | Field Name | Type | Rule |
| :-: | :--- | :--- | :--- |
| 0 | *(implicit `record_uuid`)* | UUIDv4 | Row identity (not declared in `Fields`). |
| 1 | `File_Name` | `string` | Basename of the packed file. |
| 2 | `File_Extension` | `string` | Dot-prefixed extension (e.g. `".bejson"`, `".py"`). |
| 3 | `File_Content` | `string` | UTF-8 text (`Is_Binary: false`) or Base64 string (`Is_Binary: true`). |
| 4 | `File_Version` | `string` | File version string. |
| 5 | `File_Hash` | `string` | Lowercase SHA-256 hex digest of raw file bytes. |
| 6 | `Relative_Path` | `string` | POSIX relative path from root (no leading `/`, no `..`). |
| 7 | `Is_Binary` | `boolean` | `true` if `File_Content` is Base64-encoded. |
| 8 | `Is_Mounted` | `boolean` | `true` while extracted to a mount path. |

### Header Differences

| Header | `Chunked-105a` (General Files) | `mfdb140` (Official MFDB 1.40 Archive) |
| :--- | :--- | :--- |
| `Format_Version` | `"105a"` | `"105a"` |
| `Schema_Name` | `"Chunked-105a"` | `"mfdb140"` |
| `Schema_Version` | `"1.0.5"` | `"1.40"` |
| `Records_Type` | `["105_Chunk"]` | `["mfdb140"]` |
| `MFDB_Version` | — | `"1.40"` |
| `Package_Format` | — | `"MFDB-Chunked-105a"` |
| `DB_Name` | — | Database name string |
| `Chunk_Date` | ISO-8601 UTC string | ISO-8601 UTC string |
| `Session_Is_Mounted` | `boolean` | `boolean` |
| `Mount_Path` | `string` | `string` |
| `Package_Version` | `string` | `string` |
| File Extension / Lock | `.105a.bejson` | `.mfdb140.bejson` / `.mfdb140_lock` |

- `mfdb140` archive invariant: must contain `105a.mfdb.bejson` at root and every entity file it declares; invalid archives fail with `E42`.

```json
{
  "Format": "BEJSON",
  "Format_Version": "105a",
  "Format_Creator": "Elton Boehnen",
  "Schema_Name": "mfdb140",
  "Schema_Version": "1.40",
  "MFDB_Version": "1.40",
  "Package_Format": "MFDB-Chunked-105a",
  "DB_Name": "OrgDB",
  "Chunk_Date": "2026-12-09T12:00:00Z",
  "Session_Is_Mounted": false,
  "Mount_Path": "",
  "Package_Version": "1",
  "Records_Type": ["mfdb140"],
  "Fields": [
    {"name": "File_Name",      "type": "string",  "field_uuid": "55555555-0001-4000-8000-000000000001"},
    {"name": "File_Extension", "type": "string",  "field_uuid": "55555555-0002-4000-8000-000000000002"},
    {"name": "File_Content",   "type": "string",  "field_uuid": "55555555-0003-4000-8000-000000000003"},
    {"name": "File_Version",   "type": "string",  "field_uuid": "55555555-0004-4000-8000-000000000004"},
    {"name": "File_Hash",      "type": "string",  "field_uuid": "55555555-0005-4000-8000-000000000005"},
    {"name": "Relative_Path",  "type": "string",  "field_uuid": "55555555-0006-4000-8000-000000000006"},
    {"name": "Is_Binary",      "type": "boolean", "field_uuid": "55555555-0007-4000-8000-000000000007"},
    {"name": "Is_Mounted",     "type": "boolean", "field_uuid": "55555555-0008-4000-8000-000000000008"}
  ],
  "Values": [
    ["ffffffff-0001-4000-8000-000000000001", "105a.mfdb.bejson", ".bejson", "{...}", "1.40", "e3b0c442...", "105a.mfdb.bejson", false, false]
  ]
}
```

## 7. Format Matrix & Error Codes

### Format Matrix

| Rule | `105` | `105a` | `105SF` | `105a.mfdb.bejson` | `Chunked-105a` / `mfdb140` |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Entities (`Records_Type`) | 1 | 1 | 2+ | 1 (`["mfdb"]`) | 1 (`["105_Chunk"]` / `["mfdb140"]`) |
| Data keys | `Fields`/`Values` | `Fields`/`Values` | `Fields_<E>`/`Values_<E>` | `Fields`/`Values` | `Fields`/`Values` |
| Custom headers | No (`Parent_Hierarchy` only) | Yes | No (`4 + 2N` exact) | Yes | Yes |
| `array` / `object` | Yes | No | Yes | No | No |
| `field_uuid` | Required | Required | Required (doc-wide unique) | Required | Required |
| `record_uuid` (`row[0]`) | Required | Required | Required (doc-wide unique) | Required | Required |
| Row length | `len(Fields)+1` | `len(Fields)+1` | `len(Fields_<E>)+1` | `len(Fields)+1` | `9` (`8+1`) |
| Declarative FKs | MFDB entities | No | Built-in | No | No |

### Canonical Error Codes

| Code | Constant | Meaning |
| :-: | :--- | :--- |
| 1–7 | `E_INVALID_JSON` .. `E_INVALID_VALUES` | Syntax, missing mandatory key, invalid `Format`/`Format_Version`/`Records_Type`/`Fields`/`Values` |
| 8 | `E_TYPE_MISMATCH` | Cell value violates declared field type (e.g., boolean in `integer`/`number`, `array`/`object` in `105a`) |
| 9 | `E_RECORD_LENGTH_MISMATCH` | Row length != `len(Fields) + 1` |
| 10 | `E_RESERVED_KEY_COLLISION` | Persisted `_`-prefixed key, `_`-prefixed field name, or explicit `record_uuid` field |
| 12–16 | `E_NULL_VIOLATION` .. `E_INVALID_FORMAT_CREATOR` | Null violation (`12`), file/permission/write I/O (`13`–`15`), invalid `Format_Creator` (`16`) |
| 17–29 | `E_CORE_*` | Parse/serialize (`17`–`19`), invalid version/op (`20`–`21`), bounds/field/type/IO/crypto (`22`–`29`) |
| 30–38 | `E_MFDB_*` | Manifest/entity contract (`30`–`32`), path confinement (`33`), name mismatch (`34`), duplicate (`35`), `Parent_Hierarchy` (`36`–`37`), bidirectional link (`38`) |
| 39 | `E_MFDB_FK_UNRESOLVED` | Non-null FK cell does not match any target `record_uuid` |
| 40–42 | `E_MFDB_MISSING_REQUIRED_FIELD` .. `E_MFDB_INVALID_ARCHIVE` | Missing/null required manifest field (`40`–`41`), invalid `mfdb140` archive (`42`) |
| 43–47 | `E_MFDB_FK_*` | Unknown FK target (`43`), restrict violation (`44`), cascade cycle (`45`), referenced entity drop (`46`), invalid `fk_on_delete` or non-string FK (`47`) |
| 50–72 | `E_MFDB_CORE_*` | MFDB runtime/lock/join/sync/archive/mount errors |
| 80–85 | `E_FIELD_INTEGRITY_MISMATCH` .. `E_DUPLICATE_FIELD_UUID` | Bad `field_uuid` (`80`), unsupported format (`81`), bad/missing `record_uuid` (`82`), duplicate field name (`84`) / `field_uuid` (`85`) |
| 86–88 | `E_SF_*` | `4 + 2N` key mismatch (`86`), invalid/duplicate entity name (`87`), duplicate document-wide `record_uuid` (`88`) |
| 130–139 | `E_NESTING_*` | Nested `105` bounds (`130`–`131`), depth > 16 (`132`), cache miss (`133`), schema mismatch (`134`), cycle (`135`), inner validation (`136`), field map (`137`), path (`138`–`139`) |

### Naming Conventions
- Entities & custom headers (`105a`): `PascalCase` (`SensorReading`, `Schema_Version`).
- Data fields: `snake_case` (`reading_c`, `dept_uuid_fk`).
- UUIDs: Standard cryptographic UUIDv4 (`xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx`).
- Timestamps: ISO-8601 UTC (`2026-12-09T12:00:00Z`).
