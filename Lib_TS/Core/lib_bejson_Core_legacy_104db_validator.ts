// @bejson:mod id=legacy_104db_validator deps=bejson_errors,bejson_types,bejson_validator
/**
 * Library:        lib_bejson_Core_legacy_104db_validator.ts
 * Family:         Core
 * Description:    Isolated validator for BEJSON 104db / 105db (prepped for deprecation in favor of 105SF).
 * Format_Scope:   104db | 105db (isolated; deprecation-ready)
 * Version:        1.0.0
 * Release_Version: 310
 * Date:           2026-12-06
 * Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * Format_Creator: Elton Boehnen
 * RELATIONAL_ID:  a07c4e86-1f9b-4d37-8a80-7e4b0d2f6a87
 */
import {
  E_INVALID_FORMAT,
  E_INVALID_FORMAT_CREATOR,
  E_INVALID_JSON,
  E_INVALID_RECORD_TYPE_PARENT,
  E_INVALID_RECORDS_TYPE,
  E_INVALID_VERSION,
  E_RECORD_LENGTH_MISMATCH,
} from "./lib_bejson_Core_bejson_errors";

export interface LegacyDBValidationResult {
  valid: boolean;
  format_version: string | null;
  errors: Array<{ code: number; message: string }>;
}

export const SUPPORTED_LEGACY_DB_VERSIONS = new Set(["104db", "105db"]);

export function legacyDbRowCol(version: string, fieldIdx: number): number {
  return version === "105db" ? (fieldIdx === 0 ? 0 : fieldIdx + 1) : fieldIdx;
}

export function validateLegacyDBDocument(doc: unknown): LegacyDBValidationResult {
  const errors: Array<{ code: number; message: string }> = [];
  if (typeof doc !== "object" || doc === null || Array.isArray(doc)) {
    return { valid: false, format_version: null, errors: [{ code: E_INVALID_JSON, message: "Root must be object." }] };
  }
  const o = doc as Record<string, unknown>;
  const ver = typeof o.Format_Version === "string" ? o.Format_Version : null;
  if (!ver || !SUPPORTED_LEGACY_DB_VERSIONS.has(ver)) {
    return { valid: false, format_version: ver, errors: [{ code: E_INVALID_VERSION, message: `Unsupported DB version '${String(ver)}'.` }] };
  }
  if (o.Format !== "BEJSON") errors.push({ code: E_INVALID_FORMAT, message: "Format must equal 'BEJSON'." });
  if (o.Format_Creator !== "Elton Boehnen") errors.push({ code: E_INVALID_FORMAT_CREATOR, message: "Invalid Format_Creator." });
  const rt = o.Records_Type;
  if (!Array.isArray(rt) || rt.length < 2) errors.push({ code: E_INVALID_RECORDS_TYPE, message: `${ver} requires 2+ Records_Type.` });
  const fields = o.Fields as Array<Record<string, unknown>> | undefined;
  if (!Array.isArray(fields) || fields.length === 0 || fields[0].name !== "Record_Type_Parent") {
    errors.push({ code: E_INVALID_RECORD_TYPE_PARENT, message: `${ver} Fields[0] must be 'Record_Type_Parent'.` });
  }
  const expectedLen = (Array.isArray(fields) ? fields.length : 0) + (ver === "105db" ? 1 : 0);
  for (let i = 0; i < (Array.isArray(o.Values) ? o.Values.length : 0); i++) {
    const row = (o.Values as unknown[][])[i];
    if (!Array.isArray(row) || row.length !== expectedLen) {
      errors.push({ code: E_RECORD_LENGTH_MISMATCH, message: `Row ${i} length mismatch.` });
    }
  }
  return { valid: errors.length === 0, format_version: ver, errors };
}
