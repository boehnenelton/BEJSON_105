// @bejson:mod id=legacy_104db_core deps=bejson_core,bejson_errors,bejson_types,legacy_104db_validator
/**
 * Library:        lib_bejson_Core_legacy_104db_core.ts
 * Family:         Core
 * Description:    Isolated Core engine for BEJSON 104db / 105db (prepped for deprecation in favor of 105SF).
 * Format_Scope:   104db | 105db (isolated; deprecation-ready)
 * Version:        1.0.0
 * Release_Version: 310
 * Date:           2026-12-06
 * Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * Format_Creator: Elton Boehnen
 * RELATIONAL_ID:  b18d5f97-2a0c-4e48-9b91-8f5c1e3a7b98
 */
import * as crypto from "crypto";
import { E_FORMAT_UNSUPPORTED, E_UPGRADE_VALIDATION_FAILED } from "./lib_bejson_Core_bejson_errors";
import { legacyDbRowCol, SUPPORTED_LEGACY_DB_VERSIONS, validateLegacyDBDocument } from "./lib_bejson_Core_legacy_104db_validator";
import { SFCoreError, SFDocument, SFFieldDef, sfCoreGetFieldMap } from "./lib_bejson_Core_sf_core";
import { validateSFDocument } from "./lib_bejson_Core_sf_validator";

export function legacyDbCreate104db(
  recordTypes: string[],
  fields: Array<Record<string, unknown>>,
  values: unknown[][] = []
): Record<string, unknown> {
  return {
    Format: "BEJSON",
    Format_Version: "104db",
    Format_Creator: "Elton Boehnen",
    Records_Type: [...recordTypes],
    Fields: [...fields],
    Values: [...values],
  };
}

export function legacyDbUpgradeTo105SF(doc: Record<string, unknown>): SFDocument {
  const ver = String(doc.Format_Version || "");
  if (ver === "104SF") {
    const res = validateSFDocument(doc);
    if (!res.valid) throw new SFCoreError("Invalid 104SF source.", E_UPGRADE_VALIDATION_FAILED);
    const out: SFDocument = {
      Format: "BEJSON",
      Format_Version: "105SF",
      Format_Creator: "Elton Boehnen",
      Records_Type: [...(doc.Records_Type as string[])],
    };
    for (const ent of out.Records_Type) {
      out[`Fields_${ent}`] = (doc[`Fields_${ent}`] as SFFieldDef[]).map((f) => ({ ...f, field_uuid: crypto.randomUUID() }));
      out[`Values_${ent}`] = (doc[`Values_${ent}`] as unknown[][]).map((r) => [crypto.randomUUID(), ...r]);
    }
    sfCoreGetFieldMap(out);
    return out;
  }
  if (!SUPPORTED_LEGACY_DB_VERSIONS.has(ver)) {
    throw new SFCoreError(`Unsupported source '${ver}'.`, E_FORMAT_UNSUPPORTED);
  }
  const res = validateLegacyDBDocument(doc);
  if (!res.valid) throw new SFCoreError(`Invalid ${ver} source.`, E_UPGRADE_VALIDATION_FAILED);
  const is105 = ver === "105db";
  const entities = [...(doc.Records_Type as string[])];
  const plan: Record<string, Array<[number, SFFieldDef]>> = {};
  for (const ent of entities) plan[ent] = [];
  const fields = doc.Fields as Array<Record<string, unknown>>;
  for (let i = 1; i < fields.length; i++) {
    const f = fields[i];
    if (typeof f.Record_Type_Parent === "string" && plan[f.Record_Type_Parent]) {
      const nf: SFFieldDef = {
        name: String(f.name),
        type: f.type as SFFieldDef["type"],
        field_uuid: is105 && typeof f.field_uuid === "string" ? f.field_uuid : crypto.randomUUID(),
      };
      plan[f.Record_Type_Parent].push([legacyDbRowCol(ver, i), nf]);
    }
  }
  const out: SFDocument = { Format: "BEJSON", Format_Version: "105SF", Format_Creator: "Elton Boehnen", Records_Type: entities };
  for (const ent of entities) {
    out[`Fields_${ent}`] = plan[ent].map(([, nf]) => nf);
    out[`Values_${ent}`] = [];
  }
  for (const row of doc.Values as unknown[][]) {
    const ent = String(row[0]);
    const ru = is105 ? String(row[1]) : crypto.randomUUID();
    (out[`Values_${ent}`] as unknown[][]).push([ru, ...plan[ent].map(([col]) => row[col])]);
  }
  sfCoreGetFieldMap(out);
  return out;
}
