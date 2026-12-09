// @bejson:mod id=sf_validator deps=bejson_errors,bejson_types
/**
 * Library:        lib_bejson_Core_sf_validator.ts
 * Family:         Core
 * Description:    Single-File Multi-Entity (BEJSON 104SF / 105SF) structural, UUIDv4,
 *                 and cross-entity FK referential integrity validator (4-way parity with PY/JS/SH).
 * Format_Scope:   104SF | 105SF
 * Version:        1.2.0
 * Release_Version: 310
 * Date:           2026-12-06
 * Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * Format_Creator: Elton Boehnen
 * RELATIONAL_ID:  f13d3af9-9fc7-4453-815a-942cd02e0d42
 */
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
export const SUPPORTED_SF_VERSIONS = new Set(["104SF", "105SF"]);
export const SF_ENTITY_NAME_RE = /^[A-Za-z][A-Za-z0-9_]*$/;
const UUID_V4_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;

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
    addErr(E_INVALID_VERSION, `SF validator requires Format_Version 104SF or 105SF, got '${String(obj.Format_Version)}'.`);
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
          addErr(E_INVALID_FIELDS, `104SF field '${ent}.${fName}' forbids 105SF-only 'field_uuid'.`, { entity: ent, field_name: fName });
        }
        if ((fDef.fk_target_entity !== undefined && fDef.fk_target_entity !== null) || (fDef.fk_on_delete !== undefined && fDef.fk_on_delete !== null)) {
          addErr(E_MFDB_FK_INVALID_ON_DELETE, `104SF field '${ent}.${fName}' forbids 105SF-only FK metadata.`, { entity: ent, field_name: fName });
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
