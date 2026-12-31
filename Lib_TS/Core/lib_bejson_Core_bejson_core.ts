// @bejson:mod id=bejson_core deps=bejson_errors,bejson_field_map,bejson_types,bejson_validators
/**
 * Library:        lib_bejson_Core_bejson_core.ts
 * Family:         Core
 * Description:    Low-level primitive operations for BEJSON document manipulation.
 * BEJSON:         BEJSON stands for BOEHNEN ELTON JSON. Authoritative definition;
 *                 do not restate or reinterpret this acronym elsewhere.
 *                 (Pronounced Bee-Jay-Son / Bay-nin Elton JSON)
 * MFDB:           MFDB stands for Multi File Database. Authoritative definition;
 *                 do not restate or reinterpret this acronym elsewhere.
 * Version:        2.3.1
 * Date:           2026-12-31
 * Author:         Elton Boehnen
 * Contact:        boehnenelton2024@gmail.com | boehnenelton2024.pages.dev | github.com/boehnenelton
 * Format_Creator: Elton Boehnen
 * RELATIONAL_ID:  7de85b1d-32cf-426b-9076-99c654ea628d
 * Release_Version: 350
 *
 * CHANGE (2026-08-08): LIB-C5 -- _keyCache was a single slot, same
 * rationale/fix as the JS sibling (small fixed-size LRU, 4 slots).
 * Module Purpose: Low-level primitive operations for BEJSON document manipulation.
 * Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
 */

import {
  BEJSONDocument,
  BEJSONField,
  BEJSONValue,
  BEJSONCoreError,
  BEJSON_CORE_CODES,
} from "./lib_bejson_Core_bejson_types";
import { bejson_core_get_field_index, bejson_core_warm } from "./lib_bejson_Core_bejson_field_map";
import * as nodeCrypto from "crypto";
import * as fs from "fs";
import * as path from "path";
import {
  E_CORE_INVALID_OPERATION,
  E_FIELD_INTEGRITY_MISMATCH,
  E_INVALID_FIELDS,
  E_INVALID_RECORDS_TYPE,
  E_INVALID_VERSION,
  E_MFDB_FK_CASCADE_CYCLE,
  E_MFDB_FK_INVALID_ON_DELETE,
  E_MFDB_FK_RESTRICT_VIOLATION,
  E_MFDB_FK_UNRESOLVED,
  E_RECORD_NOT_FOUND,
  E_RESERVED_KEY_COLLISION,
  E_SF_DUPLICATE_RECORD_UUID,
  E_SF_INVALID_ENTITY_NAME,
  E_TYPE_MISMATCH,
} from "./lib_bejson_Core_bejson_errors";
import {
  SF_ALLOWED_FK_ACTIONS,
  SF_ALLOWED_TYPES,
  SF_ENTITY_NAME_RE,
  SUPPORTED_SF_VERSIONS,
  isValidUuid4,
  matchesType,
  validateSFDocument,
} from "./lib_bejson_Core_bejson_validators";


// Universal library release line (Policy 2026-08-14). Only this file --
// the Core BEJSON file -- defines RELEASE_VERSION as a real code variable;
// all other library files declare it in the header comment only.
export const RELEASE_VERSION: number = 350;

// ---------------------------------------------------------------------------
// Parse & Serialize
// ---------------------------------------------------------------------------

/**
 * Optimal BEJSON Parsing Standard (TS)
 * Enforces native JSON.parse() immediately wrapped in structural validation.
 * Removed regex pre-processor to eliminate fragility.
 */
export function parse(text: string): BEJSONDocument {
  if (typeof text !== 'string') {
    throw new BEJSONCoreError(BEJSON_CORE_CODES.PARSE_ERROR, 'Input must be a string.');
  }

  let raw: unknown;
  try {
    // 1. Parse Object Tree using native engine directly
    raw = JSON.parse(text);
  } catch (e) {
    throw new BEJSONCoreError(
      BEJSON_CORE_CODES.PARSE_ERROR,
      "Invalid JSON: " + String(e)
    );
  }

  if (raw === null || typeof raw !== "object" || Array.isArray(raw)) {
    throw new BEJSONCoreError(
      BEJSON_CORE_CODES.PARSE_ERROR,
      "Parsed JSON root must be an object."
    );
  }

  // Born warm: 105-series docs get their field map built here so no caller
  // ever has to (104-series stay lazy).
  return bejson_core_warm(raw as BEJSONDocument);
}

export function serialize(doc: BEJSONDocument, indent: number = 2): string {
  if (doc === null || doc === undefined) {
    throw new BEJSONCoreError(
      BEJSON_CORE_CODES.NULL_DOCUMENT,
      "Cannot serialize null or undefined document."
    );
  }
  try {
    // Strip internal metadata keys (starting with _) before serialization
    const cleanDoc: Record<string, any> = {};
    for (const key in doc) {
      if (Object.prototype.hasOwnProperty.call(doc, key) && !key.startsWith("_")) {
        cleanDoc[key] = doc[key];
      }
    }
    return JSON.stringify(cleanDoc, null, indent || undefined);
  } catch (e) {
    throw new BEJSONCoreError(
      BEJSON_CORE_CODES.SERIALIZATION_ERROR,
      "Serialization failed: " + String(e)
    );
  }
}

// ---------------------------------------------------------------------------
// Field index helpers
// ---------------------------------------------------------------------------

/**
 * Return the 0-based index of field `name` in `doc.Fields`, throwing
 * `BEJSONCoreError(FIELD_NOT_FOUND)` if missing.
 * For non-throwing PY/JS/SH parity (`-1` on miss), use `getFieldIndexOrMinusOne()`.
 */
export function getFieldIndex(doc: BEJSONDocument, name: string): number {
  _assertDoc(doc);
  return bejson_core_get_field_index(doc, name);
}

/**
 * Throwing variant of getFieldIndex (canonical parity across PY/JS/TS/SH).
 */
export function getFieldIndexOrThrow(doc: BEJSONDocument, name: string): number {
  _assertDoc(doc);
  const idx = bejson_core_get_field_index(doc, name);
  if (idx === -1) {
    throw new BEJSONCoreError(
      BEJSON_CORE_CODES.FIELD_NOT_FOUND,
      "Field not found: " + name
    );
  }
  return idx;
}

/**
 * @deprecated Use `getFieldIndex()` directly (now returns -1 on miss in all 4 languages).
 */
export function getFieldIndexOrMinusOne(doc: BEJSONDocument, name: string): number {
  return getFieldIndex(doc, name);
}

export function getFieldNames(doc: BEJSONDocument): string[] {
  _assertDoc(doc);
  return doc.Fields.map((f) => f.name);
}

export function getFields(doc: BEJSONDocument): BEJSONField[] {
  _assertDoc(doc);
  return doc.Fields.map((f) => Object.assign({}, f));
}

// ---------------------------------------------------------------------------
// Record accessors
// ---------------------------------------------------------------------------

export function getRecord(
  doc: BEJSONDocument,
  index: number
): Record<string, BEJSONValue> {
  _assertDoc(doc);
  _assertIndex(doc, index);
  return _rowToObject(doc.Fields, doc.Values[index]);
}

export function getAllRecords(
  doc: BEJSONDocument
): Record<string, BEJSONValue>[] {
  _assertDoc(doc);
  return doc.Values.map((row) => _rowToObject(doc.Fields, row));
}

export function getFieldValue(
  doc: BEJSONDocument,
  index: number,
  fieldName: string
): BEJSONValue {
  _assertDoc(doc);
  _assertIndex(doc, index);
  const fi = getFieldIndexOrThrow(doc, fieldName);
  return doc.Values[index][fi];
}

export function getRecordCount(doc: BEJSONDocument): number {
  _assertDoc(doc);
  return doc.Values.length;
}


// ---------------------------------------------------------------------------
// Factory functions — createEmpty104 / createEmpty104a / createEmpty104db
// (R1: NEW — previously undefined, causing ReferenceError in all TS Gaming
// and Core event/grid/physics/asset classes that import createEmpty104)
// ---------------------------------------------------------------------------

/**
 * Create a valid, empty BEJSON 104 document.
 * @param recordType  Single string entry for Records_Type.
 * @param fields      Field definitions array.
 * @param values      Optional initial values (default: empty array).
 * @param parentHierarchy Optional Parent_Hierarchy path string.
 */
export function createEmpty105(
  recordType: string,
  fields: BEJSONField[],
  values: BEJSONValue[][] = [],
  parentHierarchy?: string
): BEJSONDocument {
  const stampedFields: BEJSONField[] = fields.map((f) => ({
    ...f,
    field_uuid: f.field_uuid || nodeCrypto.randomUUID(),
  }));
  const stampedValues: BEJSONValue[][] = values.map((row) =>
    row.length === stampedFields.length ? [nodeCrypto.randomUUID(), ...row] : [...row]
  );
  const doc: BEJSONDocument = {
    Format: "BEJSON",
    Format_Version: "105",
    Format_Creator: "Elton Boehnen",
    Records_Type: [recordType],
    Fields: stampedFields,
    Values: stampedValues,
  };
  if (parentHierarchy !== undefined) {
    (doc as Record<string, unknown>)["Parent_Hierarchy"] = parentHierarchy;
  }
  return doc;
}

/**
 * Create a valid, empty BEJSON 105a document.
 * @param recordType    Single string entry for Records_Type.
 * @param fields        Field definitions (primitive types only: string/integer/number/boolean).
 * @param customHeaders Optional PascalCase file-level metadata keys (105a only).
 */
export function createEmpty105a(
  recordType: string,
  fields: BEJSONField[],
  customHeaders: Record<string, string | number | boolean> = {}
): BEJSONDocument {
  const stampedFields: BEJSONField[] = fields.map((f) => ({
    ...f,
    field_uuid: f.field_uuid || nodeCrypto.randomUUID(),
  }));
  return {
    Format: "BEJSON",
    Format_Version: "105a",
    Format_Creator: "Elton Boehnen",
    Records_Type: [recordType],
    Fields: stampedFields,
    Values: [],
    ...customHeaders,
  };
}

// ---------------------------------------------------------------------------
// 104db — entity-scoped record access
// ---------------------------------------------------------------------------

export function getRecordsByType(
  doc: BEJSONDocument,
  type: string
): Record<string, BEJSONValue>[] {
  _assertDoc(doc);
  if (false) {
    throw new BEJSONCoreError(
      BEJSON_CORE_CODES.UNSUPPORTED_OPERATION,
      "getRecordsByType is removed in pure BEJSON 105 Era (use 105SF)."
    );
  }
  return doc.Values.filter((row) => row[0] === type).map((row) =>
    _rowToObject(doc.Fields, row)
  );
}

// ---------------------------------------------------------------------------
// Mutations
// ---------------------------------------------------------------------------

export function appendRecord(
  doc: BEJSONDocument,
  values: BEJSONValue[]
): BEJSONDocument {
  _assertDoc(doc);
  _assert104Series(doc, "appendRecord");
  _assertRowLength(doc, values);
  const coerced = values.map((v, i) => _coerceValue(v, doc.Fields[i].type));
  return _cloneWith(doc, { Values: [...doc.Values, coerced] });
}

export function updateRecord(
  doc: BEJSONDocument,
  index: number,
  values: BEJSONValue[]
): BEJSONDocument {
  _assertDoc(doc);
  _assert104Series(doc, "updateRecord");
  _assertIndex(doc, index);
  _assertRowLength(doc, values);
  const coerced = values.map((v, i) => _coerceValue(v, doc.Fields[i].type));
  const newValues = doc.Values.map((row, i) =>
    i === index ? coerced : row
  );
  return _cloneWith(doc, { Values: newValues });
}

export function deleteRecord(doc: BEJSONDocument, index: number): BEJSONDocument {
  _assertDoc(doc);
  _assert104Series(doc, "deleteRecord");
  _assertIndex(doc, index);
  const newValues = doc.Values.filter((_, i) => i !== index);
  return _cloneWith(doc, { Values: newValues });
}

export function setFieldValue(
  doc: BEJSONDocument,
  index: number,
  fieldName: string,
  value: BEJSONValue
): BEJSONDocument {
  _assertDoc(doc);
  _assert104Series(doc, "setFieldValue");
  _assertIndex(doc, index);
  const fi = getFieldIndexOrThrow(doc, fieldName);
  const coerced = _coerceValue(value, doc.Fields[fi].type);
  const newRow = [...doc.Values[index]];
  newRow[fi] = coerced;
  const newValues = doc.Values.map((row, i) => (i === index ? newRow : row));
  return _cloneWith(doc, { Values: newValues });
}

// ---------------------------------------------------------------------------
// Encryption Utilities Optimized
// ---------------------------------------------------------------------------

/**
 * Derives a CryptoKey from a password and salt.
 * Caller should cache this key to avoid PBKDF2 bottlenecks.
 */
export async function deriveKey(password: string, salt: Uint8Array): Promise<CryptoKey> {
  const enc = new TextEncoder();
  const keyMaterial = await crypto.subtle.importKey(
    "raw",
    enc.encode(password),
    { name: "PBKDF2" },
    false,
    ["deriveKey"]
  );
  return await crypto.subtle.deriveKey(
    { name: "PBKDF2", salt: salt as BufferSource, iterations: 100000, hash: "SHA-256" },
    keyMaterial,
    { name: "AES-GCM", length: 256 },
    false,
    ["encrypt", "decrypt"]
  );
}

// Internal Key Cache for current session/document operation.
// LIB-C5 fix (2026-08-08): was a single slot -- not a security defect
// (worst case was just a repeated PBKDF2 derivation when switching
// passwords/salts, never wrong encryption), but any workflow touching
// more than one password+salt pair (e.g. multiple entities decrypted
// in the same session) thrashed the cache on every call. Small
// fixed-size LRU (4 slots) removes the thrashing for realistic
// multi-entity sessions while keeping memory bounded.
// MED-4 audit fix (2026-08-15): 4 was still too small for sessions
// switching between more than 4 password/salt combos. Bumped to 12,
// matching the JS sibling.
const _KEY_CACHE_MAX_SLOTS = 12;
const _keyCache: Array<{ fp: string; key: CryptoKey }> = [];

// SECURITY (adversarial review, finding 5): never retain the plaintext
// password. Lookup is by HMAC-SHA-256 fingerprint of (salt, password) under a
// random per-process NON-extractable key.
let _cacheMacKeyPromise: Promise<CryptoKey> | null = null;
function _getCacheMacKey(): Promise<CryptoKey> {
  if (!_cacheMacKeyPromise) {
    _cacheMacKeyPromise = crypto.subtle.generateKey({ name: "HMAC", hash: "SHA-256" }, false, ["sign"]) as Promise<CryptoKey>;
  }
  return _cacheMacKeyPromise;
}
async function _cacheFingerprint(password: string, saltHex: string): Promise<string> {
  const macKey = await _getCacheMacKey();
  const data = new TextEncoder().encode(saltHex + "\u0000" + password);
  const sig = await crypto.subtle.sign("HMAC", macKey, data as BufferSource);
  return _ab2hex(sig);
}
/** Drop every cached derived key (call when a session/document is closed). */
export function clearKeyCache(): void {
  _keyCache.length = 0;
}

async function _getOrDeriveKey(password: string, salt: Uint8Array): Promise<CryptoKey> {
  const saltHex = _ab2hex(salt as BufferSource);
  const fp = await _cacheFingerprint(password, saltHex);
  const hitIdx = _keyCache.findIndex((e) => e.fp === fp);
  if (hitIdx !== -1) {
    const [hit] = _keyCache.splice(hitIdx, 1);
    _keyCache.push(hit); // move to most-recently-used end
    return hit.key;
  }
  const key = await deriveKey(password, salt);
  if (_keyCache.length >= _KEY_CACHE_MAX_SLOTS) {
    _keyCache.shift(); // evict least-recently-used
  }
  _keyCache.push({ fp, key });
  return key;
}

// Accepts either a raw ArrayBuffer (e.g. crypto.subtle.encrypt's return value) or a
// typed-array view over one (e.g. crypto.getRandomValues output) — both are valid
// BufferSource shapes, but TS 5.7+'s generic ArrayBufferLike typing on bare 'Uint8Array'
// no longer lets them flow interchangeably without an explicit, byte-accurate view.
function _toUint8(buf: BufferSource): Uint8Array {
  return ArrayBuffer.isView(buf)
    ? new Uint8Array(buf.buffer, buf.byteOffset, buf.byteLength)
    : new Uint8Array(buf);
}

function _ab2hex(buf: BufferSource): string {
  return Array.from(_toUint8(buf))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
}

function _ab2base64(buf: BufferSource): string {
  return btoa(String.fromCharCode(...Array.from(_toUint8(buf))));
}

function _base642ab(base64: string): Uint8Array {
  const b = atob(base64);
  return new Uint8Array(b.length).map((_, i) => b.charCodeAt(i));
}

export async function encryptRecord(
  doc: BEJSONDocument,
  recordIndex: number,
  password: string,
  providedSalt?: Uint8Array
): Promise<BEJSONDocument> {
  _assertDoc(doc);
  _assertIndex(doc, recordIndex);

  // Reuse salt if provided, otherwise generate. Reusing salt allows key caching.
  const salt = providedSalt || crypto.getRandomValues(new Uint8Array(16));
  const key = await _getOrDeriveKey(password, salt);
  const saltB64 = _ab2base64(salt as BufferSource);

  const row = doc.Values[recordIndex];
  const newRow = [...row];

  for (let j = 0; j < newRow.length; j++) {
    const field = doc.Fields[j];
    if (field.name === "Record_Type_Parent" || field.name === "is_encrypted") continue;
    if (newRow[j] === null || (typeof newRow[j] === "string" && (newRow[j] as string).startsWith("ENC:AES-GCM:"))) continue;

    const dataEnc = new TextEncoder().encode(JSON.stringify(newRow[j]));
    const iv = crypto.getRandomValues(new Uint8Array(12));
    const ciphertext = await crypto.subtle.encrypt({ name: "AES-GCM", iv: iv as BufferSource }, key, dataEnc);

    newRow[j] = "ENC:AES-GCM:" + saltB64 + ":" + _ab2base64(iv) + ":" + _ab2base64(ciphertext);
  }

  const ieIdx = bejson_core_get_field_index(doc, "is_encrypted");
  if (ieIdx !== -1) newRow[ieIdx] = true;

  const newValues = doc.Values.map((r, i) => (i === recordIndex ? newRow : r));
  return _cloneWith(doc, { Values: newValues });
}

export async function decryptRecord(
  doc: BEJSONDocument,
  recordIndex: number,
  password: string
): Promise<BEJSONDocument> {
  _assertDoc(doc);
  _assertIndex(doc, recordIndex);

  const row = doc.Values[recordIndex];
  const newRow = [...row];

  for (let j = 0; j < newRow.length; j++) {
    const val = newRow[j];
    if (typeof val !== "string" || !val.startsWith("ENC:AES-GCM:")) continue;

    const parts = val.split(":");
    if (parts.length !== 5) continue;

    const salt = _base642ab(parts[2]);
    const iv = _base642ab(parts[3]);
    const ct = _base642ab(parts[4]);

    const key = await _getOrDeriveKey(password, salt);
    const decrypted = await crypto.subtle.decrypt({ name: "AES-GCM", iv: iv as BufferSource }, key, ct as BufferSource);
    newRow[j] = JSON.parse(new TextDecoder().decode(decrypted));
  }

  const ieIdx = bejson_core_get_field_index(doc, "is_encrypted");
  if (ieIdx !== -1) {
    newRow[ieIdx] = newRow.some((v, idx) => doc.Fields[idx].name !== "is_encrypted" && typeof v === "string" && v.startsWith("ENC:AES-GCM:"));
  }

  const newValues = doc.Values.map((r, i) => (i === recordIndex ? newRow : r));
  return _cloneWith(doc, { Values: newValues });
}

// ---------------------------------------------------------------------------
// Internal helpers
// ---------------------------------------------------------------------------

function _assertDoc(doc: BEJSONDocument): void {
  if (doc === null || doc === undefined) throw new BEJSONCoreError(BEJSON_CORE_CODES.NULL_DOCUMENT, "Document is null.");
}

/** 104-series row writers assume row[i] <-> Fields[i]; a 105-series row has a record_uuid slot they never write. */
function _assert104Series(doc: BEJSONDocument, fn: string): void {
  const v = doc.Format_Version as string;
  if (v === "105" || v === "105a") {
    throw new BEJSONCoreError(
      BEJSON_CORE_CODES.UNSUPPORTED_OPERATION,
      "E_FORMAT_UNSUPPORTED: " + fn + " is 104-series only, got " + v + ". Use the 105 writers (addRecord105, writeCell).");
  }
}

function _assertIndex(doc: BEJSONDocument, index: number): void {
  if (index < 0 || index >= doc.Values.length) throw new BEJSONCoreError(BEJSON_CORE_CODES.INDEX_OUT_OF_BOUNDS, "Index out of bounds.");
}

function _assertRowLength(doc: BEJSONDocument, values: BEJSONValue[]): void {
  if (values.length !== doc.Fields.length) throw new BEJSONCoreError(BEJSON_CORE_CODES.WRITE_LENGTH_MISMATCH, "Length mismatch.");
}

function _rowToObject(fields: BEJSONField[], row: BEJSONValue[]): Record<string, BEJSONValue> {
  const obj: Record<string, BEJSONValue> = {};
  for (let i = 0; i < fields.length; i++) obj[fields[i].name] = row[i];
  return obj;
}

function _cloneWith(doc: BEJSONDocument, overrides: Partial<BEJSONDocument>): BEJSONDocument {
  return Object.assign({}, doc, overrides);
}

export function coerceValue(value: any, fieldType: string): BEJSONValue {
  if (value === null) return null;
  if (value === undefined) {
    throw new BEJSONCoreError(BEJSON_CORE_CODES.WRITE_TYPE_MISMATCH, "Missing cell (undefined).");
  }
  if (fieldType === "string") {
    if (typeof value === "string") return value;
    throw new BEJSONCoreError(BEJSON_CORE_CODES.WRITE_TYPE_MISMATCH, "Expected string.");
  }
  if (fieldType === "integer") {
    if (typeof value === "number" && Number.isInteger(value)) return value;
    throw new BEJSONCoreError(BEJSON_CORE_CODES.WRITE_TYPE_MISMATCH, "Expected integer.");
  }
  if (fieldType === "number") {
    if (typeof value === "number" && Number.isFinite(value)) return value;
    throw new BEJSONCoreError(BEJSON_CORE_CODES.WRITE_TYPE_MISMATCH, "Expected finite number.");
  }
  if (fieldType === "boolean") {
    if (typeof value === "boolean") return value;
    throw new BEJSONCoreError(BEJSON_CORE_CODES.WRITE_TYPE_MISMATCH, "Expected boolean.");
  }
  if (fieldType === "array") {
    if (Array.isArray(value)) return value as BEJSONValue;
    throw new BEJSONCoreError(BEJSON_CORE_CODES.WRITE_TYPE_MISMATCH, "Expected array.");
  }
  if (fieldType === "object") {
    if (typeof value === "object" && !Array.isArray(value)) return value as BEJSONValue;
    throw new BEJSONCoreError(BEJSON_CORE_CODES.WRITE_TYPE_MISMATCH, "Expected object.");
  }
  return value as BEJSONValue;
}
function _coerceValue(value: any, fieldType: string): BEJSONValue {
  return coerceValue(value, fieldType);
}

// ===========================================================================
// CONVERGED 105SF SINGLE-FILE MULTI-ENTITY CORE ENGINE (Official Core: 105/105a/105SF)
// ===========================================================================
export interface SFFieldDef {
  name: string;
  type: "string" | "integer" | "number" | "boolean" | "array" | "object";
  field_uuid?: string;
  fk_target_entity?: string;
  fk_on_delete?: "restrict" | "cascade" | "null";
}

export interface SFDocument {
  Format: "BEJSON";
  Format_Version: "105SF";
  Format_Creator: "Elton Boehnen";
  Records_Type: string[];
  [key: string]: unknown;
}

export interface SFEntityFieldMap {
  by_name_row: Record<string, number>;
  by_col_type: Record<number, string>;
  by_uuid: Record<string, number>;
  row_width: number;
  fk_fields: Record<number, [string, string]>;
}

interface SFUuidIndex {
  countsKey: string;
  byEntity: Record<string, Set<string>>;
  allUuids: Set<string>;
}

export interface SFFieldMap {
  format_version: "105SF";
  by_entity: Record<string, SFEntityFieldMap>;
  by_uuid: Record<string, [string, number]>;
  reverse_fks: Record<string, Array<[string, number, string, string]>>;
  fingerprint: string;
  _uuid_index?: SFUuidIndex;
}

export class SFCoreError extends Error {
  public readonly code: number;
  constructor(message: string, code: number = E_CORE_INVALID_OPERATION) {
    super(`[${code}] ${message}`);
    this.name = "SFCoreError";
    this.code = code;
  }
}

export class SFCascadeCycleError extends SFCoreError {
  constructor(message: string) {
    super(message, E_MFDB_FK_CASCADE_CYCLE);
    this.name = "SFCascadeCycleError";
  }
}

const CACHE_KEY = "_bejson_field_map";

export function sfCoreSerialize(doc: SFDocument): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(doc)) {
    if (!k.startsWith("_") && !k.startsWith("*")) out[k] = v;
  }
  return out;
}

function sfFieldsFingerprint(doc: SFDocument): string {
  const entities = Array.isArray(doc.Records_Type) ? doc.Records_Type : [];
  const parts: string[] = [doc.Format_Version || ""];
  for (const ent of entities) {
    const fields = (doc[`Fields_${ent}`] as SFFieldDef[]) || [];
    parts.push(`${ent}:${fields.map((f) => `${f.name}|${f.field_uuid}|${f.fk_target_entity}|${f.fk_on_delete}`).join(",")}`);
  }
  return parts.join(";");
}

export function sfCoreGetFieldMap(doc: SFDocument): SFFieldMap {
  const fp = sfFieldsFingerprint(doc);
  const cached = doc[CACHE_KEY] as SFFieldMap | undefined;
  if (cached && cached.fingerprint === fp) return cached;

  const is105 = doc.Format_Version === "105SF";
  const rowOffset = is105 ? 1 : 0;
  const by_entity: Record<string, SFEntityFieldMap> = Object.create(null);
  const by_uuid: Record<string, [string, number]> = Object.create(null);
  const reverse_fks: Record<string, Array<[string, number, string, string]>> = Object.create(null);
  for (const ent of doc.Records_Type) reverse_fks[ent] = [];

  for (const ent of doc.Records_Type) {
    const fields = doc[`Fields_${ent}`] as SFFieldDef[];
    const by_name_row: Record<string, number> = Object.create(null);
    const by_col_type: Record<number, string> = Object.create(null);
    const ent_by_uuid: Record<string, number> = Object.create(null);
    const fk_fields: Record<number, [string, string]> = Object.create(null);
    for (let i = 0; i < fields.length; i++) {
      const f = fields[i];
      const col = i + rowOffset;
      by_name_row[f.name] = col;
      by_col_type[col] = f.type;
      if (is105) {
        if (f.field_uuid) {
          ent_by_uuid[f.field_uuid] = col;
          by_uuid[f.field_uuid] = [ent, col];
        }
        if (f.fk_target_entity !== undefined && f.fk_target_entity !== null) {
          if (!f.fk_on_delete || !SF_ALLOWED_FK_ACTIONS.has(f.fk_on_delete)) {
            throw new SFCoreError(
              `Field '${ent}.${f.name}' declares fk_target_entity with missing or invalid fk_on_delete '${String(f.fk_on_delete)}'.`,
              E_MFDB_FK_INVALID_ON_DELETE
            );
          }
          fk_fields[col] = [f.fk_target_entity, f.fk_on_delete];
          (reverse_fks[f.fk_target_entity] ||= []).push([ent, col, f.fk_on_delete, f.name]);
        }
      }
    }
    by_entity[ent] = { by_name_row, by_col_type, by_uuid: ent_by_uuid, row_width: fields.length + rowOffset, fk_fields };
  }
  const built: SFFieldMap = { format_version: doc.Format_Version, by_entity, by_uuid, reverse_fks, fingerprint: fp };
  doc[CACHE_KEY] = built;
  return built;
}

export function sfCoreFieldMapIsFresh(doc: SFDocument, fieldMap?: SFFieldMap): boolean {
  const target = fieldMap || (doc[CACHE_KEY] as SFFieldMap | undefined);
  return Boolean(target && target.fingerprint === sfFieldsFingerprint(doc));
}

export function sfCoreDefineField(
  name: string,
  fieldType: SFFieldDef["type"],
  opts: { format_version?: "105SF"; field_uuid?: string; fk_target_entity?: string; fk_on_delete?: "restrict" | "cascade" | "null" } = {}
): SFFieldDef {
  const fmt = opts.format_version || "105SF";
  if (!SUPPORTED_SF_VERSIONS.has(fmt)) throw new SFCoreError(`Unsupported SF version '${fmt}'.`, E_INVALID_VERSION);
  if (!name || name.startsWith("_") || (fmt === "105SF" && name === "record_uuid")) {
    throw new SFCoreError(`Invalid or reserved field name '${name}'.`, E_RESERVED_KEY_COLLISION);
  }
  if (!SF_ALLOWED_TYPES.has(fieldType)) throw new SFCoreError(`Unsupported field type '${fieldType}'.`, E_INVALID_FIELDS);
  const spec: SFFieldDef = { name, type: fieldType };
  if (false) {
    if (opts.field_uuid !== undefined) throw new SFCoreError("105SF fields forbid 'field_uuid'.", E_INVALID_FIELDS);
    if (opts.fk_target_entity !== undefined || opts.fk_on_delete !== undefined) {
      throw new SFCoreError("105SF fields forbid FK metadata.", E_MFDB_FK_INVALID_ON_DELETE);
    }
    return spec;
  }
  if (opts.field_uuid !== undefined && !isValidUuid4(opts.field_uuid)) {
    throw new SFCoreError(`Invalid UUIDv4 field_uuid '${opts.field_uuid}'.`, E_FIELD_INTEGRITY_MISMATCH);
  }
  spec.field_uuid = opts.field_uuid || nodeCrypto.randomUUID();
  if (opts.fk_target_entity) {
    if (fieldType !== "string") throw new SFCoreError(`FK field '${name}' must be 'string'.`, E_MFDB_FK_INVALID_ON_DELETE);
    const action = opts.fk_on_delete || "restrict";
    if (!SF_ALLOWED_FK_ACTIONS.has(action)) throw new SFCoreError(`Invalid fk_on_delete '${action}'.`, E_MFDB_FK_INVALID_ON_DELETE);
    spec.fk_target_entity = opts.fk_target_entity;
    spec.fk_on_delete = action;
  } else if (opts.fk_on_delete !== undefined) {
    throw new SFCoreError(`Field '${name}' declares fk_on_delete without fk_target_entity.`, E_MFDB_FK_INVALID_ON_DELETE);
  }
  return spec;
}

export function sfCoreCreateDocument(
  entities: Record<string, SFFieldDef[]>,
  opts: { format_version?: "105SF"; validate?: boolean } = {}
): SFDocument {
  const fmt = opts.format_version || "105SF";
  const entityNames = Object.keys(entities);
  if (entityNames.length < 2) throw new SFCoreError(`${fmt} requires at least 2 entities.`, E_INVALID_RECORDS_TYPE);
  for (const ent of entityNames) {
    if (!SF_ENTITY_NAME_RE.test(ent)) throw new SFCoreError(`Invalid entity '${ent}'.`, E_SF_INVALID_ENTITY_NAME);
  }
  const doc: SFDocument = { Format: "BEJSON", Format_Version: fmt, Format_Creator: "Elton Boehnen", Records_Type: entityNames };
  for (const ent of entityNames) {
    doc[`Fields_${ent}`] = entities[ent].map((f) => ({ ...f, field_uuid: f.field_uuid || nodeCrypto.randomUUID() }));
    doc[`Values_${ent}`] = [];
  }
  if (opts.validate !== false) {
    const res = validateSFDocument(doc);
    if (!res.valid) throw new SFCoreError(res.errors.map((e) => e.message).join("; "), res.errors[0].code);
  }
  sfCoreGetFieldMap(doc);
  return doc;
}

function getUuidIndex(doc: SFDocument, fmap: SFFieldMap): SFUuidIndex {
  const entities = doc.Records_Type;
  const countsKey = entities.map((e) => (doc[`Values_${e}`] as unknown[][]).length).join(",");
  if (fmap._uuid_index && fmap._uuid_index.countsKey === countsKey) return fmap._uuid_index;
  const byEntity: Record<string, Set<string>> = Object.create(null);
  const allUuids = new Set<string>();
  for (const ent of entities) {
    const s = new Set<string>();
    for (const r of doc[`Values_${ent}`] as unknown[][]) {
      if (r && r.length && typeof r[0] === "string") {
        s.add(r[0]);
        allUuids.add(r[0]);
      }
    }
    byEntity[ent] = s;
  }
  const built: SFUuidIndex = { countsKey, byEntity, allUuids };
  fmap._uuid_index = built;
  return built;
}

export function sfCoreAddRecord(
  doc: SFDocument,
  entity: string,
  record: Record<string, unknown>,
  opts: { record_uuid?: string; enforce_fk?: boolean } = {}
): string | number {
  const fmap = sfCoreGetFieldMap(doc);
  const entMeta = fmap.by_entity[entity];
  if (!entMeta) throw new SFCoreError(`Unknown entity '${entity}'.`, E_INVALID_RECORDS_TYPE);
  const is105 = fmap.format_version === "105SF";
  const enforceFk = opts.enforce_fk !== false;
  const row: unknown[] = new Array(entMeta.row_width).fill(null);

  let recId = "";
  let uuidIdx: SFUuidIndex | null = null;
  if (is105) {
    if (opts.record_uuid !== undefined && !isValidUuid4(opts.record_uuid)) {
      throw new SFCoreError(`Invalid UUIDv4 record_uuid '${opts.record_uuid}'.`, E_RECORD_NOT_FOUND);
    }
    recId = opts.record_uuid || nodeCrypto.randomUUID();
    uuidIdx = getUuidIndex(doc, fmap);
    if (uuidIdx.allUuids.has(recId)) throw new SFCoreError(`Duplicate record_uuid '${recId}'.`, E_SF_DUPLICATE_RECORD_UUID);
    row[0] = recId;
  }

  for (const [k, v] of Object.entries(record)) {
    const col = entMeta.by_name_row[k];
    if (col === undefined) throw new SFCoreError(`Unknown field '${k}' for '${entity}'.`, E_INVALID_FIELDS);
    const expectedType = entMeta.by_col_type[col];
    if (!matchesType(v, expectedType)) {
      throw new SFCoreError(`Type mismatch on '${entity}.${k}': expected ${expectedType}.`, E_TYPE_MISMATCH);
    }
    if (is105 && enforceFk && entMeta.fk_fields[col] && v !== null) {
      const [targetEnt] = entMeta.fk_fields[col];
      if (!(uuidIdx!.byEntity[targetEnt] && uuidIdx!.byEntity[targetEnt].has(String(v)))) {
        throw new SFCoreError(`Dangling FK '${String(v)}' -> '${targetEnt}'.`, E_MFDB_FK_UNRESOLVED);
      }
    }
    row[col] = v;
  }
  (doc[`Values_${entity}`] as unknown[][]).push(row);
  if (is105 && uuidIdx) {
    uuidIdx.allUuids.add(recId);
    uuidIdx.byEntity[entity].add(recId);
    uuidIdx.countsKey = doc.Records_Type.map((e) => (doc[`Values_${e}`] as unknown[][]).length).join(",");
  }
  return is105 ? recId : (doc[`Values_${entity}`] as unknown[][]).length - 1;
}

export function sfCoreGetRecords(
  doc: SFDocument,
  entity: string,
  predicate?: (item: Record<string, unknown>) => boolean
): Record<string, unknown>[] {
  const fmap = sfCoreGetFieldMap(doc);
  const entMeta = fmap.by_entity[entity];
  if (!entMeta) throw new SFCoreError(`Unknown entity '${entity}'.`, E_INVALID_RECORDS_TYPE);
  const is105 = fmap.format_version === "105SF";
  const out: Record<string, unknown>[] = [];
  for (const row of doc[`Values_${entity}`] as unknown[][]) {
    const item: Record<string, unknown> = is105 ? { record_uuid: row[0] } : {};
    for (const [colName, colIdx] of Object.entries(entMeta.by_name_row)) item[colName] = row[colIdx];
    if (!predicate || predicate(item)) out.push(item);
  }
  return out;
}

export function sfCoreGetByUuid(doc: SFDocument, entity: string, recordUuid: string): Record<string, unknown> | null {
  const fmap = sfCoreGetFieldMap(doc);
  if (fmap.format_version !== "105SF") throw new SFCoreError("sfCoreGetByUuid requires '105SF'.", E_INVALID_VERSION);
  const entMeta = fmap.by_entity[entity];
  if (!entMeta) throw new SFCoreError(`Unknown entity '${entity}'.`, E_INVALID_RECORDS_TYPE);
  for (const row of doc[`Values_${entity}`] as unknown[][]) {
    if (row[0] === recordUuid) {
      const item: Record<string, unknown> = { record_uuid: row[0] };
      for (const [colName, colIdx] of Object.entries(entMeta.by_name_row)) item[colName] = row[colIdx];
      return item;
    }
  }
  return null;
}

export function sfCoreUpdateRecord(
  doc: SFDocument,
  entity: string,
  recordUuid: string,
  updates: Record<string, unknown>,
  opts: { enforce_fk?: boolean } = {}
): boolean {
  const fmap = sfCoreGetFieldMap(doc);
  if (fmap.format_version !== "105SF") throw new SFCoreError("sfCoreUpdateRecord requires '105SF'.", E_INVALID_VERSION);
  const entMeta = fmap.by_entity[entity];
  if (!entMeta) throw new SFCoreError(`Unknown entity '${entity}'.`, E_INVALID_RECORDS_TYPE);
  const enforceFk = opts.enforce_fk !== false;
  const uuidIdx = enforceFk ? getUuidIndex(doc, fmap) : null;

  for (const [k, v] of Object.entries(updates)) {
    const col = entMeta.by_name_row[k];
    if (col === undefined) throw new SFCoreError(`Unknown field '${k}' for '${entity}'.`, E_INVALID_FIELDS);
    const expectedType = entMeta.by_col_type[col];
    if (!matchesType(v, expectedType)) {
      throw new SFCoreError(`Type mismatch on '${entity}.${k}': expected ${expectedType}.`, E_TYPE_MISMATCH);
    }
    if (enforceFk && entMeta.fk_fields[col] && v !== null) {
      const [targetEnt] = entMeta.fk_fields[col];
      if (!(uuidIdx!.byEntity[targetEnt] && uuidIdx!.byEntity[targetEnt].has(String(v)))) {
        throw new SFCoreError(`Dangling FK '${String(v)}' -> '${targetEnt}'.`, E_MFDB_FK_UNRESOLVED);
      }
    }
  }
  for (const row of doc[`Values_${entity}`] as unknown[][]) {
    if (row[0] === recordUuid) {
      for (const [k, v] of Object.entries(updates)) row[entMeta.by_name_row[k]] = v;
      return true;
    }
  }
  return false;
}

export function sfCoreDeleteRecord(
  doc: SFDocument,
  entity: string,
  recordUuid: string
): { deleted: Record<string, string[]>; nullified: Array<[string, string, string]> } {
  const fmap = sfCoreGetFieldMap(doc);
  if (fmap.format_version !== "105SF") throw new SFCoreError("sfCoreDeleteRecord requires '105SF'.", E_INVALID_VERSION);
  if (!fmap.by_entity[entity]) throw new SFCoreError(`Unknown entity '${entity}'.`, E_INVALID_RECORDS_TYPE);
  const rows = doc[`Values_${entity}`] as unknown[][];
  if (!rows.some((r) => r && r[0] === recordUuid)) throw new SFCoreError(`Record '${recordUuid}' not found.`, E_RECORD_NOT_FOUND);

  const keyOf = (e: string, u: string) => `${e}\u0000${u}`;
  const toDelete = new Map<string, [string, string]>();
  const toNullify: Array<[string, string, number, string]> = [];
  const pendingRestricts: Array<[string, string, string, string, string]> = [];
  const visiting = new Set<string>();

  const revRowsByEdge = new Map<string, Map<string, string[]>>();
  for (const edges of Object.values(fmap.reverse_fks)) {
    for (const [childEnt, colIdx] of edges) {
      const edgeKey = `${childEnt}\u0000${colIdx}`;
      if (!revRowsByEdge.has(edgeKey)) {
        const idxMap = new Map<string, string[]>();
        for (const crow of doc[`Values_${childEnt}`] as unknown[][]) {
          const fkVal = crow[colIdx];
          if (typeof fkVal === "string") {
            let bucket = idxMap.get(fkVal);
            if (!bucket) { bucket = []; idxMap.set(fkVal, bucket); }
            bucket.push(String(crow[0]));
          }
        }
        revRowsByEdge.set(edgeKey, idxMap);
      }
    }
  }

  const stack: Array<[number, string, string]> = [[0, entity, recordUuid]];
  while (stack.length > 0) {
    const [phase, curEnt, curUuid] = stack.pop()!;
    const k = keyOf(curEnt, curUuid);
    if (phase === 1) {
      visiting.delete(k);
      continue;
    }
    if (visiting.has(k)) throw new SFCascadeCycleError(`FK cascade cycle involving (${curEnt}, ${curUuid}).`);
    if (toDelete.has(k)) continue;
    visiting.add(k);
    toDelete.set(k, [curEnt, curUuid]);
    stack.push([1, curEnt, curUuid]);

    const cascadeChildren: Array<[string, string]> = [];
    for (const [childEnt, colIdx, action, fName] of fmap.reverse_fks[curEnt] || []) {
      const idxMap = revRowsByEdge.get(`${childEnt}\u0000${colIdx}`);
      const childUuids = idxMap ? (idxMap.get(curUuid) || []) : [];
      for (const childUuid of childUuids) {
        if (action === "restrict") {
          pendingRestricts.push([childEnt, childUuid, fName, curEnt, curUuid]);
        } else if (action === "cascade") {
          cascadeChildren.push([childEnt, childUuid]);
        } else if (action === "null") {
          toNullify.push([childEnt, childUuid, colIdx, fName]);
        } else {
          throw new SFCoreError(
            `Field '${childEnt}.${fName}' has invalid fk_on_delete '${String(action)}'.`,
            E_MFDB_FK_INVALID_ON_DELETE
          );
        }
      }
    }
    for (let i = cascadeChildren.length - 1; i >= 0; i--) {
      stack.push([0, cascadeChildren[i][0], cascadeChildren[i][1]]);
    }
  }

  for (const [childEnt, childUuid, fName] of pendingRestricts) {
    if (!toDelete.has(keyOf(childEnt, childUuid))) {
      throw new SFCoreError(`FK restrict violation on '${childEnt}.${fName}'.`, E_MFDB_FK_RESTRICT_VIOLATION);
    }
  }

  const deletedByEnt: Record<string, Set<string>> = Object.create(null);
  for (const [e, u] of toDelete.values()) (deletedByEnt[e] ||= new Set()).add(u);
  const nullIdx = new Map<string, Array<[number, string]>>();
  for (const [e, u, c, f] of toNullify) {
    if (!toDelete.has(keyOf(e, u))) {
      const list = nullIdx.get(keyOf(e, u)) || [];
      list.push([c, f]);
      nullIdx.set(keyOf(e, u), list);
    }
  }
  const appliedNulls: Array<[string, string, string]> = [];
  for (const ent of doc.Records_Type) {
    const delSet = deletedByEnt[ent];
    const kept: unknown[][] = [];
    for (const row of doc[`Values_${ent}`] as unknown[][]) {
      const ru = String(row[0]);
      if (delSet && delSet.has(ru)) continue;
      for (const [c, f] of nullIdx.get(keyOf(ent, ru)) || []) {
        row[c] = null;
        appliedNulls.push([ent, ru, f]);
      }
      kept.push(row);
    }
    doc[`Values_${ent}`] = kept;
  }
  const deleted: Record<string, string[]> = {};
  for (const [e, s] of Object.entries(deletedByEnt)) deleted[e] = [...s].sort();
  delete fmap._uuid_index;
  return { deleted, nullified: appliedNulls };
}

export function sfCoreLoadFile(filePath: string, opts: { validate?: boolean } = {}): SFDocument {
  const doc = JSON.parse(fs.readFileSync(filePath, "utf8")) as SFDocument;
  if (opts.validate !== false) {
    const res = validateSFDocument(doc, { persisted: true });
    if (!res.valid) throw new SFCoreError(res.errors.map((e) => e.message).join("; "), res.errors[0].code);
  }
  sfCoreGetFieldMap(doc);
  return doc;
}

export function sfCoreAtomicWrite(filePath: string, doc: SFDocument): void {
  const res = validateSFDocument(doc);
  if (!res.valid) throw new SFCoreError(res.errors.map((e) => e.message).join("; "), res.errors[0].code);
  const target = path.resolve(filePath);
  fs.mkdirSync(path.dirname(target), { recursive: true });
  const tmp = `${target}.${nodeCrypto.randomBytes(8).toString("hex")}.tmp`;
  try {
    fs.writeFileSync(tmp, JSON.stringify(sfCoreSerialize(doc), null, 2) + "\n", "utf8");
    fs.renameSync(tmp, target);
  } catch (err) {
    try { if (fs.existsSync(tmp)) fs.unlinkSync(tmp); } catch (_) {}
    throw err;
  }
}

export const bejson_core_create_105sf = sfCoreCreateDocument;
