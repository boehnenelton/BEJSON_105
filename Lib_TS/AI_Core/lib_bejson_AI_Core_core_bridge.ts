/**
 * Library:         lib_bejson_AI_Core_core_bridge.ts
 * Family:          AI_Core
 * Module Purpose:  Universal Browser & Node BEJSON 105 Core Bridge (O(1) Field Map Cache,
 *                  Boundary-Layer Sanitization, 105 Document Creation, Type-Checked Cell Writes)
 * Architecture:    BEJSON 105 Multi-AI Gateway (TypeScript Parity of Lib_PY/AI_Core)
 * Version:         3.0.1
 * Release_Version: 320
 * Date:            2026-12-16
 * Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * Format_Creator:  Elton Boehnen
 * RELATIONAL_ID:   d48f7387-4875-4004-9323-5c0ddb4ca659
 */

import { AIException, ERR_AI_DOCUMENT_INVALID } from "./lib_bejson_AI_Core_errors";

export const VERSION = "3.0.1";

export type BEJSONFieldType = "string" | "integer" | "number" | "boolean" | "array" | "object";

export interface BEJSON105Field {
  name: string;
  type: BEJSONFieldType | string;
  field_uuid?: string;
  nullable?: boolean;
}

export interface BEJSON105Document {
  Format: "BEJSON";
  Format_Version: string;
  Format_Creator: string;
  Records_Type: string[];
  Fields: BEJSON105Field[];
  Values: unknown[][];
  _bejson_field_map?: Record<string, number>;
  [headerKey: string]: unknown;
}

const VALID_FIELD_TYPES = new Set<string>(["string", "integer", "number", "boolean", "array", "object"]);
const UUID_V4_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/**
 * Generates an RFC 4122 UUIDv4 using Web Crypto (browser & modern Node) with deterministic fallback.
 */
export function core_generate_uuid(): string {
  const g = typeof globalThis !== "undefined" ? (globalThis as Record<string, unknown>) : {};
  const cryptoObj = g.crypto as { randomUUID?: () => string; getRandomValues?: (arr: Uint8Array) => Uint8Array } | undefined;
  if (cryptoObj && typeof cryptoObj.randomUUID === "function") {
    return cryptoObj.randomUUID();
  }
  const bytes = new Uint8Array(16);
  if (cryptoObj && typeof cryptoObj.getRandomValues === "function") {
    cryptoObj.getRandomValues(bytes);
  } else {
    for (let i = 0; i < 16; i += 1) {
      bytes[i] = Math.floor(Math.random() * 256);
    }
  }
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  const hex = Array.from(bytes, (b) => b.toString(16).padStart(2, "0"));
  return `${hex.slice(0, 4).join("")}-${hex.slice(4, 6).join("")}-${hex.slice(6, 8).join("")}-${hex.slice(8, 10).join("")}-${hex.slice(10, 16).join("")}`;
}

export function is_105_series_version(formatVersion: unknown): boolean {
  const clean = String(formatVersion ?? "").trim();
  return clean === "105" || clean === "105a" || clean === "105db";
}

/**
 * Boundary-layer sanitization (Policy §4.2): trims leading/trailing whitespace from all object keys,
 * field definitions, and string values prior to Field Map Cache resolution or record processing.
 */
export function core_sanitize_boundary<T>(value: T): T {
  if (typeof value === "string") {
    return value.replace(/\0/g, "").trim() as unknown as T;
  }
  if (Array.isArray(value)) {
    return value.map((item) => core_sanitize_boundary(item)) as unknown as T;
  }
  if (value !== null && typeof value === "object") {
    const out: Record<string, unknown> = {};
    for (const [rawKey, rawVal] of Object.entries(value as Record<string, unknown>)) {
      const cleanKey = rawKey.trim();
      if (cleanKey === "_bejson_field_map") continue;
      out[cleanKey] = core_sanitize_boundary(rawVal);
    }
    return out as T;
  }
  return value;
}

/**
 * Check a single BEJSON cell value against its declared type (null is permitted for nullable cells).
 */
export function core_check_cell_type(fieldType: string, value: unknown): boolean {
  if (value === null || value === undefined) return true;
  switch (fieldType) {
    case "string":
      return typeof value === "string";
    case "boolean":
      return typeof value === "boolean";
    case "integer":
      return typeof value === "number" && Number.isInteger(value);
    case "number":
      return typeof value === "number" && Number.isFinite(value);
    case "array":
      return Array.isArray(value);
    case "object":
      return typeof value === "object" && !Array.isArray(value);
    default:
      return false;
  }
}

/**
 * O(1) Field Map Cache builder & getter (Policy §4.1).
 * On BEJSON 105-series, row[0] is reserved for `record_uuid` so field columns start at offset +1.
 * On BEJSON 104-series, field columns start at offset 0.
 */
export function core_field_map(doc: Record<string, unknown>): Record<string, number> {
  if (!doc || typeof doc !== "object") {
    throw new AIException(ERR_AI_DOCUMENT_INVALID, "BEJSON document must be an object.");
  }
  const fields = Array.isArray(doc.Fields) ? (doc.Fields as BEJSON105Field[]) : [];
  const offset = is_105_series_version(doc.Format_Version) ? 1 : 0;
  const cached = doc._bejson_field_map as Record<string, number> | undefined;

  if (cached && typeof cached === "object" && Object.keys(cached).length === fields.length) {
    let aligned = true;
    for (let i = 0; i < fields.length; i += 1) {
      const fname = typeof fields[i]?.name === "string" ? fields[i].name.trim() : "";
      if (cached[fname] !== i + offset) {
        aligned = false;
        break;
      }
    }
    if (aligned) return cached;
  }

  const fmap: Record<string, number> = {};
  for (let i = 0; i < fields.length; i += 1) {
    const f = fields[i];
    if (!f || typeof f !== "object" || typeof f.name !== "string") continue;
    const cleanName = f.name.trim();
    f.name = cleanName;
    if (typeof f.type === "string") {
      f.type = f.type.trim();
    }
    fmap[cleanName] = i + offset;
  }

  Object.defineProperty(doc, "_bejson_field_map", {
    value: fmap,
    writable: true,
    enumerable: false,
    configurable: true,
  });
  return fmap;
}

/**
 * Invalidate the cached O(1) Field Map when schema columns change.
 */
export function core_invalidate_field_map(doc: Record<string, unknown>): void {
  if (doc && typeof doc === "object" && "_bejson_field_map" in doc) {
    delete doc._bejson_field_map;
  }
}

/**
 * Validate a BEJSON 105 / 105a / 104 / 104a document in memory. Returns [] when valid.
 */
export function core_validate(doc: unknown): string[] {
  const errors: string[] = [];
  if (!doc || typeof doc !== "object" || Array.isArray(doc)) {
    return ["Document must be a JSON object."];
  }
  const d = doc as Record<string, unknown>;
  if (String(d.Format ?? "").trim() !== "BEJSON") {
    errors.push(`Invalid Format: expected "BEJSON", got ${JSON.stringify(d.Format)}`);
  }
  const ver = String(d.Format_Version ?? "").trim();
  if (!["104", "104a", "104db", "105", "105a", "105db"].includes(ver)) {
    errors.push(`Unsupported Format_Version: ${JSON.stringify(d.Format_Version)}`);
  }
  if (!Array.isArray(d.Records_Type) || d.Records_Type.length === 0) {
    errors.push("Records_Type must be a non-empty array.");
  }
  if (!Array.isArray(d.Fields)) {
    errors.push("Fields must be an array.");
    return errors;
  }
  if (!Array.isArray(d.Values)) {
    errors.push("Values must be an array.");
    return errors;
  }

  const is105 = is_105_series_version(ver);
  const seenNames = new Set<string>();
  const seenFieldUuids = new Set<string>();

  for (let i = 0; i < d.Fields.length; i += 1) {
    const field = d.Fields[i] as Record<string, unknown>;
    if (!field || typeof field !== "object") {
      errors.push(`Fields[${i}] must be an object.`);
      continue;
    }
    const fname = typeof field.name === "string" ? field.name.trim() : "";
    const ftype = typeof field.type === "string" ? field.type.trim() : "";
    if (!fname) {
      errors.push(`Fields[${i}] missing non-empty name.`);
    } else if (seenNames.has(fname)) {
      errors.push(`Duplicate field name "${fname}".`);
    } else {
      seenNames.add(fname);
    }
    if (!VALID_FIELD_TYPES.has(ftype)) {
      errors.push(`Field "${fname || i}" has invalid type "${ftype}".`);
    }
    if (is105) {
      const fuuid = typeof field.field_uuid === "string" ? field.field_uuid.trim() : "";
      if (!fuuid || !UUID_V4_RE.test(fuuid)) {
        errors.push(`Field "${fname || i}" missing valid field_uuid for BEJSON 105.`);
      } else if (seenFieldUuids.has(fuuid)) {
        errors.push(`Duplicate field_uuid "${fuuid}".`);
      } else {
        seenFieldUuids.add(fuuid);
      }
    }
  }

  const expectedLen = d.Fields.length + (is105 ? 1 : 0);
  const seenRecordUuids = new Set<string>();
  const fmap = errors.length === 0 ? core_field_map(d) : {};

  for (let r = 0; r < d.Values.length; r += 1) {
    const row = d.Values[r];
    if (!Array.isArray(row)) {
      errors.push(`Values[${r}] must be an array.`);
      continue;
    }
    if (row.length !== expectedLen) {
      errors.push(`Values[${r}] length ${row.length} does not match expected ${expectedLen}.`);
      continue;
    }
    if (is105) {
      const ruuid = typeof row[0] === "string" ? row[0].trim() : "";
      if (!ruuid || !UUID_V4_RE.test(ruuid)) {
        errors.push(`Values[${r}][0] must be a valid record_uuid.`);
      } else if (seenRecordUuids.has(ruuid)) {
        errors.push(`Duplicate record_uuid "${ruuid}".`);
      } else {
        seenRecordUuids.add(ruuid);
      }
    }
    if (errors.length === 0) {
      const typedFields: BEJSON105Field[] = d.Fields as BEJSON105Field[];
      for (const field of typedFields) {
        const colIdx: number | undefined = fmap[field.name.trim()];
        if (colIdx !== undefined && !core_check_cell_type(String(field.type).trim(), row[colIdx])) {
          errors.push(`Values[${r}].${field.name} failed type check for "${field.type}".`);
        }
      }
    }
  }

  return errors;
}

/**
 * Define (append) a field onto a BEJSON 105 document, null-padding existing rows. Returns field_uuid.
 */
export function core_define_field(doc: BEJSON105Document, name: string, fieldType: string): string {
  const cleanName = String(name ?? "").trim();
  const cleanType = String(fieldType ?? "").trim();
  if (!cleanName) {
    throw new AIException(ERR_AI_DOCUMENT_INVALID, "Field name must be a non-empty string.");
  }
  if (!VALID_FIELD_TYPES.has(cleanType)) {
    throw new AIException(ERR_AI_DOCUMENT_INVALID, `Invalid BEJSON field type "${cleanType}".`);
  }
  const fmap = core_field_map(doc);
  if (cleanName in fmap) {
    throw new AIException(ERR_AI_DOCUMENT_INVALID, `Field "${cleanName}" already exists.`);
  }
  const fieldUuid = core_generate_uuid();
  const fieldDef: BEJSON105Field = is_105_series_version(doc.Format_Version)
    ? { name: cleanName, type: cleanType, field_uuid: fieldUuid }
    : { name: cleanName, type: cleanType };
  doc.Fields.push(fieldDef);
  for (const row of doc.Values) {
    if (Array.isArray(row)) row.push(null);
  }
  core_invalidate_field_map(doc);
  core_field_map(doc);
  return fieldUuid;
}

/**
 * Create a new empty BEJSON 105 or 105a document with Core-stamped field_uuids.
 */
export function core_new_document(
  formatVersion: "105" | "105a",
  recordsType: string,
  fields: ReadonlyArray<readonly [string, string]>,
  customHeaders?: Record<string, unknown>,
): BEJSON105Document {
  const cleanVer = String(formatVersion ?? "").trim();
  if (cleanVer !== "105" && cleanVer !== "105a") {
    throw new AIException(ERR_AI_DOCUMENT_INVALID, `Unsupported format "${cleanVer}"`);
  }
  if (customHeaders && Object.keys(customHeaders).length > 0 && cleanVer !== "105a") {
    throw new AIException(ERR_AI_DOCUMENT_INVALID, "Custom headers require Format 105a");
  }
  const doc: BEJSON105Document = {
    Format: "BEJSON",
    Format_Version: cleanVer,
    Format_Creator: "Elton Boehnen",
    Records_Type: [String(recordsType).trim()],
    ...(customHeaders ? core_sanitize_boundary(customHeaders) : {}),
    Fields: [],
    Values: [],
  };
  for (const [fname, ftype] of fields) {
    core_define_field(doc, fname, ftype);
  }
  return doc;
}

/**
 * Append a record from a name -> value object strictly via the O(1) Field Map Cache.
 * Returns the generated record_uuid (BEJSON 105) or empty string (104).
 */
export function core_add_record(doc: BEJSON105Document, valuesByName: Record<string, unknown>): string {
  const fmap = core_field_map(doc);
  const declaredSet = new Set(Object.keys(fmap));
  const sanitizedValues: Record<string, unknown> = {};
  for (const [rawKey, rawVal] of Object.entries(valuesByName || {})) {
    const cleanKey = rawKey.trim();
    if (!declaredSet.has(cleanKey)) {
      throw new AIException(ERR_AI_DOCUMENT_INVALID, `Unknown field "${cleanKey}"`);
    }
    sanitizedValues[cleanKey] = typeof rawVal === "string" ? rawVal.replace(/\0/g, "") : rawVal;
  }

  const is105 = is_105_series_version(doc.Format_Version);
  const row: unknown[] = new Array(doc.Fields.length + (is105 ? 1 : 0)).fill(null);
  let recordUuid = "";
  if (is105) {
    recordUuid = core_generate_uuid();
    row[0] = recordUuid;
  }

  for (const field of doc.Fields) {
    const cleanName = field.name.trim();
    const colIdx = fmap[cleanName];
    const val = Object.prototype.hasOwnProperty.call(sanitizedValues, cleanName)
      ? sanitizedValues[cleanName] ?? null
      : null;
    if (!core_check_cell_type(String(field.type).trim(), val)) {
      throw new AIException(
        ERR_AI_DOCUMENT_INVALID,
        `Type mismatch for field "${cleanName}" (expected ${field.type}).`,
      );
    }
    row[colIdx] = val;
  }

  doc.Values.push(row);
  return recordUuid;
}

/**
 * Type-checked cell write addressed by (record_uuid, fieldName) via O(1) Field Map Cache.
 */
export function core_write_cell(
  doc: BEJSON105Document,
  recordUuid: string,
  fieldName: string,
  value: unknown,
): void {
  const cleanField = String(fieldName ?? "").trim();
  const fmap = core_field_map(doc);
  if (!(cleanField in fmap)) {
    throw new AIException(ERR_AI_DOCUMENT_INVALID, `Unknown field "${cleanField}"`);
  }
  const colIdx = fmap[cleanField];
  const fieldDef = doc.Fields.find((f) => f.name.trim() === cleanField);
  if (!fieldDef || !core_check_cell_type(String(fieldDef.type).trim(), value ?? null)) {
    throw new AIException(
      ERR_AI_DOCUMENT_INVALID,
      `Cell value for "${cleanField}" does not match type "${fieldDef?.type ?? "unknown"}".`,
    );
  }
  const targetRow = doc.Values.find((r) => Array.isArray(r) && r[0] === recordUuid);
  if (!targetRow) {
    throw new AIException(ERR_AI_DOCUMENT_INVALID, `Record UUID "${recordUuid}" not found.`);
  }
  targetRow[colIdx] = value ?? null;
}

/**
 * Materialize all rows as name -> value objects (plus `record_uuid` on 105-series)
 * strictly using the O(1) Field Map Cache. Zero positional index lookups.
 */
export function core_rows_as_dicts(doc: Record<string, unknown>): Array<Record<string, unknown>> {
  const fmap = core_field_map(doc);
  const is105 = is_105_series_version(doc.Format_Version);
  const rows = Array.isArray(doc.Values) ? (doc.Values as unknown[][]) : [];
  const entries = Object.entries(fmap);

  return rows.map((row) => {
    const out: Record<string, unknown> = {};
    for (const [fieldName, colIdx] of entries) {
      if (Array.isArray(row) && colIdx < row.length) {
        out[fieldName] = row[colIdx];
      }
    }
    if (is105 && Array.isArray(row)) {
      out.record_uuid = row[0];
    }
    return out;
  });
}

/**
 * Produce a clean deep clone without the non-enumerable `_bejson_field_map` cache ready for JSON serialization.
 */
export function core_clone_for_serialization(doc: BEJSON105Document): BEJSON105Document {
  const clean = JSON.parse(JSON.stringify(doc)) as BEJSON105Document;
  delete clean._bejson_field_map;
  return clean;
}
