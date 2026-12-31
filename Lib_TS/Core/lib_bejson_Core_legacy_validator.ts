// @bejson:mod id=legacy_validator deps=bejson_errors,bejson_types,bejson_validators
/**
 * Library:         lib_bejson_Core_legacy_validator.ts
 * Family:          Core
 * Description:     Legacy BEJSON 104db (DEPRECATED) and Nested BEJSON cell validator.
 *                  Maintained and debugged for legacy projects only. Do NOT start new
 *                  projects with 104db — use BEJSON 105SF or MFDB 1.40 instead.
 * Format_Scope:    104db (DEPRECATED) | Nested BEJSON (Legacy)
 * Version:         1.0.0
 * Release_Version: 350
 * Date:            2026-12-10
 * Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * Format_Creator:  Elton Boehnen
 * RELATIONAL_ID:   636a2c7f-e641-452d-b67e-661c543c0d1a
 * Module Purpose: Legacy BEJSON 104db (DEPRECATED) and Nested BEJSON cell validator.
 * Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
 */
import * as fs from "fs";
import {
  E_DUPLICATE_FIELD_NAME,
  E_INVALID_FIELDS,
  E_INVALID_FORMAT,
  E_INVALID_JSON,
  E_INVALID_RECORDS_TYPE,
  E_INVALID_VALUES,
  E_INVALID_VERSION,
  E_RECORD_LENGTH_MISMATCH,
  E_TYPE_MISMATCH,
} from "./lib_bejson_Core_bejson_errors";
import { validate104 } from "./lib_bejson_Core_bejson_validators";

export const LEGACY_104DB_DEPRECATION_NOTICE =
  "BEJSON 104db is OFFICIALLY DEPRECATED. It is debugged and maintained for legacy " +
  "projects only — do NOT start new projects with 104db. Use BEJSON 105SF (converged " +
  "in official BEJSON Core) or MFDB 1.40 (105a.mfdb.bejson) for all new development.";

export interface LegacyValidationIssue {
  code: number;
  message: string;
}

export interface LegacyValidationResult {
  valid: boolean;
  errors: LegacyValidationIssue[];
  warnings: string[];
}

export class LegacyValidationError extends Error {
  public readonly code: number;
  constructor(message: string, code: number = 1) {
    super(`[${code}] ${message}`);
    this.name = "LegacyValidationError";
    this.code = code;
  }
}

const _104DB_MANDATORY_KEYS = ["Format", "Format_Version", "Format_Creator", "Records_Type", "Fields", "Values"];
const _104DB_VALID_TYPES = new Set(["string", "integer", "number", "boolean", "array", "object"]);
const _104DB_IN_MEMORY_KEYS = new Set(["_bejson_field_map", "_bejson_field_map_fp"]);

function _matchesLegacyType(val: unknown, expected: string): boolean {
  if (val === null) return true;
  if (expected === "string") return typeof val === "string";
  if (expected === "boolean") return typeof val === "boolean";
  if (expected === "integer") return typeof val === "number" && Number.isInteger(val);
  if (expected === "number") return typeof val === "number" && Number.isFinite(val);
  if (expected === "array") return Array.isArray(val);
  if (expected === "object") return typeof val === "object" && val !== null && !Array.isArray(val);
  return false;
}

export function validate104db(doc: Record<string, unknown>, opts: { persisted?: boolean } = {}): LegacyValidationResult {
  const persisted = Boolean(opts.persisted);
  const errors: LegacyValidationIssue[] = [];
  const warnings: string[] = [LEGACY_104DB_DEPRECATION_NOTICE];

  if (!doc || typeof doc !== "object" || Array.isArray(doc)) {
    errors.push({ code: E_INVALID_JSON, message: "104db document must be a JSON object." });
    return { valid: false, errors, warnings };
  }

  for (const k of _104DB_MANDATORY_KEYS) {
    if (!(k in doc)) {
      errors.push({ code: 3, message: `Missing mandatory 104db key: ${k}` });
    }
  }
  if (errors.length > 0) return { valid: false, errors, warnings };

  if (persisted) {
    for (const k of _104DB_IN_MEMORY_KEYS) {
      if (k in doc) {
        errors.push({ code: 16, message: `In-memory cache key '${k}' must be stripped before persisting 104db.` });
      }
    }
  }

  if (doc.Format !== "BEJSON") {
    errors.push({ code: E_INVALID_FORMAT, message: `Expected Format="BEJSON", got ${JSON.stringify(doc.Format)}` });
  }
  if (doc.Format_Version !== "104db") {
    errors.push({ code: E_INVALID_VERSION, message: `Expected Format_Version="104db", got ${JSON.stringify(doc.Format_Version)}` });
  }
  if (typeof doc.Format_Creator !== "string" || !doc.Format_Creator.trim()) {
    errors.push({ code: E_INVALID_FORMAT, message: "Format_Creator must be a non-empty string." });
  }
  if (!Array.isArray(doc.Records_Type) || doc.Records_Type.length < 1) {
    errors.push({ code: E_INVALID_RECORDS_TYPE, message: "104db Records_Type must be a non-empty array of entity names." });
    return { valid: false, errors, warnings };
  }
  const declared = new Set<string>(doc.Records_Type as string[]);
  if (declared.size !== doc.Records_Type.length) {
    errors.push({ code: E_INVALID_RECORDS_TYPE, message: "104db Records_Type contains duplicate entity names." });
  }

  const fields = doc.Fields as Array<Record<string, unknown>>;
  if (!Array.isArray(fields) || fields.length < 1) {
    errors.push({ code: E_INVALID_FIELDS, message: "104db Fields must be a non-empty array." });
    return { valid: false, errors, warnings };
  }
  if (fields[0]?.name !== "Record_Type_Parent" || fields[0]?.type !== "string") {
    errors.push({ code: E_INVALID_FIELDS, message: '104db Fields[0] must be { name: "Record_Type_Parent", type: "string" }.' });
  }

  const seenNames = new Set<string>();
  for (let i = 0; i < fields.length; i++) {
    const f = fields[i];
    if (!f || typeof f !== "object" || Array.isArray(f)) {
      errors.push({ code: E_INVALID_FIELDS, message: `Fields[${i}] must be an object.` });
      continue;
    }
    if (typeof f.name !== "string" || !f.name.trim()) {
      errors.push({ code: E_INVALID_FIELDS, message: `Fields[${i}].name must be a non-empty string.` });
    } else if (seenNames.has(f.name)) {
      errors.push({ code: E_DUPLICATE_FIELD_NAME, message: `Duplicate 104db field name: ${f.name}` });
    } else {
      seenNames.add(f.name);
    }
    if (typeof f.type !== "string" || !_104DB_VALID_TYPES.has(f.type)) {
      errors.push({ code: E_INVALID_FIELDS, message: `Fields[${i}].type invalid: ${JSON.stringify(f.type)}` });
    }
  }

  const values = doc.Values as unknown[];
  if (!Array.isArray(values)) {
    errors.push({ code: E_INVALID_VALUES, message: "104db Values must be an array of rows." });
    return { valid: false, errors, warnings };
  }

  for (let r = 0; r < values.length; r++) {
    const row = values[r];
    if (!Array.isArray(row)) {
      errors.push({ code: E_INVALID_VALUES, message: `Values[${r}] must be an array.` });
      continue;
    }
    if (row.length !== fields.length) {
      errors.push({ code: E_RECORD_LENGTH_MISMATCH, message: `Values[${r}] length ${row.length} != Fields length ${fields.length}.` });
      continue;
    }
    if (typeof row[0] !== "string" || !declared.has(row[0])) {
      errors.push({ code: E_INVALID_RECORDS_TYPE, message: `Values[${r}][0] Record_Type_Parent undeclared: ${JSON.stringify(row[0])}` });
    }
    for (let c = 0; c < fields.length; c++) {
      const ftype = fields[c]?.type as string;
      if (_104DB_VALID_TYPES.has(ftype) && !_matchesLegacyType(row[c], ftype)) {
        errors.push({ code: E_TYPE_MISMATCH, message: `Values[${r}][${c}] expected ${ftype}.` });
      }
    }
  }

  return { valid: errors.length === 0, errors, warnings };
}

export function validate104dbString(jsonString: string, opts: { persisted?: boolean } = {}): LegacyValidationResult {
  try {
    const doc = JSON.parse(jsonString) as Record<string, unknown>;
    return validate104db(doc, { persisted: opts.persisted !== undefined ? opts.persisted : true });
  } catch (e: unknown) {
    return {
      valid: false,
      errors: [{ code: E_INVALID_JSON, message: `Invalid JSON: ${String(e)}` }],
      warnings: [LEGACY_104DB_DEPRECATION_NOTICE],
    };
  }
}

export function validate104dbFile(filePath: string): LegacyValidationResult {
  const raw = fs.readFileSync(filePath, "utf8");
  return validate104dbString(raw, { persisted: true });
}

export function validateNestedCell(doc: unknown): LegacyValidationResult {
  const res = validate104(doc as Record<string, unknown>);
  return {
    valid: res.valid,
    errors: (res.errors || []).map(e => ({ code: Number(e.code) || 130, message: e.message })),
    warnings: (res.warnings || []).map(w => w.message),
  };
}
