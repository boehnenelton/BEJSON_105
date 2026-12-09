// @bejson:mod id=bejson_upgrade deps=bejson_errors,bejson_types,sf_validator
/**
 * Library:         lib_bejson_Core_bejson_upgrade.ts
 * Family:          Core
 * Description:     Atomic BEJSON 104 to 105 and 104db/105db/104SF to 105SF upgrade engine for TypeScript.
 * Version:         1.1.0
 * Release_Version: 310
 * Date:            2026-12-06
 * Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * RELATIONAL_ID:   3ac82981-f9af-491a-8c68-da40eb806b12
 * License:         PolyForm-Noncommercial-1.0.0
 */
import * as crypto from "crypto";
import { E_FORMAT_UNSUPPORTED, E_INVALID_JSON, E_UPGRADE_VALIDATION_FAILED } from "./lib_bejson_Core_bejson_errors";
import { validateSFDocument } from "./lib_bejson_Core_sf_validator";

export function bejson_upgrade_104_to_105(doc: Record<string, any>): Record<string, any> {
  if (!doc || typeof doc !== "object") throw new Error(`[${E_INVALID_JSON}] Invalid BEJSON document`);
  const ver = String(doc.Format_Version || "104");
  if (ver === "104SF") return bejson_upgrade_to_105sf(doc);
  if (ver.startsWith("105")) return doc;
  const targetVer = ver === "104a" ? "105a" : ver === "104db" ? "105db" : "105";
  const upgraded = JSON.parse(JSON.stringify(doc));
  upgraded.Format_Version = targetVer;
  upgraded.Fields = (upgraded.Fields || []).map((f: any) => ({
    ...f,
    field_uuid: f.field_uuid || crypto.randomUUID(),
  }));
  if (targetVer === "105db") {
    upgraded.Values = (upgraded.Values || []).map((row: any[]) => [row[0], crypto.randomUUID(), ...row.slice(1)]);
  } else {
    upgraded.Values = (upgraded.Values || []).map((row: any[]) => [crypto.randomUUID(), ...row]);
  }
  return upgraded;
}

export function bejson_upgrade_to_105sf(doc: Record<string, any>): Record<string, any> {
  if (!doc || typeof doc !== "object") throw new Error(`[${E_INVALID_JSON}] Invalid BEJSON document`);
  const ver = String(doc.Format_Version || "");
  if (ver !== "104db" && ver !== "105db" && ver !== "104SF") {
    throw new Error(`[${E_FORMAT_UNSUPPORTED}] upgrade_to_105sf expects 104db, 105db, or 104SF, got '${ver}'`);
  }
  let out: Record<string, any>;
  if (ver === "104SF") {
    const srcRes = validateSFDocument(doc);
    if (!srcRes.valid) throw new Error(`[${E_UPGRADE_VALIDATION_FAILED}] Source 104SF invalid`);
    out = { Format: "BEJSON", Format_Version: "105SF", Format_Creator: "Elton Boehnen", Records_Type: [...doc.Records_Type] };
    for (const ent of doc.Records_Type as string[]) {
      out[`Fields_${ent}`] = (doc[`Fields_${ent}`] as any[]).map((f) => ({ ...f, field_uuid: crypto.randomUUID() }));
      out[`Values_${ent}`] = (doc[`Values_${ent}`] as any[][]).map((row) => [crypto.randomUUID(), ...row]);
    }
  } else {
    const is105 = ver === "105db";
    const entities = [...(doc.Records_Type || [])] as string[];
    const plan: Record<string, Array<[number, Record<string, any>]>> = Object.create(null);
    for (const ent of entities) plan[ent] = [];
    const rawFields = (doc.Fields || []) as any[];
    for (let i = 0; i < rawFields.length; i++) {
      const f = rawFields[i];
      if (i === 0 && f && f.name === "Record_Type_Parent") continue;
      const owner = f && f.Record_Type_Parent;
      if (!owner || !plan[owner]) continue;
      const nf = { ...f };
      delete nf.Record_Type_Parent;
      if (!is105 || !nf.field_uuid) nf.field_uuid = crypto.randomUUID();
      plan[owner].push([is105 ? i + 1 : i, nf]);
    }
    out = { Format: "BEJSON", Format_Version: "105SF", Format_Creator: "Elton Boehnen", Records_Type: entities };
    for (const ent of entities) {
      out[`Fields_${ent}`] = plan[ent].map(([, nf]) => nf);
      out[`Values_${ent}`] = [];
    }
    for (const row of (doc.Values || []) as any[][]) {
      if (!Array.isArray(row) || !row.length) continue;
      const ent = String(row[0]);
      if (!plan[ent]) continue;
      const ru = is105 ? row[1] : crypto.randomUUID();
      out[`Values_${ent}`].push([ru, ...plan[ent].map(([col]) => row[col])]);
    }
  }
  const res = validateSFDocument(out);
  if (!res.valid) {
    throw new Error(`[${E_UPGRADE_VALIDATION_FAILED}] Upgraded 105SF invalid: ${res.errors.map((e) => e.message).join("; ")}`);
  }
  return out;
}
