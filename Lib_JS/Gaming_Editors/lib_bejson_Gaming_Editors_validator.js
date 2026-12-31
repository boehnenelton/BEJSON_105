/**
 * Library:         lib_bejson_Gaming_Editors_validator.js
 * Family:          Gaming_Editors (libraries_105)
 * Description:     Two-tier barrier of entry validator and Format 105a normalizer for Gaming_Editors in Node.js / JS.
 * Version:         1.1.0
 * Release_Version: 350
 * Date:            2026-11-24
 * Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * RELATIONAL_ID:   da4fbe67-d2b7-4a3a-bbce-38e541617aa3
 * License:         PolyForm-Noncommercial-1.0.0
 * Module Purpose: Two-tier barrier of entry validator and Format 105a normalizer for Gaming_Editors in Node.js / JS.
 * Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
 * Format_Creator: Elton Boehnen
 */
"use strict";

const fs = require("fs");
const path = require("path");
const crypto = require("crypto");
const { validate_bejson } = require("../Core/lib_bejson_Core_bejson_validator");
const { bejson_core_get_field_map } = require("../Core/lib_bejson_Core_bejson_core");
const {
  E_GAMING_EDITORS_CORE_VALIDATION_FAILED,
  E_GAMING_EDITORS_INVALID_RECORDS_TYPE,
  E_GAMING_EDITORS_INVALID_SPRITE_GRID,
  E_GAMING_EDITORS_INVALID_TILEMAP_PALETTE,
  E_GAMING_EDITORS_BARRIER_OF_ENTRY_FAILED,
  ERROR_NAMES,
  GamingEditorsValidationError
} = require("./lib_bejson_Gaming_Editors_errors");

const VALID_GAMING_EDITORS_RECORDS_TYPES = new Set([
  "GamingSpriteStudioConfig",
  "GamingTilemapPaletteConfig",
  "GamingHudStageConfig",
  "GamingAnimTimelineConfig",
  "GraphicCanvasConfig",
  "GraphicFrameRecord",
  "ProjectileImpactDynamics",
  "GamingCombatAnimationState",
  "GamingWeaponCombatRecord",
  "GamingProjectileRecord",
  "SpriteAssetManifest",
  "Base64AssetManifest",
  "TileAssetManifest",
  "AudioAssetManifest"
]);

const ALLOWED_CELL_SIZES = new Set([8, 16, 24, 32, 48, 64, 128]);
const UUID4_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

function gaming_editors_validator_normalize_105a_doc(doc) {
  if (!doc || typeof doc !== "object") return doc;
  const ver = String(doc.Format_Version || "105a");
  if (!ver.startsWith("105")) return doc;

  let rawFields = Array.isArray(doc.Fields) ? doc.Fields.map(f => ({ ...f })) : [];
  const rawValues = Array.isArray(doc.Values) ? doc.Values.map(r => [...r]) : [];

  const hasExplicitCol0 =
    rawFields.length > 0 &&
    (rawFields[0].name === "record_uuid" ||
      (String(rawFields[0].name || "").endsWith("_uuid") &&
        rawValues.every(r => r.length === rawFields.length)));
  if (hasExplicitCol0) rawFields = rawFields.slice(1);

  const cleanFields = rawFields.map(f => {
    const fUuid = UUID4_RE.test(String(f.field_uuid || "")) ? f.field_uuid : crypto.randomUUID();
    const out = { name: String(f.name), type: String(f.type || "string"), field_uuid: fUuid };
    if (f.fk_target_entity) out.fk_target_entity = f.fk_target_entity;
    if (f.fk_on_delete) out.fk_on_delete = f.fk_on_delete;
    return out;
  });

  const expectedLen = cleanFields.length + 1;
  const cleanValues = rawValues.map(row => {
    if (row.length === cleanFields.length) return [crypto.randomUUID(), ...row];
    if (row.length === expectedLen && !UUID4_RE.test(String(row[0] || ""))) {
      row[0] = crypto.randomUUID();
    }
    return row;
  });

  const out = {};
  for (const [k, v] of Object.entries(doc)) {
    if (!k.startsWith("_")) out[k] = v;
  }
  out.Fields = cleanFields;
  out.Values = cleanValues;
  return out;
}

function validate_gaming_editors_barrier(inputData, isFile = false) {
  let doc;
  if (isFile || (typeof inputData === "string" && !inputData.trim().startsWith("{"))) {
    try {
      doc = JSON.parse(fs.readFileSync(String(inputData), "utf8"));
    } catch (e) {
      return { valid: false, errors: [`Failed to read/parse JSON: ${e.message}`], warnings: [] };
    }
  } else {
    doc = inputData;
  }

  const coreRes = validate_bejson(doc);
  const errors = Array.isArray(coreRes.errors) ? [...coreRes.errors] : [];
  const warnings = Array.isArray(coreRes.warnings) ? [...coreRes.warnings] : [];

  if (!coreRes.valid) {
    errors.unshift(`[${ERROR_NAMES[E_GAMING_EDITORS_CORE_VALIDATION_FAILED]}] Core Family barrier rejected document`);
    return { valid: false, errors, warnings };
  }

  const rTypes = doc.Records_Type || [];
  for (const rt of rTypes) {
    if (!VALID_GAMING_EDITORS_RECORDS_TYPES.has(rt)) {
      warnings.push(`[${ERROR_NAMES[E_GAMING_EDITORS_INVALID_RECORDS_TYPE]}] Unregistered Gaming_Editors Records_Type '${rt}'`);
    }
  }

  let fm;
  try {
    fm = bejson_core_get_field_map(doc);
  } catch (e) {
    errors.push(`[${ERROR_NAMES[E_GAMING_EDITORS_BARRIER_OF_ENTRY_FAILED]}] Field map derivation failed: ${e.message}`);
    return { valid: false, errors, warnings };
  }

  const rows = doc.Values || [];
  for (let i = 0; i < rows.length; i++) {
    const row = rows[i];
    if ("cell_size_px" in fm && !ALLOWED_CELL_SIZES.has(row[fm.cell_size_px])) {
      errors.push(`[${ERROR_NAMES[E_GAMING_EDITORS_INVALID_SPRITE_GRID]}] Invalid cell_size_px at row #${i}`);
    }
    if ("tile_size_px" in fm && !ALLOWED_CELL_SIZES.has(row[fm.tile_size_px])) {
      errors.push(`[${ERROR_NAMES[E_GAMING_EDITORS_INVALID_TILEMAP_PALETTE]}] Invalid tile_size_px at row #${i}`);
    }
    if ("spr_frame_width_px" in fm) {
      const val = row[fm.spr_frame_width_px];
      if (typeof val === "number" && (val <= 0 || val > 4096)) {
        errors.push(`[${ERROR_NAMES[E_GAMING_EDITORS_INVALID_SPRITE_GRID]}] Invalid spr_frame_width_px=${val} at row #${i}`);
      }
    }
    if ("spr_frame_height_px" in fm) {
      const val = row[fm.spr_frame_height_px];
      if (typeof val === "number" && (val <= 0 || val > 4096)) {
        errors.push(`[${ERROR_NAMES[E_GAMING_EDITORS_INVALID_SPRITE_GRID]}] Invalid spr_frame_height_px=${val} at row #${i}`);
      }
    }
    for (const col of ["spr_image_source_data_uri", "data_uri"]) {
      if (col in fm && row[fm[col]]) {
        const val = String(row[fm[col]]);
        if (!val.startsWith("data:") || !val.includes(";base64,")) {
          errors.push(`[${ERROR_NAMES[E_GAMING_EDITORS_BARRIER_OF_ENTRY_FAILED]}] Invalid Base64 Data URI at row #${i}`);
        }
      }
    }
  }

  return { valid: errors.length === 0, errors, warnings };
}

module.exports = {
  VALID_GAMING_EDITORS_RECORDS_TYPES,
  ALLOWED_CELL_SIZES,
  gaming_editors_validator_normalize_105a_doc,
  validate_gaming_editors_barrier,
  bejson_gaming_editors_validator_validate_doc: (doc) => {
    const r = validate_gaming_editors_barrier(doc, false);
    return [r.valid, r.errors];
  },
  bejson_gaming_editors_validator_validate_file: (p) => validate_gaming_editors_barrier(p, true).valid
};
