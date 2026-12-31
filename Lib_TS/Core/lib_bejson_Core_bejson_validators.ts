// @bejson:mod id=bejson_validators deps=bejson_errors,bejson_types,bejson_validator
/**
 * Library:        lib_bejson_Core_bejson_validators.ts
 * Family:         Core
 * Description:    Structural integrity checker for positional values and mandatory keys.
 * Version:        2.3.0
 * Date:           2026-10-27
 * Author:         Elton Boehnen
 * Contact:        boehnenelton2024@gmail.com | boehnenelton2024.pages.dev | github.com/boehnenelton
 * Format_Creator: Elton Boehnen
 * RELATIONAL_ID:  3c591695-d28c-4b3d-a5de-0cee36249d47
 * Release_Version: 350
 *
 * Changelog:
 *   2.3.0 - 105<->104 parity (port of Python validator 3.4.0): 105-series now
 *           enforces everything its 104 base enforces -- row length
 *           (len(Fields)+1), value types (offset-aware, 105 included),
 *           Records_Type count (105/105a exactly 1, 105 2+), 105a
 *           primitives-only, 105 Record_Type_Parent rules (first field,
 *           per-field owner, discriminator at column 0), and the custom-header
 *           rules (105/105 forbid, 105a allows). New exports
 *           check105Values(), check105UuidFormat() (advisory warnings only),
 *           valueTypeProblem(), rowColumn(). check105StrictIntegrity() now
 *           includes check105Values(). 104-series behaviour unchanged.
 *   2.2.0 - REMOVED check105SchemaConstraints() and its wrapper/call site in
 *           validateDocument(), plus the now-unused E105/BEJSONValue imports,
 *           per Be25. check105StrictIntegrity() is untouched.
 *   2.1.0 - Phase 2.7 TS parity: validVersions widened to 105/105a/105;
 *           check105StrictIntegrity() and check105SchemaConstraints()
 *           added and wired into validateDocument() as a guarded branch
 *           replacing _checkValues() for 105-series (same reason as the
 *           Python port: the raw positional length/type check has no
 *           concept of the reserved record_uuid column). 104-series call
 *           sequence is untouched.
 * Module Purpose: Structural integrity checker for positional values and mandatory keys.
 * Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
 */

import {
  BEJSONDocument,
  BEJSONField,
  BEJSONFieldType,
  BEJSONPrimitiveType,
  ValidationResult,
  ValidationError,
  ValidationWarning,
  BEJSONValidationError,
  BEJSON_VALIDATION_CODES as E,
} from "./lib_bejson_Core_bejson_types";
import * as fs from "fs";
import {
  E_DUPLICATE_FIELD_NAME,
  E_DUPLICATE_FIELD_UUID,
  E_FIELD_INTEGRITY_MISMATCH,
  E_INVALID_FIELDS,
  E_INVALID_FORMAT,
  E_INVALID_FORMAT_CREATOR,
  E_INVALID_JSON,
  E_INVALID_RECORDS_TYPE,
  E_INVALID_VALUES,
  E_INVALID_VERSION,
  E_MFDB_FK_INVALID_ON_DELETE,
  E_MFDB_FK_TARGET_ENTITY_UNKNOWN,
  E_MFDB_FK_UNRESOLVED,
  E_RECORD_LENGTH_MISMATCH,
  E_RECORD_NOT_FOUND,
  E_RESERVED_KEY_COLLISION,
  E_SF_DUPLICATE_RECORD_UUID,
  E_SF_ENTITY_KEY_MISMATCH,
  E_SF_INVALID_ENTITY_NAME,
  E_TYPE_MISMATCH,
} from "./lib_bejson_Core_bejson_errors";


const FIELD_MAP_KEY = "_bejson_field_map";
const IN_MEMORY_ONLY_KEYS: ReadonlySet<string> = new Set(["_nestingFieldMap"]);

function _checkFieldMapCache(d: Record<string, unknown>, r: ValidationResult): void {
  if (!(FIELD_MAP_KEY in d)) return;
  const cached = d[FIELD_MAP_KEY];
  const fields = Array.isArray(d.Fields) ? (d.Fields as Array<{ name?: unknown }>) : [];
  const ok = cached !== null && typeof cached === "object" && !Array.isArray(cached)
    && Object.keys(cached as object).length === fields.length
    && fields.every((f, i) => !!f && (cached as Record<string, unknown>)[String(f.name)] === i);
  if (!ok) {
    _err(r, E.RESERVED_KEY_COLLISION, "In-memory \"" + FIELD_MAP_KEY + "\" does not match Fields (stale or forged).", FIELD_MAP_KEY);
  }
}

function _checkReservedKeys(d: Record<string, unknown>, r: ValidationResult): void {
  for (const key of Object.keys(d)) {
    if (key.startsWith("_") && key !== FIELD_MAP_KEY && !IN_MEMORY_ONLY_KEYS.has(key)) {
      _err(r, E.RESERVED_KEY_COLLISION, "Key \"" + key + "\" uses the reserved \"_\" prefix.", key);
    }
  }
}

// ---------------------------------------------------------------------------
// Public API
// ---------------------------------------------------------------------------

export function validateDocument(doc: unknown): ValidationResult {
  const result = _makeResult();

  // Step 1: structural sanity before touching any BEJSON fields
  if (doc === null || doc === undefined || typeof doc !== "object" || Array.isArray(doc)) {
    _err(result, E.INVALID_FORMAT_VALUE, "Document root must be a non-null object.");
    return result;
  }

  const d = doc as Record<string, unknown>;

  if (d.Format_Version === "105SF") {
    const sfRes = validateSFDocument(d, { persisted: false, strict_fk: true });
    for (const err of sfRes.errors) {
      _err(result, err.code as unknown as typeof E.INVALID_VALUES, err.message);
    }
    return result;
  }

  _checkFieldMapCache(d, result);
  _checkReservedKeys(d, result);

  // Step 2: mandatory keys
  _checkMandatoryKeys(d, result);
  if (!result.valid) return result; // can't proceed without the six keys

  const bej = doc as BEJSONDocument;

  // Step 3: top-level value checks (Format, Format_Creator, Format_Version)
  _checkTopLevel(bej, result);
  if (!result.valid) return result;

  // Step 4: Fields array
  _checkFields(bej, result);
  if (!result.valid) return result;

  // Step 5: Values array. 105-series has a reserved record_uuid (+
  // discriminator for 105) column that _checkValues's raw positional
  // length/type check does not account for -- skip it for 105-series and
  // run the dedicated 105 checks instead (mirrors the Python validator's
  // exact same guard, added for the exact same reason).
  const is105Series = bej.Format_Version === "105" || bej.Format_Version === "105a";
  if (!is105Series) {
    _checkValues(bej, result);
  } else {
    for (const e of _check105StrictIntegrity(bej)) _err(result, e.code, e.message);
    for (const w of check105UuidFormat(bej)) _warn(result, E.INVALID_VALUES, w);
    _check105Specific(bej, result);
  }

  // Step 6: version-specific rules. Unchanged for 104-series; 105-series
  // never reaches any of these three (each one gates on the literal
  // "105"/"105a"/"105SF" string), same bypass behavior as Python.
  switch (bej.Format_Version) {
    case "104":
    case "105":
      _check104Specific(bej, result);
      break;
    case "104a":
    case "105a":
      _check105aSpecific(bej, result);
      break;
    case "105SF":
      _check105SFSpecific(bej, result);
      break;
  }

  return result;
}

export function validate104(doc: unknown): ValidationResult {
  const result = validateDocument(doc);
  if (result.valid) {
    const bej = doc as BEJSONDocument;
    if (bej.Format_Version !== "105") {
      _err(result, E.INVALID_FORMAT_VERSION, "Expected Format_Version \"105\", got \"" + bej.Format_Version + "\".");
    }
  }
  return result;
}

export function validate105a(doc: unknown): ValidationResult {
  const result = validateDocument(doc);
  if (result.valid) {
    const bej = doc as BEJSONDocument;
    if (bej.Format_Version !== "105a") {
      _err(result, E.INVALID_FORMAT_VERSION, "Expected Format_Version \"105a\", got \"" + bej.Format_Version + "\".");
    }
  }
  return result;
}

export function validate105SF(doc: unknown): ValidationResult {
  const result = validateDocument(doc);
  if (result.valid) {
    const bej = doc as BEJSONDocument;
    if (bej.Format_Version !== "105SF") {
      _err(result, E.INVALID_FORMAT_VERSION, "Expected Format_Version \"105SF\", got \"" + bej.Format_Version + "\".");
    }
  }
  return result;
}

export function assertValid(doc: unknown): void {
  const result = validateDocument(doc);
  if (!result.valid && result.errors.length > 0) {
    const e = result.errors[0];
    throw new BEJSONValidationError(e.code, e.message);
  }
}

export function isValid(doc: unknown): boolean {
  return validateDocument(doc).valid;
}

// ---------------------------------------------------------------------------
// Step 2 — mandatory keys
// ---------------------------------------------------------------------------

const MANDATORY_KEYS = ["Format", "Format_Version", "Format_Creator", "Records_Type", "Fields", "Values"] as const;

function _checkMandatoryKeys(d: Record<string, unknown>, r: ValidationResult): void {
  for (const key of MANDATORY_KEYS) {
    if (!(key in d) || d[key] === undefined) {
      _err(r, E.MISSING_MANDATORY_KEY, "Missing mandatory key: " + key, key);
    }
  }
}

// ---------------------------------------------------------------------------
// Step 3 — top-level value constraints
// ---------------------------------------------------------------------------

const ENTITY_NAME_RE = /^[A-Za-z][A-Za-z0-9_]*$/;

function _checkTopLevel(doc: BEJSONDocument, r: ValidationResult): void {
  if (doc.Format !== "BEJSON") {
    _err(r, E.INVALID_FORMAT_VALUE, "Format must be \"BEJSON\", got \"" + doc.Format + "\".", "Format");
  }

  const validVersions = ["104", "104a", "105", "105a", "105SF"];
  if (!validVersions.includes(doc.Format_Version as string)) {
    _err(r, E.INVALID_FORMAT_VERSION, "Format_Version must be one of " + JSON.stringify(validVersions) + ", got \"" + doc.Format_Version + "\".", "Format_Version");
  }

  if (doc.Format_Creator !== "Elton Boehnen") {
    _err(r, E.INVALID_FORMAT_CREATOR, "Format_Creator must be \"Elton Boehnen\", got \"" + doc.Format_Creator + "\".", "Format_Creator");
  }

  if (!Array.isArray(doc.Records_Type) || doc.Records_Type.length === 0) {
    _err(r, E.INVALID_RECORDS_TYPE, "Records_Type must be a non-empty array.", "Records_Type");
  } else {
    for (const rt of doc.Records_Type) {
      if (typeof rt !== "string" || rt.trim() === "" || (!ENTITY_NAME_RE.test(rt) && !(doc.Format_Version === "105a" && doc.Schema_Name === "Chunked-105a" && rt === "105_Chunk"))) {
        _err(r, E.INVALID_RECORDS_TYPE, "All Records_Type entries must match ^[A-Za-z][A-Za-z0-9_]*$.", "Records_Type");
        break;
      }
    }
  }
}

// ---------------------------------------------------------------------------
// Step 4 — Fields array
// ---------------------------------------------------------------------------

const VALID_TYPES: BEJSONFieldType[] = ["string", "integer", "number", "boolean", "array", "object"];

function _checkFields(doc: BEJSONDocument, r: ValidationResult): void {
  if (!Array.isArray(doc.Fields) || doc.Fields.length === 0) {
    _err(r, E.INVALID_FIELDS, "Fields must be a non-empty array.", "Fields");
    return;
  }

  const seen = new Set<string>();
  for (let i = 0; i < doc.Fields.length; i++) {
    const field = doc.Fields[i] as BEJSONField;

    if (!field || typeof field !== "object") {
      _err(r, E.INVALID_FIELDS, "Fields[" + i + "] must be an object.", "Fields");
      continue;
    }
    if (typeof field.name !== "string" || field.name.trim() === "") {
      _err(r, E.INVALID_FIELDS, "Fields[" + i + "].name must be a non-empty string.", "Fields");
    } else if (field.name.startsWith("_") || field.name === "record_uuid") {
      _err(r, E.INVALID_FIELDS, "Reserved field name collision: \"" + field.name + "\".", field.name);
    }
    if (!VALID_TYPES.includes(field.type as BEJSONFieldType)) {
      _err(r, E.INVALID_FIELDS, "Fields[" + i + "].type is invalid: \"" + field.type + "\".", "Fields");
    }
    if (seen.has(field.name)) {
      _err(r, E.DUPLICATE_FIELD_NAME, "Duplicate field name: \"" + field.name + "\".", field.name);
    } else {
      seen.add(field.name);
    }
  }
}

// ---------------------------------------------------------------------------
// Step 5 — Values array
// ---------------------------------------------------------------------------

function _checkValues(doc: BEJSONDocument, r: ValidationResult): void {
  if (!Array.isArray(doc.Values)) {
    _err(r, E.INVALID_VALUES_STRUCTURE, "Values must be an array.", "Values");
    return;
  }

  const fieldCount = doc.Fields.length;

  for (let i = 0; i < doc.Values.length; i++) {
    const row = doc.Values[i];
    if (!Array.isArray(row)) {
      _err(r, E.INVALID_VALUES_STRUCTURE, "Values[" + i + "] must be an array.", undefined, i);
      continue;
    }
    if (row.length !== fieldCount) {
      _err(r, E.RECORD_LENGTH_MISMATCH,
        "Values[" + i + "] has " + row.length + " elements but Fields has " + fieldCount + ".",
        undefined, i);
      continue;
    }

    // Type-check each cell
    for (let fi = 0; fi < fieldCount; fi++) {
      const field = doc.Fields[fi];
      const val = row[fi];
      if (val === null) continue; // null always valid
      if (!_typeMatches(val, field.type)) {
        _err(r, E.VALUE_TYPE_MISMATCH,
          "Values[" + i + "][" + fi + "] (" + field.name + "): expected " + field.type + ", got " + typeof val + ".",
          field.name, i);
      }
    }
  }
}

// ---------------------------------------------------------------------------
// Format 105 ("Integrity Era") checks -- 105/105a/105 only. Mirrors
// lib_bejson_Core_bejson_validator.py's bejson_validator_check_105_
// strict_integrity() exactly (same logic, numeric error codes instead of Python's string
// codes, matching this file's own ValidationError.code: number contract).
// ---------------------------------------------------------------------------

function _is105Multi(_doc: BEJSONDocument): boolean {
  return false;
}

/**
 * Every field must carry a unique field_uuid; every record row must carry
 * a unique, non-null record_uuid at the format-correct offset; and --
 * Fail-on-Switch -- a document whose header was bumped to 105 without the
 * UUIDs actually being compiled must fail here, not drift silently
 * downstream.
 */
export function check105StrictIntegrity(doc: BEJSONDocument): { code: number; message: string }[] {
  const errors: { code: number; message: string }[] = [];

  const seenFieldUuids = new Set<string>();
  for (const field of doc.Fields) {
    if (typeof field.field_uuid !== "string" || !UUID_V4_RE.test(field.field_uuid)) {
      errors.push({ code: E.INVALID_FIELDS, message: `field ${JSON.stringify(field.name)} missing a valid UUIDv4 field_uuid` });
    } else if (seenFieldUuids.has(field.field_uuid)) {
      errors.push({ code: E.INVALID_FIELDS, message: `duplicate field_uuid ${field.field_uuid}` });
    } else {
      seenFieldUuids.add(field.field_uuid);
    }
  }

  const isMulti = _is105Multi(doc);
  const uuidCol = isMulti ? 1 : 0;
  const expectedLen = doc.Fields.length + 1;
  const seenRecordUuids = new Set<string>();
  (Array.isArray(doc.Values) ? doc.Values : []).forEach((row, i) => {
    if (!Array.isArray(row) || row.length !== expectedLen) {
      const actual = Array.isArray(row) ? String(row.length) : typeof row;
      errors.push({
        code: E.RECORD_LENGTH_MISMATCH,
        message: "[E_RECORD_LENGTH_MISMATCH] Length mismatch at row " + i + ": expected " + expectedLen +
          " cells (record_uuid + " + (expectedLen - 1) + " fields), got " + actual,
      });
      return;
    }
    const ruuid = row[uuidCol];
    if (typeof ruuid !== "string" || !UUID_V4_RE.test(ruuid)) {
      errors.push({ code: E.INVALID_VALUES, message: `row ${i} missing a valid UUIDv4 record_uuid at index ${uuidCol}` });
    } else if (seenRecordUuids.has(ruuid)) {
      errors.push({ code: E.INVALID_VALUES, message: `duplicate record_uuid ${ruuid} at row ${i}` });
    } else {
      seenRecordUuids.add(ruuid);
    }
  });

  if (doc.Fields.length === 0 || !doc.Fields.every((f) => "field_uuid" in f)) {
    errors.push({
      code: E.INVALID_FIELDS,
      message: "Format_Version claims 105-series but Fields were never compiled with field_uuid keys -- run upgradeTo105() first",
    });
  }

  errors.push(...check105Values(doc).filter((e) => e.code !== E.RECORD_LENGTH_MISMATCH));
  return errors;
}

const MAX_SHAPE_ERRORS = 100; // cap row/type findings so a huge broken file cannot flood the result

/** Single source of truth for value typing: null if val conforms to type (null always conforms), else 'expected X'. */
export function valueTypeProblem(val: unknown, type: string): string | null {
  if (val === null || val === undefined) return val === null ? null : "expected " + type + ", got undefined";
  switch (type) {
    case "string": return typeof val === "string" ? null : "expected string";
    case "integer": return typeof val === "number" && Number.isInteger(val) ? null : "expected integer";
    case "number": return typeof val === "number" ? null : (typeof val === "boolean" ? "expected number, got bool" : "expected number");
    case "boolean": return typeof val === "boolean" ? null : "expected boolean";
    case "array": return Array.isArray(val) ? null : "expected array";
    case "object": return typeof val === "object" && !Array.isArray(val) ? null : "expected object";
    default: return null;
  }
}

/** Absolute Values-row column of Fields[fieldIdx]: i (104-series), i+1 (105/105a), 0 for 105 Fields[0] else i+1. */
export function rowColumn(version: string, fieldIdx: number): number {
  return fieldIdx + (version === "105" || version === "105a" ? 1 : 0);
}

/**
 * 105-series mirror of _checkValues(): every row must be exactly len(Fields)+1
 * cells (reserved record_uuid column) and every data cell must match its field
 * type. Reports up to MAX_SHAPE_ERRORS findings (104 stops at the first).
 */
export function check105Values(doc: BEJSONDocument): { code: number; message: string }[] {
  const errors: { code: number; message: string }[] = [];
  if (!Array.isArray(doc.Values)) {
    errors.push({ code: E.INVALID_VALUES_STRUCTURE, message: "Values must be an array." });
    return errors;
  }
  const version = doc.Format_Version as string;
  const expectedLen = doc.Fields.length + 1;
  for (let i = 0; i < doc.Values.length; i++) {
    if (errors.length >= MAX_SHAPE_ERRORS) {
      errors.push({ code: E.RECORD_LENGTH_MISMATCH, message: "[E_RECORD_LENGTH_MISMATCH] further row/type findings suppressed after " + MAX_SHAPE_ERRORS });
      break;
    }
    const row = doc.Values[i] as unknown;
    if (!Array.isArray(row) || row.length !== expectedLen) {
      const actual = Array.isArray(row) ? String(row.length) : typeof row;
      errors.push({
        code: E.RECORD_LENGTH_MISMATCH,
        message: "[E_RECORD_LENGTH_MISMATCH] Length mismatch at row " + i + ": expected " + expectedLen +
          " cells (record_uuid + " + (expectedLen - 1) + " fields), got " + actual,
      });
      continue;
    }
    for (let j = 0; j < doc.Fields.length; j++) {
      const col = rowColumn(version, j);
      const problem = valueTypeProblem(row[col], doc.Fields[j].type);
      if (problem) {
        errors.push({
          code: E.VALUE_TYPE_MISMATCH,
          message: "[E_TYPE_MISMATCH] Type mismatch at row " + i + ", col " + col + " (" + doc.Fields[j].name + "): " + problem,
        });
      }
    }
  }
  return errors;
}

const UUID_V4_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;

/** Advisory only (returned as warnings, never errors): field_uuid / record_uuid that are not canonical lowercase UUIDv4. */
export function check105UuidFormat(doc: BEJSONDocument): string[] {
  const warnings: string[] = [];
  for (const f of doc.Fields) {
    const u = f && (f as BEJSONField).field_uuid;
    if (typeof u === "string" && u && !UUID_V4_RE.test(u)) {
      warnings.push("field_uuid " + JSON.stringify(u) + " on field " + JSON.stringify(f.name) + " is not a UUIDv4");
    }
  }
  const uuidCol = 0;
  (Array.isArray(doc.Values) ? doc.Values : []).forEach((row, i) => {
    if (Array.isArray(row) && row.length > uuidCol) {
      const u = row[uuidCol];
      if (typeof u === "string" && u && !UUID_V4_RE.test(u)) {
        warnings.push("record_uuid " + JSON.stringify(u) + " at row " + i + " is not a UUIDv4");
      }
    }
  });
  return warnings;
}

/** 105-series mirrors of the 104/105a/105SF version rules (Records_Type count, custom headers, 105a primitives, 105 RTP rules). */
function _check105Specific(doc: BEJSONDocument, r: ValidationResult): void {
  const v = doc.Format_Version as string;
  const count = doc.Records_Type.length;
  if (v === "105" || v === "105a") {
    if (count !== 1) _err(r, E.INVALID_RECORDS_TYPE, "BEJSON " + v + " must have exactly 1 record type. Found " + count + ".", "Records_Type");
  } else if (count < 2) {
    _err(r, E.INVALID_RECORDS_TYPE, v + " requires 2+ types", "Records_Type");
  }

  if (v === "105") {
    for (const key of Object.keys(doc)) {
      if (FORBIDDEN_CUSTOM_KEYS_104.has(key as typeof MANDATORY_KEYS[number]) || key === "Parent_Hierarchy" || key.startsWith("_")) continue;
      _err(r, E.FORBIDDEN_CUSTOM_KEY, "Custom key \"" + key + "\" forbidden in " + v, key);
    }
  }

  if (v === "105a") {
    for (const field of doc.Fields) {
      if (field.type === "array" || field.type === "object") {
        _err(r, E.INVALID_FIELDS, "105a forbids complex type: " + field.type, field.name);
      }
    }
  }
}

function _check105StrictIntegrity(doc: BEJSONDocument): { code: number; message: string }[] {
  return check105StrictIntegrity(doc);
}

// ---------------------------------------------------------------------------
// Step 6a — 104-specific rules
// ---------------------------------------------------------------------------

const FORBIDDEN_CUSTOM_KEYS_104 = new Set(MANDATORY_KEYS);

function _check104Specific(doc: BEJSONDocument, r: ValidationResult): void {
  // Single record type
  if (doc.Records_Type.length !== 1) {
    _err(r, E.VERSION_CONSTRAINT, "BEJSON 104 requires exactly one Records_Type entry.", "Records_Type");
  }

  // No custom top-level keys (Parent_Hierarchy is the only exception)
  for (const key of Object.keys(doc)) {
    if (!FORBIDDEN_CUSTOM_KEYS_104.has(key as typeof MANDATORY_KEYS[number]) && key !== "Parent_Hierarchy" && !key.startsWith("_")) {
      _err(r, E.FORBIDDEN_CUSTOM_KEY, "BEJSON 104 forbids custom top-level key: \"" + key + "\".", key);
    }
  }

  // Parent_Hierarchy, if present, must be a string
  if ("Parent_Hierarchy" in doc && typeof doc.Parent_Hierarchy !== "string") {
    _err(r, E.VERSION_CONSTRAINT, "Parent_Hierarchy must be a string when present.", "Parent_Hierarchy");
  }
}

// ---------------------------------------------------------------------------
// Step 6b — 105a-specific rules
// ---------------------------------------------------------------------------

const PRIMITIVE_TYPES: BEJSONPrimitiveType[] = ["string", "integer", "number", "boolean"];
const PASCAL_CASE_RE = /^[A-Z][A-Za-z0-9]*(?:_[A-Z0-9][A-Za-z0-9]*)*$/;

function _check105aSpecific(doc: BEJSONDocument, r: ValidationResult): void {
  // Single record type
  if (doc.Records_Type.length !== 1) {
    _err(r, E.VERSION_CONSTRAINT, "BEJSON 105a requires exactly one Records_Type entry.", "Records_Type");
  }

  // Fields must be primitive-only
  for (let i = 0; i < doc.Fields.length; i++) {
    const field = doc.Fields[i];
    if (!PRIMITIVE_TYPES.includes(field.type as BEJSONPrimitiveType)) {
      _err(r, E.VERSION_CONSTRAINT,
        "BEJSON 105a: Fields[" + i + "].type \"" + field.type + "\" is not a primitive type.", field.name);
    }
  }

  // Custom keys: must be PascalCase, must not collide with mandatory keys
  for (const key of Object.keys(doc)) {
    if (FORBIDDEN_CUSTOM_KEYS_104.has(key as typeof MANDATORY_KEYS[number])) continue;
    if (key.startsWith("_")) continue; // checked by _checkFieldMapCache / _checkReservedKeys
    if (key === "Parent_Hierarchy") {
      // Parent_Hierarchy is not defined for 105a but not strictly forbidden;
      // emit a warning rather than an error since the spec is silent here.
      continue;
    }
    if (!PASCAL_CASE_RE.test(key)) {
      _err(r, E.INVALID_CUSTOM_KEY,
        "BEJSON 105a: custom header \"" + key + "\" must be PascalCase.", key);
    }
  }
}

// ---------------------------------------------------------------------------
// Step 6c — 105SF-specific rules
// ---------------------------------------------------------------------------

function _check105SFSpecific(doc: BEJSONDocument, r: ValidationResult): void {
  // Two or more record types
  if (doc.Records_Type.length < 2) {
    _err(r, E.VERSION_CONSTRAINT, "BEJSON 105SF requires at least two Records_Type entries.", "Records_Type");
  }

  // No custom top-level keys (not even Parent_Hierarchy)
  for (const key of Object.keys(doc)) {
    if (!FORBIDDEN_CUSTOM_KEYS_104.has(key as typeof MANDATORY_KEYS[number]) && !key.startsWith("_")) {
      _err(r, E.FORBIDDEN_CUSTOM_KEY, "BEJSON 105SF forbids custom top-level key: \"" + key + "\".", key);
    }
  }

  // First field must be Record_Type_Parent: string
  if (doc.Fields.length === 0 || doc.Fields[0].name !== "Record_Type_Parent") {
    _err(r, E.MISSING_DISCRIMINATOR, "BEJSON 105SF: first field must be named \"Record_Type_Parent\".", "Fields");
    return; // can't continue safely
  }
  if (doc.Fields[0].type !== "string") {
    _err(r, E.MISSING_DISCRIMINATOR, "BEJSON 105SF: Record_Type_Parent field type must be \"string\".", "Record_Type_Parent");
  }

  // Every field except Record_Type_Parent must have Record_Type_Parent property
  const validEntities = new Set(doc.Records_Type);
  for (let i = 1; i < doc.Fields.length; i++) {
    const field = doc.Fields[i];
    if (!field.Record_Type_Parent) {
      _err(r, E.MISSING_DISCRIMINATOR,
        "BEJSON 105SF: Fields[" + i + "] (\"" + field.name + "\") is missing Record_Type_Parent assignment.", field.name);
    } else if (!validEntities.has(field.Record_Type_Parent)) {
      _err(r, E.VERSION_CONSTRAINT,
        "BEJSON 105SF: Fields[" + i + "].Record_Type_Parent \"" + field.Record_Type_Parent + "\" is not in Records_Type.", field.name);
    }
  }

  // Every record's discriminator must match a declared entity
  if (Array.isArray(doc.Values)) {
    for (let i = 0; i < doc.Values.length; i++) {
      const row = doc.Values[i];
      if (!Array.isArray(row) || row.length === 0) continue;
      const discriminator = row[0];
      if (typeof discriminator !== "string" || !validEntities.has(discriminator)) {
        _err(r, E.VERSION_CONSTRAINT,
          "Values[" + i + "][0] discriminator \"" + discriminator + "\" not in Records_Type.", "Record_Type_Parent", i);
      }
    }
  }
}

// ---------------------------------------------------------------------------
// Type matching helper
// ---------------------------------------------------------------------------

function _typeMatches(val: unknown, type: BEJSONFieldType): boolean {
  if (val === null) return true;
  switch (type) {
    case "string":
      return typeof val === "string";
    case "integer":
      return typeof val === "number" && Number.isInteger(val);
    case "number":
      return typeof val === "number";
    case "boolean":
      return typeof val === "boolean";
    case "array":
      return Array.isArray(val);
    case "object":
      return typeof val === "object" && !Array.isArray(val) && val !== null;
    default:
      return false;
  }
}

// ---------------------------------------------------------------------------
// Result helpers
// ---------------------------------------------------------------------------

function _makeResult(): ValidationResult {
  return { valid: true, errors: [], warnings: [] };
}

function _err(
  r: ValidationResult,
  code: number,
  message: string,
  field?: string,
  recordIndex?: number
): void {
  r.valid = false;
  const e: ValidationError = { code, message };
  if (field !== undefined) e.field = field;
  if (recordIndex !== undefined) e.recordIndex = recordIndex;
  r.errors.push(e);
}

function _warn(
  r: ValidationResult,
  code: number,
  message: string,
  field?: string,
  recordIndex?: number
): void {
  const w: ValidationWarning = { code, message };
  if (field !== undefined) w.field = field;
  if (recordIndex !== undefined) w.recordIndex = recordIndex;
  r.warnings.push(w);
}

// Export _warn so mfdb_validators can reuse the pattern
export { _warn as _emitWarning, _err as _emitError, _makeResult };

// ===========================================================================
// CONVERGED 105SF SINGLE-FILE MULTI-ENTITY VALIDATOR (Official Core: 105/105a/105SF)
// ===========================================================================
export interface SFValidationError {
  code: number;
  message: string;
  entity?: string;
  row?: number;
  field_name?: string;
}

export interface SFValidationResult {
  valid: boolean;
  is_valid: boolean;
  format_version: string | null;
  errors: SFValidationError[];
}

export const SF_HEADER_KEYS = new Set(["Format", "Format_Version", "Format_Creator", "Records_Type"]);
export const SF_IN_MEMORY_KEYS = new Set(["_bejson_field_map", "_bejson_field_map_fp", "_bejson_txn_active", "_bejson_txn_dirty"]);
export const SF_ALLOWED_TYPES = new Set(["string", "integer", "number", "boolean", "array", "object"]);
export const SF_ALLOWED_FK_ACTIONS = new Set(["restrict", "cascade", "null"]);
export const SUPPORTED_SF_VERSIONS = new Set(["105SF"]);
export const SF_ENTITY_NAME_RE = /^[A-Za-z][A-Za-z0-9_]*$/;

export function isValidUuid4(value: unknown): value is string {
  return typeof value === "string" && UUID_V4_RE.test(value.toLowerCase());
}

export function matchesType(value: unknown, expectedType: string): boolean {
  if (value === null) return true;
  if (expectedType === "string") return typeof value === "string";
  if (expectedType === "boolean") return typeof value === "boolean";
  if (expectedType === "integer") return typeof value === "number" && Number.isInteger(value);
  if (expectedType === "number") return typeof value === "number" && Number.isFinite(value);
  if (expectedType === "array") return Array.isArray(value);
  if (expectedType === "object") return typeof value === "object" && value !== null && !Array.isArray(value);
  return false;
}

export function validateSFDocument(
  doc: unknown,
  opts: { persisted?: boolean; strict_fk?: boolean } = {}
): SFValidationResult {
  const persisted = Boolean(opts.persisted);
  const strictFk = opts.strict_fk !== undefined ? Boolean(opts.strict_fk) : true;
  const errors: SFValidationError[] = [];
  const addErr = (code: number, message: string, extra: Partial<SFValidationError> = {}) =>
    errors.push({ code, message, ...extra });

  if (typeof doc !== "object" || doc === null || Array.isArray(doc)) {
    addErr(E_INVALID_JSON, "Root document must be a JSON object.");
    return { valid: false, is_valid: false, format_version: null, errors };
  }
  const obj = doc as Record<string, unknown>;
  if (obj.Format !== "BEJSON") addErr(E_INVALID_FORMAT, "Format must strictly equal 'BEJSON'.");
  if (obj.Format_Creator !== "Elton Boehnen") addErr(E_INVALID_FORMAT_CREATOR, "Format_Creator must strictly equal 'Elton Boehnen'.");

  const version = typeof obj.Format_Version === "string" ? obj.Format_Version : null;
  if (!version || !SUPPORTED_SF_VERSIONS.has(version)) {
    addErr(E_INVALID_VERSION, `SF validator requires Format_Version 105SF, got '${String(obj.Format_Version)}'.`);
    return { valid: false, is_valid: false, format_version: version, errors };
  }
  const is105 = version === "105SF";

  const recordsType = obj.Records_Type;
  if (!Array.isArray(recordsType) || recordsType.length < 2) {
    addErr(E_INVALID_RECORDS_TYPE, `${version} Records_Type must list at least 2 entities.`);
    return { valid: false, is_valid: false, format_version: version, errors };
  }

  const seenEntities = new Set<string>();
  for (const ent of recordsType) {
    if (typeof ent !== "string" || !SF_ENTITY_NAME_RE.test(ent)) {
      addErr(E_SF_INVALID_ENTITY_NAME, `Invalid entity identifier '${String(ent)}' in Records_Type.`);
    } else if (seenEntities.has(ent)) {
      addErr(E_SF_INVALID_ENTITY_NAME, `Duplicate entity '${ent}' in Records_Type.`);
    } else {
      seenEntities.add(ent);
    }
  }
  if (errors.length > 0) return { valid: false, is_valid: false, format_version: version, errors };

  const entityNames = recordsType as string[];
  const expectedKeys = new Set<string>(SF_HEADER_KEYS);
  for (const ent of entityNames) {
    expectedKeys.add(`Fields_${ent}`);
    expectedKeys.add(`Values_${ent}`);
  }
  const actualKeys = new Set(Object.keys(obj).filter((k) => persisted || !SF_IN_MEMORY_KEYS.has(k)));
  const missing = [...expectedKeys].filter((k) => !actualKeys.has(k)).sort();
  const extra = [...actualKeys].filter((k) => !expectedKeys.has(k)).sort();
  if (missing.length) addErr(E_SF_ENTITY_KEY_MISMATCH, `Missing required keys: ${missing.join(", ")}`);
  if (extra.length) addErr(E_SF_ENTITY_KEY_MISMATCH, `Unexpected top-level keys forbidden in ${version}: ${extra.join(", ")}`);
  if (missing.length) return { valid: false, is_valid: false, format_version: version, errors };

  const seenFieldUuids = new Set<string>();
  const entitySpecs: Record<string, Array<[string, string, string | null]>> = Object.create(null);

  for (const ent of entityNames) {
    const rawFields = obj[`Fields_${ent}`];
    if (!Array.isArray(rawFields) || rawFields.length === 0) {
      addErr(E_INVALID_FIELDS, `Fields_${ent} must be a non-empty list.`, { entity: ent });
      continue;
    }
    const seenNames = new Set<string>();
    const specs: Array<[string, string, string | null]> = [];
    for (let idx = 0; idx < rawFields.length; idx++) {
      const fDef = rawFields[idx] as Record<string, unknown>;
      if (typeof fDef !== "object" || fDef === null || Array.isArray(fDef)) {
        addErr(E_INVALID_FIELDS, `Fields_${ent}[${idx}] must be an object.`, { entity: ent });
        continue;
      }
      const fName = fDef.name;
      const fType = fDef.type;
      if (typeof fName !== "string" || !fName || fName.startsWith("_")) {
        addErr(E_RESERVED_KEY_COLLISION, `Invalid or reserved '_' field name at Fields_${ent}[${idx}].`, { entity: ent, field_name: String(fName) });
        continue;
      }
      if (is105 && fName === "record_uuid") {
        addErr(E_RESERVED_KEY_COLLISION, `Field 'record_uuid' is implicit at row[0] and forbidden in Fields_${ent}.`, { entity: ent, field_name: fName });
        continue;
      }
      if (seenNames.has(fName)) {
        addErr(is105 ? E_DUPLICATE_FIELD_NAME : E_INVALID_FIELDS, `Duplicate field '${fName}' in Fields_${ent}.`, { entity: ent, field_name: fName });
      } else {
        seenNames.add(fName);
      }
      if (typeof fType !== "string" || !SF_ALLOWED_TYPES.has(fType)) {
        addErr(E_INVALID_FIELDS, `Unsupported type '${String(fType)}' on '${ent}.${fName}'.`, { entity: ent, field_name: fName });
      }
      let fkTarget: string | null = null;
      if (!is105) {
        if (fDef.field_uuid !== undefined && fDef.field_uuid !== null) {
          addErr(E_INVALID_FIELDS, `105SF field '${ent}.${fName}' forbids 105SF-only 'field_uuid'.`, { entity: ent, field_name: fName });
        }
        if ((fDef.fk_target_entity !== undefined && fDef.fk_target_entity !== null) || (fDef.fk_on_delete !== undefined && fDef.fk_on_delete !== null)) {
          addErr(E_MFDB_FK_INVALID_ON_DELETE, `105SF field '${ent}.${fName}' forbids 105SF-only FK metadata.`, { entity: ent, field_name: fName });
        }
      }
      if (is105) {
        if (!isValidUuid4(fDef.field_uuid)) {
          addErr(E_FIELD_INTEGRITY_MISMATCH, `Field '${ent}.${fName}' missing valid UUIDv4 field_uuid.`, { entity: ent, field_name: fName });
        } else if (seenFieldUuids.has(fDef.field_uuid)) {
          addErr(E_DUPLICATE_FIELD_UUID, `Duplicate document-wide field_uuid '${fDef.field_uuid}' on '${ent}.${fName}'.`, { entity: ent, field_name: fName });
        } else {
          seenFieldUuids.add(fDef.field_uuid);
        }
        fkTarget = typeof fDef.fk_target_entity === "string" ? fDef.fk_target_entity : null;
        const fkAction = typeof fDef.fk_on_delete === "string" ? fDef.fk_on_delete : null;
        if (fkTarget !== null) {
          if (!seenEntities.has(fkTarget)) addErr(E_MFDB_FK_TARGET_ENTITY_UNKNOWN, `FK target '${fkTarget}' not in Records_Type.`, { entity: ent, field_name: fName });
          if (fType !== "string") addErr(E_MFDB_FK_INVALID_ON_DELETE, `FK field '${ent}.${fName}' must have type 'string'.`, { entity: ent, field_name: fName });
          if (!fkAction || !SF_ALLOWED_FK_ACTIONS.has(fkAction)) addErr(E_MFDB_FK_INVALID_ON_DELETE, `Invalid fk_on_delete on '${ent}.${fName}'.`, { entity: ent, field_name: fName });
        } else if (fDef.fk_on_delete !== undefined && fDef.fk_on_delete !== null) {
          addErr(E_MFDB_FK_INVALID_ON_DELETE, `Field '${ent}.${fName}' declares fk_on_delete without fk_target_entity.`, { entity: ent, field_name: fName });
        }
      }
      specs.push([fName, String(fType), fkTarget]);
    }
    entitySpecs[ent] = specs;
  }

  const seenRecordUuids = new Set<string>();
  const recordUuidsByEntity: Record<string, Set<string>> = Object.create(null);
  for (const ent of entityNames) recordUuidsByEntity[ent] = new Set();
  const fkChecks: Array<[string, number, string, string, string]> = [];
  const rowOffset = is105 ? 1 : 0;

  for (const ent of entityNames) {
    const rawValues = obj[`Values_${ent}`];
    if (!Array.isArray(rawValues)) {
      addErr(E_INVALID_VALUES, `Values_${ent} must be a 2D list.`, { entity: ent });
      continue;
    }
    const specs = entitySpecs[ent] || [];
    const expectedWidth = specs.length + rowOffset;
    for (let rowIdx = 0; rowIdx < rawValues.length; rowIdx++) {
      const row = rawValues[rowIdx];
      if (!Array.isArray(row)) {
        addErr(E_INVALID_VALUES, `Values_${ent}[${rowIdx}] must be a list.`, { entity: ent, row: rowIdx });
        continue;
      }
      if (row.length !== expectedWidth) {
        addErr(E_RECORD_LENGTH_MISMATCH, `Values_${ent}[${rowIdx}] length ${row.length} != expected ${expectedWidth}.`, { entity: ent, row: rowIdx });
        continue;
      }
      if (is105) {
        const recUuid = row[0];
        if (!isValidUuid4(recUuid)) {
          addErr(E_RECORD_NOT_FOUND, `Values_${ent}[${rowIdx}][0] invalid UUIDv4 record_uuid.`, { entity: ent, row: rowIdx });
        } else if (seenRecordUuids.has(recUuid)) {
          addErr(E_SF_DUPLICATE_RECORD_UUID, `Duplicate document-wide record_uuid '${recUuid}'.`, { entity: ent, row: rowIdx });
        } else {
          seenRecordUuids.add(recUuid);
          recordUuidsByEntity[ent].add(recUuid);
        }
      }
      for (let colOffset = 0; colOffset < specs.length; colOffset++) {
        const [fName, fType, fkTarget] = specs[colOffset];
        const cell = row[colOffset + rowOffset];
        if (!matchesType(cell, fType)) {
          addErr(E_TYPE_MISMATCH, `Values_${ent}[${rowIdx}] field '${fName}' expected ${fType}.`, { entity: ent, row: rowIdx, field_name: fName });
        } else if (is105 && strictFk && fkTarget !== null && typeof cell === "string") {
          fkChecks.push([ent, rowIdx, fName, fkTarget, cell]);
        }
      }
    }
  }

  if (is105 && strictFk) {
    for (const [ent, rowIdx, fName, targetEnt, targetUuid] of fkChecks) {
      if (recordUuidsByEntity[targetEnt] && !recordUuidsByEntity[targetEnt].has(targetUuid)) {
        addErr(E_MFDB_FK_UNRESOLVED, `Dangling FK at Values_${ent}[${rowIdx}].${fName}: '${targetUuid}' not found in '${targetEnt}'.`, { entity: ent, row: rowIdx, field_name: fName });
      }
    }
  }

  return { valid: errors.length === 0, is_valid: errors.length === 0, format_version: version, errors };
}

export function validateSFFile(filePath: string, opts: { strict_fk?: boolean } = {}): SFValidationResult {
  try {
    const doc = JSON.parse(fs.readFileSync(filePath, "utf8"));
    return validateSFDocument(doc, { ...opts, persisted: true });
  } catch (err) {
    return { valid: false, is_valid: false, format_version: null, errors: [{ code: E_INVALID_JSON, message: String(err) }] };
  }
}

export function sfValidatorCheckReferentialIntegrity(doc: unknown): SFValidationError[] {
  if (typeof doc !== "object" || doc === null || (doc as Record<string, unknown>).Format_Version !== "105SF") return [];
  const res = validateSFDocument(doc, { strict_fk: true });
  const fkCodes = new Set([E_MFDB_FK_TARGET_ENTITY_UNKNOWN, E_MFDB_FK_INVALID_ON_DELETE, E_MFDB_FK_UNRESOLVED]);
  return res.errors.filter((e) => fkCodes.has(e.code));
}
