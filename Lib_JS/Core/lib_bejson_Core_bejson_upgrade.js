// @bejson:mod id=bejson_upgrade deps=bejson_errors,sf_validator
/**
 * Library:         lib_bejson_Core_bejson_upgrade.js
 * Family:          Core
 * Description:     Atomic BEJSON 104 to 105 and 104db/105db/104SF to 105SF upgrade engine for Node.js.
 * Version:         1.1.0
 * Release_Version: 310
 * Date:            2026-12-06
 * Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * RELATIONAL_ID:   dfeac48d-0f5a-4c25-a423-e8685ca44e7a
 * License:         PolyForm-Noncommercial-1.0.0
 */
"use strict";
const crypto = require("crypto");
const ERRORS = require("./lib_bejson_Core_bejson_errors");
const { validate_sf_document } = require("./lib_bejson_Core_sf_validator");

function bejson_upgrade_104_to_105(doc) {
  if (!doc || typeof doc !== "object") throw new Error(`[${ERRORS.E_INVALID_JSON}] Invalid BEJSON document`);
  const ver = String(doc.Format_Version || "104");
  if (ver === "104SF") return bejson_upgrade_to_105sf(doc);
  if (ver.startsWith("105")) return doc;
  const targetVer = ver === "104a" ? "105a" : ver === "104db" ? "105db" : "105";
  const upgraded = JSON.parse(JSON.stringify(doc));
  upgraded.Format_Version = targetVer;
  upgraded.Fields = (upgraded.Fields || []).map(f => ({
    ...f,
    field_uuid: f.field_uuid || crypto.randomUUID(),
  }));
  if (targetVer === "105db") {
    upgraded.Values = (upgraded.Values || []).map(row => [row[0], crypto.randomUUID(), ...row.slice(1)]);
  } else {
    upgraded.Values = (upgraded.Values || []).map(row => [crypto.randomUUID(), ...row]);
  }
  return upgraded;
}

function bejson_upgrade_to_105sf(doc) {
  if (!doc || typeof doc !== "object") throw new Error(`[${ERRORS.E_INVALID_JSON}] Invalid BEJSON document`);
  const ver = String(doc.Format_Version || "");
  if (ver !== "104db" && ver !== "105db" && ver !== "104SF") {
    throw new Error(`[${ERRORS.E_FORMAT_UNSUPPORTED}] upgrade_to_105sf expects 104db, 105db, or 104SF, got '${ver}'`);
  }
  let out;
  if (ver === "104SF") {
    const srcRes = validate_sf_document(doc);
    if (!srcRes.valid) throw new Error(`[${ERRORS.E_UPGRADE_VALIDATION_FAILED}] Source 104SF invalid`);
    out = { Format: "BEJSON", Format_Version: "105SF", Format_Creator: "Elton Boehnen", Records_Type: [...doc.Records_Type] };
    for (const ent of doc.Records_Type) {
      out[`Fields_${ent}`] = doc[`Fields_${ent}`].map(f => ({ ...f, field_uuid: crypto.randomUUID() }));
      out[`Values_${ent}`] = doc[`Values_${ent}`].map(row => [crypto.randomUUID(), ...row]);
    }
  } else {
    const is105 = ver === "105db";
    const entities = [...(doc.Records_Type || [])];
    const plan = Object.create(null);
    for (const ent of entities) plan[ent] = [];
    const rawFields = doc.Fields || [];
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
    for (const row of (doc.Values || [])) {
      if (!Array.isArray(row) || !row.length) continue;
      const ent = row[0];
      if (!plan[ent]) continue;
      const ru = is105 ? row[1] : crypto.randomUUID();
      out[`Values_${ent}`].push([ru, ...plan[ent].map(([col]) => row[col])]);
    }
  }
  const res = validate_sf_document(out);
  if (!res.valid) {
    throw new Error(`[${ERRORS.E_UPGRADE_VALIDATION_FAILED}] Upgraded 105SF invalid: ${res.errors.map(e => e.message).join("; ")}`);
  }
  return out;
}

module.exports = { bejson_upgrade_104_to_105, bejson_upgrade_to_105sf };
