// @bejson:mod id=mfdb_validators deps=bejson_chunking,bejson_field_map,bejson_types,bejson_validators
/**
 * Library:        lib_bejson_Core_mfdb_validators.ts
 * Family:         Core
 * Description:    Bidirectional path and manifest-entity relationship validator.
 *                 Also owns mfdb140-package validation (isMfdb140Package,
 *                 validateMfdb132Package, detectMfdbInChunk) — relocated here
 *                 from lib_bejson_Core_bejson_chunking.ts, which should only
 *                 own packaging/IO, not validation logic. See changelog note
 *                 dated 2026-07-13.
 * Version:        2.4.1
 * Date:           2026-10-30
 * Author:         Elton Boehnen
 * Contact:        boehnenelton2024@gmail.com | boehnenelton2024.pages.dev | github.com/boehnenelton
 * Format_Creator: Elton Boehnen
 * RELATIONAL_ID:  dcf14951-bf48-4676-b3b6-ec69cceda659
 * Release_Version: 350
 *
 * Changelog:
 *   2.4.0 - 2026-10-30: Network_Role validation; empty entity_name/file_path rejected (41); path-escape check; explicit fk_on_delete:null is invalid (parity with PY/JS).  Absolute paths escape the root; root-escaping Parent_Hierarchy reports [38] only; orphan reports [37] when resolvedPaths is supplied.
 *   2.3.0 - MFDB spec Level 1-3 enforced (port of Python mfdb_validator 2.4.0): bidirectional manifest<->entity is a
 *           hard error [38] (manifestRelativePath option); entity Format_Version may be 104 or 105 only;
 *           discoverRole classifies 105 entities. record_count drift stays a warning.
 *   2.2.0 - Phase 6 TS port: checkReferentialIntegrity() -- standalone,
 *           read-only, whole-database FK audit for 105-series entities,
 *           wired into validateDatabase() as an additional check alongside
 *           the pre-existing _checkFKResolution() (additive, not a
 *           replacement -- that one validates field-NAME conventions,
 *           this one validates actual row VALUES against a declared
 *           fk_target_entity). Pure function, same Map<file_path, doc>
 *           contract validateDatabase already uses -- no disk I/O.
 * Module Purpose: Bidirectional path and manifest-entity relationship validator.
 * Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
 */

import { bejson_core_get_field_index as _fmIndex } from "./lib_bejson_Core_bejson_field_map";
import {
  BEJSONDocument,
  BEJSONValue,
  MFDBManifestRecord,
  MFDBDatabaseMeta,
  MFDBFileRole,
  ValidationResult,
  MFDBValidationError,
  MFDB_VALIDATION_CODES as E,
  MFDB_CORE_CODES,
} from "./lib_bejson_Core_bejson_types";
import { validateDocument as validateBEJSON } from "./lib_bejson_Core_bejson_validators";
import { _emitError, _emitWarning, _makeResult } from "./lib_bejson_Core_bejson_validators";

// ---------------------------------------------------------------------------
// Discovery algorithm
// ---------------------------------------------------------------------------

export function discoverRole(doc: unknown, filename: string): MFDBFileRole {
  if (doc === null || doc === undefined || typeof doc !== "object" || Array.isArray(doc)) {
    return "standalone";
  }
  const d = doc as BEJSONDocument;
  if ((d.Format_Version === "104a" || d.Format_Version === "105a") && filename.endsWith(".mfdb.bejson")) {
    return "manifest";
  }
  if ((d.Format_Version === "104" || d.Format_Version === "104a" || d.Format_Version === "105" || d.Format_Version === "105a") && "Parent_Hierarchy" in d) {
    return "entity";
  }
  return "standalone";
}

// ---------------------------------------------------------------------------
// Level 1 — Manifest validation
// ---------------------------------------------------------------------------

export const VALID_NETWORK_ROLES = ["Master", "Slave", "Standalone"] as const;

export function validateManifest(
  doc: unknown,
  options: {
    
    resolvedPaths?: Set<string>;
  } = {}
): ValidationResult {
  const r = _makeResult();

  // Must be valid BEJSON 105a
  const bejsonResult = validateBEJSON(doc);
  if (!bejsonResult.valid) {
    for (const e of bejsonResult.errors) {
      _emitError(r, e.code, "[BEJSON] " + e.message, e.field, e.recordIndex);
    }
    return r;
  }

  const manifest = doc as BEJSONDocument;

  if (manifest.Format_Version !== "104a" && manifest.Format_Version !== "105a") {
    _emitError(r, E.NOT_A_MANIFEST, "Manifest must be Format_Version \"104a\" or \"105a\", got \"" + manifest.Format_Version + "\".");
    return r;
  }

  // Records_Type must be exactly ["mfdb"]
  if (
    !Array.isArray(manifest.Records_Type) ||
    manifest.Records_Type.length !== 1 ||
    manifest.Records_Type[0] !== "mfdb"
  ) {
    _emitError(r, E.MANIFEST_RECORDS_TYPE_INVALID, "Manifest Records_Type must be exactly [\"mfdb\"].", "Records_Type");
  }

  // Required custom headers
  if (typeof manifest["MFDB_Version"] !== "string" || (manifest["MFDB_Version"] as string).trim() === "") {
    _emitError(r, MFDB_CORE_CODES.INVALID_MFDB_VERSION,
      "Manifest is missing required header MFDB_Version.", "MFDB_Version");
  }
  if (typeof manifest["DB_Name"] !== "string" || (manifest["DB_Name"] as string).trim() === "") {
    _emitError(r, MFDB_CORE_CODES.MISSING_DB_NAME,
      "Manifest is missing required header DB_Name.", "DB_Name");
  }

  // Optional Network_Role header validation (Master | Slave | Standalone)
  if (manifest["Network_Role"] !== undefined && manifest["Network_Role"] !== null) {
    if (
      typeof manifest["Network_Role"] !== "string" ||
      !(VALID_NETWORK_ROLES as readonly string[]).includes(manifest["Network_Role"])
    ) {
      _emitError(
        r,
        E.NOT_A_MANIFEST,
        "[" + E.NOT_A_MANIFEST + "] Invalid Network_Role: " + JSON.stringify(manifest["Network_Role"]) +
        " (must be one of " + JSON.stringify(VALID_NETWORK_ROLES) + ").",
        "Network_Role"
      );
    }
  }

  // entity_name and file_path field presence
  const fieldNames = manifest.Fields.map((f) => f.name);
  if (!fieldNames.includes("entity_name")) {
    _emitError(r, E.MISSING_REQUIRED_MANIFEST_FIELD, "Manifest Fields must include \"entity_name\".", "entity_name");
  }
  if (!fieldNames.includes("file_path")) {
    _emitError(r, E.MISSING_REQUIRED_MANIFEST_FIELD, "Manifest Fields must include \"file_path\".", "file_path");
  }

  if (!r.valid) return r; // can't proceed without required fields

  const off = manifest.Format_Version === "105a" ? 1 : 0;
  const enIdx = fieldNames.indexOf("entity_name") + off;
  const fpIdx = fieldNames.indexOf("file_path") + off;

  const seenNames = new Set<string>();
  const seenPaths = new Set<string>();

  for (let i = 0; i < manifest.Values.length; i++) {
    const row = manifest.Values[i];

    const entityName = row[enIdx];
    const filePath = row[fpIdx];

    // Null / empty checks
    if (entityName === null || entityName === "") {
      _emitError(r, E.NULL_IN_REQUIRED_MANIFEST_FIELD,
        "Values[" + i + "].entity_name must not be null or empty.", "entity_name", i);
    }
    if (filePath === null || filePath === "") {
      _emitError(r, E.NULL_IN_REQUIRED_MANIFEST_FIELD,
        "Values[" + i + "].file_path must not be null or empty.", "file_path", i);
    }

    // Uniqueness
    if (typeof entityName === "string" && entityName !== "") {
      if (seenNames.has(entityName)) {
        _emitError(r, E.DUPLICATE_ENTRY,
          "Duplicate entity_name: \"" + entityName + "\".", "entity_name", i);
      } else {
        seenNames.add(entityName);
      }
    }
    if (typeof filePath === "string" && filePath !== "") {
      if (seenPaths.has(filePath)) {
        _emitError(r, E.DUPLICATE_ENTRY,
          "Duplicate file_path: \"" + filePath + "\".", "file_path", i);
      } else {
        seenPaths.add(filePath);
      }

      if (_escapesRoot(filePath, 0)) {
        _emitError(r, E.ENTITY_FILE_NOT_FOUND,
          "[" + E.ENTITY_FILE_NOT_FOUND + "] Path escapes root: \"" + filePath + "\".", "file_path", i);
      }

      // File existence (optional — caller must provide resolvedPaths)
      if (options.resolvedPaths && !options.resolvedPaths.has(filePath)) {
        _emitError(r, E.ENTITY_FILE_NOT_FOUND,
          "file_path \"" + filePath + "\" does not exist on disk.", "file_path", i);
      }
    }
  }

  return r;
}

// ---------------------------------------------------------------------------
// Level 2 — Entity file validation
// ---------------------------------------------------------------------------

export interface EntityValidationOptions {
  
  expectedEntityName: string;
  
  expectedParentHierarchy?: string;
  
  manifestRelativePath?: string;
  
  entityRelativePath?: string;

  /** Relative paths known to exist on disk (same set validateManifest uses). With it, a Parent_Hierarchy target that
   *  is not the manifest and not in this set is reported as [37] (orphan) instead of [38]. */
  resolvedPaths?: Set<string>;
}

export function validateEntityFile(
  doc: unknown,
  options: EntityValidationOptions
): ValidationResult {
  const r = _makeResult();

  // Must be valid BEJSON 104
  const bejsonResult = validateBEJSON(doc);
  if (!bejsonResult.valid) {
    for (const e of bejsonResult.errors) {
      _emitError(r, e.code, "[BEJSON] " + e.message, e.field, e.recordIndex);
    }
    return r;
  }

  const entity = doc as BEJSONDocument;

  if (entity.Format_Version !== "104" && entity.Format_Version !== "105") {
    _emitError(r, E.NOT_AN_ENTITY, "Entity file must be Format_Version \"104\" or \"105\", got \"" + entity.Format_Version + "\".");
    return r;
  }

  // Parent_Hierarchy required
  if (!("Parent_Hierarchy" in entity) || entity.Parent_Hierarchy === undefined || entity.Parent_Hierarchy === null) {
    _emitError(r, E.MISSING_PARENT_HIERARCHY, "Entity file must contain Parent_Hierarchy key.", "Parent_Hierarchy");
  } else if (typeof entity.Parent_Hierarchy !== "string" || entity.Parent_Hierarchy.trim() === "") {
    _emitError(r, E.MISSING_PARENT_HIERARCHY, "Parent_Hierarchy must be a non-empty string.", "Parent_Hierarchy");
  }

  // Records_Type must be exactly one string
  if (!Array.isArray(entity.Records_Type) || entity.Records_Type.length !== 1) {
    _emitError(r, E.NOT_AN_ENTITY, "Entity file Records_Type must contain exactly one entry.", "Records_Type");
    return r;
  }

  // Records_Type[0] must match the registered entity_name (case-sensitive)
  const actualName = entity.Records_Type[0];
  if (actualName !== options.expectedEntityName) {
    _emitError(r, E.ENTITY_NAME_MISMATCH,
      "Entity file Records_Type[0] is \"" + actualName + "\" but manifest expects \"" + options.expectedEntityName + "\".",
      "Records_Type");
  }

  // Parent_Hierarchy path check (if caller provided expected value)
  if (
    options.expectedParentHierarchy !== undefined &&
    typeof entity.Parent_Hierarchy === "string" &&
    entity.Parent_Hierarchy !== options.expectedParentHierarchy
  ) {
    _emitError(r, E.MANIFEST_FILE_NOT_FOUND,
      "Parent_Hierarchy \"" + entity.Parent_Hierarchy + "\" does not match expected \"" + options.expectedParentHierarchy + "\".",
      "Parent_Hierarchy");
  }

  // Bidirectional check (hard error, code 38): Parent_Hierarchy is relative to the entity file's own
  // directory; resolved against entityRelativePath it must land on the manifest. With manifestRelativePath
  // the match is exact; without it the target must be a root-level "*.mfdb.bejson".
  if (options.entityRelativePath !== undefined && typeof entity.Parent_Hierarchy === "string") {
    const resolvedPh = _posixResolve(options.entityRelativePath, entity.Parent_Hierarchy);
    const manifestRel = options.manifestRelativePath;
    const lands = manifestRel !== undefined
      ? resolvedPh === _posixResolve("x", manifestRel).replace(/^\.\//, "")
      : (resolvedPh.indexOf("/") === -1 && /\.mfdb\.bejson$/.test(resolvedPh));
    const phStr = entity.Parent_Hierarchy as string;
    const phEscapes = _escapesRoot(phStr, Math.max(options.entityRelativePath.replace(/\\/g, "/").split("/").filter((x) => x !== "" && x !== ".").length - 1, 0));
    if (!lands && !phEscapes && options.resolvedPaths !== undefined && !options.resolvedPaths.has(resolvedPh)) {
      _emitError(r, E.MANIFEST_FILE_NOT_FOUND,
        "[" + E.MANIFEST_FILE_NOT_FOUND + "] Manifest not found at \"" + resolvedPh + "\" (orphan entity).", "Parent_Hierarchy");
    } else if (!lands || phEscapes) {
      _emitError(r, E.BIDIRECTIONAL_PATH_FAILED,
        "[" + E.BIDIRECTIONAL_PATH_FAILED + "] Bidirectional check failed: Parent_Hierarchy \"" + entity.Parent_Hierarchy +
        "\" from \"" + options.entityRelativePath + "\" resolves to \"" + resolvedPh + "\", which is not the manifest" +
        (manifestRel !== undefined ? " \"" + manifestRel + "\"" : "") + ".",
        "Parent_Hierarchy");
    }
  }

  // No path escaping. With entityRelativePath the escape is reported above as [38]; without it (standalone call)
  // it is reported here, coded 38 as well (it cannot be the listing manifest).
  if (typeof entity.Parent_Hierarchy === "string" && options.entityRelativePath === undefined) {
    if (_escapesRoot(entity.Parent_Hierarchy, 1)) {
      _emitError(r, E.BIDIRECTIONAL_PATH_FAILED,
        "[" + E.BIDIRECTIONAL_PATH_FAILED + "] Parent_Hierarchy must not escape the database root directory.", "Parent_Hierarchy");
    }
  }

  return r;
}

// ---------------------------------------------------------------------------
// Level 3 — Database-wide validation
// ---------------------------------------------------------------------------

export interface DatabaseValidationOptions {
  
  strict?: boolean;
  
  resolvedPaths?: Set<string>;

  /** Manifest path relative to the DB root (default: any root-level *.mfdb.bejson). */
  manifestRelativePath?: string;
}

export function validateDatabase(
  manifest: unknown,
  entityDocs: Map<string, unknown>,
  options: DatabaseValidationOptions = {}
): ValidationResult {
  const r = _makeResult();

  // Level 1
  const l1 = validateManifest(manifest, { resolvedPaths: options.resolvedPaths });
  for (const e of l1.errors) _emitError(r, e.code, "[L1] " + e.message, e.field, e.recordIndex);
  for (const w of l1.warnings) _emitWarning(r, w.code, "[L1] " + w.message, w.field, w.recordIndex);
  if (!r.valid) return r;

  const manifestDoc = manifest as BEJSONDocument;
  const records = decodeManifestRecords(manifestDoc);

  // Level 2 — per entity
  for (const record of records) {
    const entityDoc = entityDocs.get(record.file_path);
    if (!entityDoc) {
      _emitError(r, E.ENTITY_FILE_NOT_FOUND,
        "[L2] Entity document not provided for file_path \"" + record.file_path + "\".", "file_path");
      continue;
    }

    const l2 = validateEntityFile(entityDoc, {
      expectedEntityName: record.entity_name,
      entityRelativePath: record.file_path,
      manifestRelativePath: options.manifestRelativePath,
      resolvedPaths: options.resolvedPaths,
    });
    for (const e of l2.errors) _emitError(r, e.code, "[L2:" + record.entity_name + "] " + e.message, e.field, e.recordIndex);
    for (const w of l2.warnings) _emitWarning(r, w.code, "[L2:" + record.entity_name + "] " + w.message, w.field, w.recordIndex);
  }

  // Level 3 — record_count advisory check + FK resolution (warnings only unless strict)
  // FIX (N3): was gated behind `if (r.valid)`, so a single L2 structural
  // error suppressed all L3 record-count/FK findings for that manifest -
  // fixing the L2 error made previously-hidden L3 issues surface on the
  // next validate, giving a false "everything else is fine" impression
  // while L2 errors existed. Now runs unconditionally. This is safe
  // without any extra suppression logic: `valid` starts true (_makeResult)
  // and _err()/_warn() only ever push it false, never back to true, so
  // running L3 after an L1/L2 failure can only add more findings - it can
  // never mask or reverse an already-invalid result.
  _checkRecordCounts(manifestDoc, records, entityDocs, r);
  _checkFKResolution(records, entityDocs, options.strict === true, r);

  // 105-series declarative FK check (Phase 6). Additive to _checkFKResolution
  // above, not a replacement -- that check validates FIELD NAMES against the
  // manifest's primary_key convention (any "*_fk" field), this one validates
  // actual ROW VALUES against a field's declared fk_target_entity/
  // fk_on_delete. A field can satisfy the naming convention and still hold
  // an orphaned value; only this check catches that. No-op entirely for any
  // entity that isn't 105-series or declares no fk_target_entity.
  for (const err of checkReferentialIntegrity(manifestDoc, entityDocs)) {
    _emitError(r, err.code, "[L3-FK] " + err.detail, err.entity);
  }

  return r;
}

// ---------------------------------------------------------------------------
// Phase 6 -- 105-series MFDB Referential Integrity (standalone audit)
// ---------------------------------------------------------------------------

export interface RefIntegrityFinding {
  code: number;
  entity: string;
  detail: string;
}

/**
 * Standalone, read-only, whole-database FK audit for 105-series entities.
 * Pure function -- takes the manifest and a Map of already-loaded entity
 * documents (matching validateDatabase's existing contract exactly; no
 * disk I/O anywhere in this file). Can be called independent of
 * validateDatabase, the same way Python's mfdb_validator_check_
 * referential_integrity() can be run standalone regardless of the
 * Ref_Integrity switch. 104/105a/105SF entities are never inspected --
 * only 105-series can declare fk_target_entity.
 */
export function checkReferentialIntegrity(
  manifest: unknown,
  entityDocs: Map<string, unknown>
): RefIntegrityFinding[] {
  const findings: RefIntegrityFinding[] = [];
  const manifestDoc = manifest as BEJSONDocument;
  let records: MFDBManifestRecord[];
  try {
    records = decodeManifestRecords(manifestDoc);
  } catch {
    return findings; // not a valid manifest -- validateManifest (L1) already reports this
  }
  const knownEntities = new Set(records.map((r) => r.entity_name));

  const docsByName = new Map<string, BEJSONDocument>();
  for (const rec of records) {
    if (!entityDocs.has(rec.file_path)) {
      findings.push({
        code: E.ENTITY_FILE_NOT_FOUND,
        entity: rec.entity_name,
        detail: `${rec.entity_name}: entity not loaded (${rec.file_path})`,
      });
      continue;
    }
    const doc = entityDocs.get(rec.file_path) as BEJSONDocument | undefined;
    if (doc) docsByName.set(rec.entity_name, doc);
  }

  for (const [entityName, doc] of docsByName) {
    if (!_is105Series(doc.Format_Version)) continue;

    const fkFields = doc.Fields.filter((f) => f.fk_target_entity);
    if (fkFields.length === 0) continue;

    const uuidCol = 0;
    const fieldNames = doc.Fields.map((f) => f.name);

    for (const fkField of fkFields) {
      const target = fkField.fk_target_entity as string;
      const onDelete = fkField.fk_on_delete === undefined ? "restrict" : fkField.fk_on_delete; // explicit null is invalid (parity with Python/JS)

      if (!["restrict", "cascade", "null"].includes(onDelete as string)) {
        findings.push({
          code: E.FK_INVALID_ON_DELETE, entity: entityName,
          detail: `${entityName}.${fkField.name}: fk_on_delete=${JSON.stringify(onDelete)} is not restrict/cascade/null`,
        });
        continue;
      }
      if (!knownEntities.has(target)) {
        findings.push({
          code: E.FK_TARGET_ENTITY_UNKNOWN, entity: entityName,
          detail: `${entityName}.${fkField.name}: fk_target_entity ${JSON.stringify(target)} is not registered in this manifest`,
        });
        continue;
      }
      const targetDoc = docsByName.get(target);
      if (!targetDoc || !_is105Series(targetDoc.Format_Version)) {
        findings.push({
          code: E.FK_TARGET_ENTITY_UNKNOWN, entity: entityName,
          detail: `${entityName}.${fkField.name}: target entity ${JSON.stringify(target)} is not a 105-series entity`,
        });
        continue;
      }

      const targetUuidCol = 0;
      const targetUuids = new Set(targetDoc.Values.map((row) => row[targetUuidCol]));

      const col = fieldNames.indexOf(fkField.name);
      if (col === -1) continue;
      // 105: Fields[0] is Record_Type_Parent at row col 0; Fields[i>=1] at i+1.
      const absCol = col + 1;

      for (const row of doc.Values) {
        if (row.length <= absCol) continue;
        const fkVal = row[absCol];
        if (fkVal === null || fkVal === undefined) continue; // nullable FK, not set -- always valid
        if (!targetUuids.has(fkVal)) {
          const refUuid = row.length > uuidCol ? row[uuidCol] : "?";
          findings.push({
            code: E.FK_UNRESOLVED, entity: entityName,
            detail: `${entityName}#${refUuid}.${fkField.name} = ${JSON.stringify(fkVal)} does not exist in ${target}`,
          });
        }
      }
    }
  }

  return findings;
}

function _is105Series(version: string): boolean {
  return version === "105" || version === "105a";
}

// ---------------------------------------------------------------------------
// Helper — decode manifest Values into MFDBManifestRecord objects
// ---------------------------------------------------------------------------

export function decodeManifestRecords(manifest: BEJSONDocument): MFDBManifestRecord[] {
  const fieldNames = manifest.Fields.map((f) => f.name);
  const off = (manifest.Format_Version === "105" || manifest.Format_Version === "105a") ? 1 : 0;
  return manifest.Values.map((row) => {
    const obj: Record<string, BEJSONValue> = {};
    for (let i = 0; i < fieldNames.length; i++) {
      obj[fieldNames[i]] = row[i + off];
    }
    return {
      entity_name: obj["entity_name"] as string,
      file_path: obj["file_path"] as string,
      description: (obj["description"] as string | null) ?? null,
      record_count: (obj["record_count"] as number | null) ?? null,
      schema_version: (obj["schema_version"] as string | null) ?? null,
      primary_key: (obj["primary_key"] as string | null) ?? null,
    } as MFDBManifestRecord;
  });
}

export function decodeDatabaseMeta(manifest: BEJSONDocument): MFDBDatabaseMeta {
  return {
    mfdb_version: (manifest["MFDB_Version"] as string) ?? "",
    db_name: (manifest["DB_Name"] as string) ?? "",
    db_description: (manifest["DB_Description"] as string) ?? undefined,
    schema_version: (manifest["Schema_Version"] as string) ?? undefined,
    author: (manifest["Author"] as string) ?? undefined,
    created_at: (manifest["Created_At"] as string) ?? undefined,
    network_role: (manifest["Network_Role"] as "Master" | "Slave" | "Standalone") ?? undefined,
  };
}

// ---------------------------------------------------------------------------
// Level 3 sub-checks
// ---------------------------------------------------------------------------

function _checkRecordCounts(
  manifestDoc: BEJSONDocument,
  records: MFDBManifestRecord[],
  entityDocs: Map<string, unknown>,
  r: ValidationResult
): void {
  const rcIdx = _fmIndex(manifestDoc, "record_count");
  if (rcIdx === -1) return; // field not declared — skip

  for (let i = 0; i < records.length; i++) {
    const record = records[i];
    if (record.record_count === null) continue;

    const entityDoc = entityDocs.get(record.file_path) as BEJSONDocument | undefined;
    if (!entityDoc) continue;

    const actualCount = entityDoc.Values.length;
    if (actualCount !== record.record_count) {
      _emitWarning(r, 0,
        "[L3] record_count mismatch for \"" + record.entity_name + "\": manifest says " +
        record.record_count + ", file has " + actualCount + " rows.",
        "record_count", i);
    }
  }
}

function _checkFKResolution(
  records: MFDBManifestRecord[],
  entityDocs: Map<string, unknown>,
  _strict: boolean,
  r: ValidationResult
): void {
  // Build a map of primary_key field names to entity names
  const pkMap = new Map<string, string>(); // pk_field → entity_name
  for (const rec of records) {
    if (rec.primary_key) {
      pkMap.set(rec.primary_key, rec.entity_name);
    }
  }

  // For each entity, find FK fields (ending in _fk) and try to resolve them
  // Note: _fk naming convention is an optional tooling standardization convention (advisory warning only;
  // actual 105-series Referential Integrity is enforced by checkReferentialIntegrity above).
  for (const rec of records) {
    const entityDoc = entityDocs.get(rec.file_path) as BEJSONDocument | undefined;
    if (!entityDoc) continue;

    for (const field of entityDoc.Fields) {
      if (!field.name.endsWith("_fk")) continue;

      // Derive expected PK field name: strip _fk suffix
      const expectedPK = field.name.slice(0, -3); // e.g. user_id_fk → user_id
      if (!pkMap.has(expectedPK)) {
        const msg = "[L3] FK field \"" + field.name + "\" in entity \"" + rec.entity_name +
          "\" cannot resolve to any manifest primary_key \"" + expectedPK + "\".";
        _emitWarning(r, E.FK_UNRESOLVED, msg, field.name);
      }
    }
  }
}

// ---------------------------------------------------------------------------
// Utility
// ---------------------------------------------------------------------------

/** Resolve `rel` against the directory of `fromFile` (both posix-style, DB-root-relative); returns a normalized path ("../x" if it climbs above the root). */
function _posixResolve(fromFile: string, rel: string): string {
  const base = fromFile.replace(/\\/g, "/").split("/").filter((x) => x !== "" && x !== ".");
  base.pop(); // drop the file name -> its directory
  for (const part of rel.replace(/\\/g, "/").split("/")) {
    if (part === "" || part === ".") continue;
    if (part === "..") { if (base.length && base[base.length - 1] !== "..") base.pop(); else base.push(".."); }
    else base.push(part);
  }
  return base.join("/");
}

function _escapesRoot(relPath: string, startDepth = 0): boolean {
  const norm = relPath.replace(/\\/g, "/");
  // Absolute paths (POSIX root or a Windows drive letter) are outside the MFDB root by definition.
  if (norm.startsWith("/") || /^[A-Za-z]:/.test(norm)) return true;
  const parts = norm.split("/");
  let depth = startDepth;
  for (const part of parts) {
    if (part === "..") {
      depth--;
      if (depth < 0) return true;
    } else if (part !== "." && part !== "") {
      depth++;
    }
  }
  return false;
}

// ---------------------------------------------------------------------------
// MFDB 1.32 chunked-package validation
// ---------------------------------------------------------------------------
// Relocated from lib_bejson_Core_bejson_chunking.ts (2026-07-13). The
// chunking library still owns createMfdb132Package/unchunkMfdb132Package
// (packaging and IO), but calls back into these functions for the actual
// validation — validation logic belongs in the validator family, not the
// chunker. Local, loosely-typed field-map shapes are used here instead of
// importing ChunkedDocument from the chunking library, to avoid a circular
// import (chunking → validator → chunking).

const MFDB_MANIFEST_FILENAME = "105a.mfdb.bejson";

interface MfdbFieldDef {
  name: string;
  type: string;
}

interface MfdbChunkedDoc {
  Format_Version?: string;
  Schema_Name?: string;
  Package_Format?: string;
  MFDB_Version?: string;
  DB_Name?: string;
  Records_Type?: string[];
  Fields?: MfdbFieldDef[];
  Values?: any[][];
  [key: string]: any;
}

export interface MfdbPackageValidationResult {
  valid: boolean;
  errors: string[];
  warnings: string[];
}

export interface MfdbEntityCheck {
  entity_name: string;
  file_path: string;
  found_in_chunk: boolean;
  valid: boolean;
  errors: string[];
}

export interface MfdbInChunkDetection {
  mfdb_detected: boolean;
  valid: boolean;
  db_name: string | null;
  mfdb_version: string | null;
  entities: MfdbEntityCheck[];
  errors: string[];
  warnings: string[];
}

export function isMfdb140Package(doc: MfdbChunkedDoc): boolean {
  return (
    doc.Format_Version === "105a" &&
    doc.Schema_Name === "mfdb140" &&
    doc.Package_Format === "MFDB-Chunked-105a" &&
    !!doc.MFDB_Version &&
    !!doc.DB_Name
  );
}

export function validateMfdb132Package(doc: MfdbChunkedDoc): MfdbPackageValidationResult {
  const errors: string[] = [];
  const warnings: string[] = [];

  if (!isMfdb140Package(doc)) {
    errors.push(
      "Document is not a recognized mfdb140 package (missing/incorrect " +
        "Schema_Name/Package_Format/MFDB_Version/DB_Name)."
    );
    return { valid: false, errors, warnings };
  }

  if (JSON.stringify(doc.Records_Type) !== JSON.stringify(["mfdb140"])) {
    errors.push("Records_Type must be exactly ['mfdb140'] for an mfdb140 package.");
  }

  const fields = doc.Fields || [];
  const fm: Record<string, number> = {};
  fields.forEach((f, i) => (fm[f.name] = i));

  let manifestFound = false;
  for (const row of doc.Values || []) {
    if (row[fm["Relative_Path"]] === MFDB_MANIFEST_FILENAME) {
      manifestFound = true;
      break;
    }
  }

  if (!manifestFound) {
    errors.push(
      `Chunked package does not contain the MFDB manifest (${MFDB_MANIFEST_FILENAME}) — ` +
        "not a complete MFDB package."
    );
  }

  return { valid: errors.length === 0, errors, warnings };
}

function _findRowByRelPath(doc: MfdbChunkedDoc, relPath: string): any[] | null {
  const fields = doc.Fields || [];
  const fm: Record<string, number> = {};
  fields.forEach((f, i) => (fm[f.name] = i));
  const relIdx = fm["Relative_Path"];
  if (relIdx === undefined) return null;
  for (const row of doc.Values || []) {
    if (row[relIdx] === relPath) return row;
  }
  return null;
}

export function detectMfdbInChunk(doc: MfdbChunkedDoc): MfdbInChunkDetection {
  const result: MfdbInChunkDetection = {
    mfdb_detected: false,
    valid: false,
    db_name: null,
    mfdb_version: null,
    entities: [],
    errors: [],
    warnings: [],
  };

  const fields = doc.Fields || [];
  const fm: Record<string, number> = {};
  fields.forEach((f, i) => (fm[f.name] = i));
  const required = ["Relative_Path", "File_Content", "Is_Binary"];
  if (required.some((k) => fm[k] === undefined)) {
    result.errors.push("Chunk document is missing required Chunked-105a fields.");
    return result;
  }

  const manifestRow = _findRowByRelPath(doc, MFDB_MANIFEST_FILENAME);
  if (manifestRow === null) {
    result.errors.push(`No manifest (${MFDB_MANIFEST_FILENAME}) found in chunk — no MFDB present.`);
    return result;
  }

  if (manifestRow[fm["Is_Binary"]]) {
    result.errors.push("Manifest row is flagged Is_Binary — its content was never stored, cannot validate.");
    return result;
  }

  let manifestDoc: any;
  try {
    manifestDoc = JSON.parse(manifestRow[fm["File_Content"]]);
  } catch (e: any) {
    result.errors.push(`Manifest content is not valid JSON: ${e.message}`);
    return result;
  }

  result.mfdb_detected = true;
  result.db_name = manifestDoc.DB_Name ?? null;
  result.mfdb_version = manifestDoc.MFDB_Version ?? null;

  if (manifestDoc.Format_Version !== "105a") {
    result.errors.push("Manifest Format_Version must be '105a'.");
  }
  if (JSON.stringify(manifestDoc.Records_Type) !== JSON.stringify(["mfdb"])) {
    result.errors.push("Manifest Records_Type must be exactly ['mfdb'].");
  }
  if (
    manifestDoc.Network_Role !== undefined &&
    manifestDoc.Network_Role !== null &&
    !(VALID_NETWORK_ROLES as readonly string[]).includes(manifestDoc.Network_Role)
  ) {
    result.errors.push(`Manifest Network_Role must be one of ${JSON.stringify(VALID_NETWORK_ROLES)}.`);
  }

  const manifestFields: MfdbFieldDef[] = manifestDoc.Fields || [];
  const manifestOff = (manifestDoc.Format_Version === "105" || manifestDoc.Format_Version === "105a") ? 1 : 0;
  const manifestFm: Record<string, number> = {};
  manifestFields.forEach((f, i) => (manifestFm[f.name] = i + manifestOff));
  if (manifestFm["entity_name"] === undefined || manifestFm["file_path"] === undefined) {
    result.errors.push("Manifest Fields must include 'entity_name' and 'file_path'.");
    return result;
  }

  const seenEntityNames = new Set<string>();
  const seenFilePaths = new Set<string>();

  for (const entityRow of manifestDoc.Values || []) {
    const entityName = entityRow[manifestFm["entity_name"]];
    const filePath = entityRow[manifestFm["file_path"]];
    const entityResult: MfdbEntityCheck = {
      entity_name: entityName,
      file_path: filePath,
      found_in_chunk: false,
      valid: false,
      errors: [],
    };

    if (!entityName || !filePath) {
      entityResult.errors.push("entity_name/file_path must not be null.");
    }
    if (seenEntityNames.has(entityName)) {
      entityResult.errors.push(`Duplicate entity_name '${entityName}' in manifest.`);
    }
    if (seenFilePaths.has(filePath)) {
      entityResult.errors.push(`Duplicate file_path '${filePath}' in manifest.`);
    }
    seenEntityNames.add(entityName);
    seenFilePaths.add(filePath);

    const entityChunkRow = _findRowByRelPath(doc, filePath);
    if (entityChunkRow === null) {
      entityResult.errors.push(`Entity file '${filePath}' listed in manifest was not found in chunk.`);
      result.entities.push(entityResult);
      continue;
    }

    entityResult.found_in_chunk = true;
    if (entityChunkRow[fm["Is_Binary"]]) {
      entityResult.errors.push("Entity row is flagged Is_Binary — content was never stored, cannot validate.");
      result.entities.push(entityResult);
      continue;
    }

    let entityDoc: any;
    try {
      entityDoc = JSON.parse(entityChunkRow[fm["File_Content"]]);
    } catch (e: any) {
      entityResult.errors.push(`Entity file content is not valid JSON: ${e.message}`);
      result.entities.push(entityResult);
      continue;
    }

    if (entityDoc.Format_Version !== "105" && entityDoc.Format_Version !== "105") {
      entityResult.errors.push("Entity Format_Version must be '105' or '105'.");
    }
    if (JSON.stringify(entityDoc.Records_Type) !== JSON.stringify([entityName])) {
      entityResult.errors.push(`Entity Records_Type must be exactly ['${entityName}'].`);
    }
    if (!("Parent_Hierarchy" in entityDoc)) {
      entityResult.errors.push("Entity is missing mandatory 'Parent_Hierarchy' key.");
    }

    entityResult.valid = entityResult.errors.length === 0;
    result.entities.push(entityResult);
  }

  result.valid = result.errors.length === 0 && result.entities.every((e) => e.valid);
  return result;
}
