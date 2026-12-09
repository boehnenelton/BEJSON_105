// @bejson:mod id=sf_core deps=bejson_core,bejson_errors,bejson_types,sf_validator
/**
 * Library:        lib_bejson_Core_sf_core.ts
 * Family:         Core
 * Description:    Single-File Multi-Entity (BEJSON 104SF / 105SF) relational engine for TypeScript.
 * Format_Scope:   104SF | 105SF
 * Version:        1.2.0
 * Release_Version: 310
 * Date:           2026-12-06
 * Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * Format_Creator: Elton Boehnen
 * RELATIONAL_ID:  31e494d4-f386-4cae-81bf-6330995599d7
 */
import * as crypto from "crypto";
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
} from "./lib_bejson_Core_sf_validator";

export interface SFFieldDef {
  name: string;
  type: "string" | "integer" | "number" | "boolean" | "array" | "object";
  field_uuid?: string;
  fk_target_entity?: string;
  fk_on_delete?: "restrict" | "cascade" | "null";
}

export interface SFDocument {
  Format: "BEJSON";
  Format_Version: "104SF" | "105SF";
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
  format_version: "104SF" | "105SF";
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
  const parts = [doc.Format_Version || ""];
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
      if (is105 && f.field_uuid) {
        ent_by_uuid[f.field_uuid] = col;
        by_uuid[f.field_uuid] = [ent, col];
        if (f.fk_target_entity && f.fk_on_delete) {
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
  opts: { format_version?: "104SF" | "105SF"; field_uuid?: string; fk_target_entity?: string; fk_on_delete?: "restrict" | "cascade" | "null" } = {}
): SFFieldDef {
  const fmt = opts.format_version || "105SF";
  if (!SUPPORTED_SF_VERSIONS.has(fmt)) throw new SFCoreError(`Unsupported SF version '${fmt}'.`, E_INVALID_VERSION);
  if (!name || name.startsWith("_") || (fmt === "105SF" && name === "record_uuid")) {
    throw new SFCoreError(`Invalid or reserved field name '${name}'.`, E_RESERVED_KEY_COLLISION);
  }
  if (!SF_ALLOWED_TYPES.has(fieldType)) throw new SFCoreError(`Unsupported field type '${fieldType}'.`, E_INVALID_FIELDS);
  const spec: SFFieldDef = { name, type: fieldType };
  if (fmt === "104SF") {
    if (opts.field_uuid !== undefined) throw new SFCoreError("104SF fields forbid 'field_uuid'.", E_INVALID_FIELDS);
    if (opts.fk_target_entity !== undefined || opts.fk_on_delete !== undefined) {
      throw new SFCoreError("104SF fields forbid FK metadata.", E_MFDB_FK_INVALID_ON_DELETE);
    }
    return spec;
  }
  if (opts.field_uuid !== undefined && !isValidUuid4(opts.field_uuid)) {
    throw new SFCoreError(`Invalid UUIDv4 field_uuid '${opts.field_uuid}'.`, E_FIELD_INTEGRITY_MISMATCH);
  }
  spec.field_uuid = opts.field_uuid || crypto.randomUUID();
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
  opts: { format_version?: "104SF" | "105SF"; validate?: boolean } = {}
): SFDocument {
  const fmt = opts.format_version || "105SF";
  const entityNames = Object.keys(entities);
  if (entityNames.length < 2) throw new SFCoreError(`${fmt} requires at least 2 entities.`, E_INVALID_RECORDS_TYPE);
  for (const ent of entityNames) {
    if (!SF_ENTITY_NAME_RE.test(ent)) throw new SFCoreError(`Invalid entity '${ent}'.`, E_SF_INVALID_ENTITY_NAME);
  }
  const doc: SFDocument = { Format: "BEJSON", Format_Version: fmt, Format_Creator: "Elton Boehnen", Records_Type: entityNames };
  for (const ent of entityNames) {
    doc[`Fields_${ent}`] = entities[ent].map((f) => ({ ...f }));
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
    recId = opts.record_uuid || crypto.randomUUID();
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
  const tmp = `${target}.${crypto.randomBytes(8).toString("hex")}.tmp`;
  try {
    fs.writeFileSync(tmp, JSON.stringify(sfCoreSerialize(doc), null, 2) + "\n", "utf8");
    fs.renameSync(tmp, target);
  } catch (err) {
    try { if (fs.existsSync(tmp)) fs.unlinkSync(tmp); } catch (_) {}
    throw err;
  }
}
