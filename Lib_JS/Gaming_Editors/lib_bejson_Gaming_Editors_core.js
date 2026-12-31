/**
 * Library:         lib_bejson_Gaming_Editors_core.js
 * Family:          Gaming_Editors (libraries_105)
 * Description:     Authoritative Gaming_Editors Core Engine for Node.js/JS asset dual-export,
 *                  Base64 Data URI conversion, and validated Format 105a manifest writing.
 * Version:         1.1.0
 * Release_Version: 350
 * Date:            2026-11-24
 * Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * RELATIONAL_ID:   5d96c33b-643c-45a0-9a62-3ad3f3f5699c
 * License:         PolyForm-Noncommercial-1.0.0
 * Module Purpose: Authoritative Gaming_Editors Core Engine for Node.js/JS asset dual-export,
 * Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
 * Format_Creator: Elton Boehnen
 */
"use strict";

const fs = require("fs");
const path = require("path");
const crypto = require("crypto");
const {
  E_GAMING_EDITORS_BARRIER_OF_ENTRY_FAILED,
  GamingEditorsValidationError
} = require("./lib_bejson_Gaming_Editors_errors");
const {
  gaming_editors_validator_normalize_105a_doc,
  validate_gaming_editors_barrier
} = require("./lib_bejson_Gaming_Editors_validator");
const {
  GAMING_SPRITES_MANIFEST_FIELDS,
  GAMING_BASE64_ASSET_MANIFEST_FIELDS
} = require("./lib_bejson_Gaming_Editors_schemas");
const { bejson_core_get_field_map } = require("../Core/lib_bejson_Core_bejson_core");

const MIME_MAP = {
  ".png": "image/png",
  ".svg": "image/svg+xml",
  ".gif": "image/gif",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".webp": "image/webp"
};

function gaming_editors_core_get_mime_type(filePathOrExt) {
  const ext = path.extname(String(filePathOrExt)).toLowerCase();
  return MIME_MAP[ext] || "application/octet-stream";
}

function gaming_editors_core_bytes_to_data_uri(buf, mimeType) {
  return `data:${mimeType};base64,${Buffer.from(buf).toString("base64")}`;
}

function gaming_editors_core_file_to_data_uri(filePath) {
  const resolved = path.resolve(String(filePath));
  const rawBytes = fs.readFileSync(resolved);
  const mimeType = gaming_editors_core_get_mime_type(resolved);
  const dataUri = gaming_editors_core_bytes_to_data_uri(rawBytes, mimeType);
  const sha256 = crypto.createHash("sha256").update(rawBytes).digest("hex");
  return { dataUri, mimeType, rawBytesLen: rawBytes.length, sha256 };
}

function gaming_editors_core_write_validated_doc(targetPath, doc) {
  const normalized = gaming_editors_validator_normalize_105a_doc(doc);
  const verdict = validate_gaming_editors_barrier(normalized, false);
  if (!verdict.valid) {
    const err = verdict.errors && verdict.errors.length ? verdict.errors[0] : "Unknown error";
    throw new GamingEditorsValidationError(
      `Gaming_Editors barrier rejected write to ${targetPath}: ${err}`,
      E_GAMING_EDITORS_BARRIER_OF_ENTRY_FAILED
    );
  }
  const clean = {};
  for (const [k, v] of Object.entries(normalized)) {
    if (!k.startsWith("_")) clean[k] = v;
  }
  const dir = path.dirname(path.resolve(String(targetPath)));
  fs.mkdirSync(dir, { recursive: true });
  const tmp = path.join(dir, `.${path.basename(String(targetPath))}.tmp_${process.pid}`);
  const fd = fs.openSync(tmp, "w");
  try {
    fs.writeFileSync(fd, JSON.stringify(clean, null, 2) + "\n", "utf8");
    fs.fsyncSync(fd);
  } finally {
    fs.closeSync(fd);
  }
  fs.renameSync(tmp, String(targetPath));
  return clean;
}

function gaming_editors_core_export_asset_dual(srcFileOrBytes, filename, rawDir, b64Dir, slug = null, metadata = null) {
  const rawPath = path.resolve(String(rawDir));
  const b64Path = path.resolve(String(b64Dir));
  fs.mkdirSync(rawPath, { recursive: true });
  fs.mkdirSync(b64Path, { recursive: true });

  const targetRaw = path.join(rawPath, filename);
  const rawBytes = Buffer.isBuffer(srcFileOrBytes)
    ? srcFileOrBytes
    : fs.readFileSync(path.resolve(String(srcFileOrBytes)));
  fs.writeFileSync(targetRaw, rawBytes);

  const mimeType = gaming_editors_core_get_mime_type(filename);
  const b64Encoded = rawBytes.toString("base64");
  const dataUri = `data:${mimeType};base64,${b64Encoded}`;
  const sha256Digest = crypto.createHash("sha256").update(rawBytes).digest("hex");

  const targetB64File = path.join(b64Path, `${filename}.b64.txt`);
  fs.writeFileSync(targetB64File, dataUri, "utf8");
  fs.writeFileSync(path.join(b64Path, `${filename}.b64`), b64Encoded, "utf8");

  const assetSlug = slug || path.parse(filename).name;
  const metaPayload = {
    slug: assetSlug,
    filename,
    mime_type: mimeType,
    raw_byte_size: rawBytes.length,
    base64_char_length: b64Encoded.length,
    data_uri_char_length: dataUri.length,
    sha256_digest: sha256Digest,
    raw_relative_path: filename,
    b64_data_file: `${filename}.b64.txt`,
    created_utc: new Date().toISOString(),
    ...(metadata || {})
  };
  const targetMetaFile = path.join(b64Path, `${filename}.meta.json`);
  fs.writeFileSync(targetMetaFile, JSON.stringify(metaPayload, null, 2) + "\n", "utf8");

  return {
    slug: assetSlug,
    filename,
    mime_type: mimeType,
    sha256_digest: sha256Digest,
    raw_file: targetRaw,
    b64_file: targetB64File,
    meta_file: targetMetaFile,
    data_uri: dataUri,
    raw_bytes_len: rawBytes.length,
    b64_len: b64Encoded.length,
    meta: metaPayload
  };
}

function gaming_editors_core_build_sprites_manifest_105a(assetRecords, outputPath = null, parentHierarchy = "../manifest/105a.mfdb.bejson") {
  const nowTs = new Date().toISOString();
  const values = [];
  for (const item of assetRecords) {
    const recUuid = item.spr_uuid || item.record_uuid || crypto.randomUUID();
    values.push([
      recUuid,
      "SpriteAssetManifest",
      String(item.spr_animation_sheet_type || "DIRECTIONAL_4WAY"),
      String(item.slug),
      Number(item.frame_width || 32),
      Number(item.frame_height || 32),
      Number(item.total_frames || 16),
      Number(item.walk_duration_ms || 120),
      Number(item.attack_duration_ms || 80),
      String(item.palette_tint || "#DE2626"),
      String(item.data_uri),
      String(item.created_utc || nowTs)
    ]);
  }

  const doc = {
    Format: "BEJSON",
    Format_Version: "105a",
    Format_Creator: "Elton Boehnen",
    Parent_Hierarchy: parentHierarchy,
    Records_Type: ["SpriteAssetManifest"],
    Fields: GAMING_SPRITES_MANIFEST_FIELDS.map(f => ({ ...f })),
    Values: values
  };

  if (outputPath !== null) {
    return gaming_editors_core_write_validated_doc(outputPath, doc);
  }
  const verdict = validate_gaming_editors_barrier(doc, false);
  if (!verdict.valid) {
    throw new GamingEditorsValidationError(verdict.errors[0], E_GAMING_EDITORS_BARRIER_OF_ENTRY_FAILED);
  }
  return doc;
}

function gaming_editors_core_build_base64_manifest_105a(assetRecords, outputPath = null) {
  const nowTs = new Date().toISOString();
  const values = [];
  for (const item of assetRecords) {
    const recUuid = item.record_uuid || crypto.randomUUID();
    const meta = item.meta || {};
    values.push([
      recUuid,
      String(item.slug || meta.slug || "asset"),
      String(item.filename || meta.filename || "asset.png"),
      String(item.category || meta.category || "sprites"),
      String(item.mime_type || meta.mime_type || "image/png"),
      Number(item.raw_bytes_len || meta.raw_byte_size || 0),
      Number(item.b64_len || meta.base64_char_length || 0),
      String(item.sha256_digest || meta.sha256_digest || ""),
      String(meta.raw_relative_path || item.filename || ""),
      String(meta.b64_data_file || `${item.filename || ""}.b64.txt`),
      String(item.data_uri),
      String(meta.created_utc || nowTs)
    ]);
  }

  const doc = {
    Format: "BEJSON",
    Format_Version: "105a",
    Format_Creator: "Elton Boehnen",
    Records_Type: ["Base64AssetManifest"],
    Fields: GAMING_BASE64_ASSET_MANIFEST_FIELDS.map(f => ({ ...f })),
    Values: values
  };

  if (outputPath !== null) {
    return gaming_editors_core_write_validated_doc(outputPath, doc);
  }
  const verdict = validate_gaming_editors_barrier(doc, false);
  if (!verdict.valid) {
    throw new GamingEditorsValidationError(verdict.errors[0], E_GAMING_EDITORS_BARRIER_OF_ENTRY_FAILED);
  }
  return doc;
}

function gaming_editors_core_upsert_sprite_record(manifestPath, recordDict, backup = true) {
  const resolved = path.resolve(String(manifestPath));
  if (!fs.existsSync(resolved)) return false;

  if (backup) {
    const ts = new Date().toISOString().replace(/[-:T]/g, "").slice(0, 14);
    fs.copyFileSync(resolved, `${resolved}.${ts}.bak`);
  }

  const rawDoc = JSON.parse(fs.readFileSync(resolved, "utf8"));
  const doc = gaming_editors_validator_normalize_105a_doc(rawDoc);
  const fm = bejson_core_get_field_map(doc);
  const slug = String(recordDict.spr_slug_code || "");
  if (!slug || !("spr_slug_code" in fm)) return false;

  const slugIdx = fm.spr_slug_code;
  const values = doc.Values || [];
  let existingIdx = -1;
  for (let i = 0; i < values.length; i++) {
    if (slugIdx < values[i].length && values[i][slugIdx] === slug) {
      existingIdx = i;
      break;
    }
  }

  const rowLen = doc.Fields.length + 1;
  const row = new Array(rowLen).fill(null);
  row[0] = existingIdx !== -1 ? values[existingIdx][0] : crypto.randomUUID();
  const nowIso = new Date().toISOString();

  const defaults = {
    spr_record_type: "SpriteAssetManifest",
    spr_animation_sheet_type: "DIRECTIONAL_4WAY",
    spr_slug_code: slug,
    spr_frame_width_px: 16,
    spr_frame_height_px: 16,
    spr_total_frames_count: 1,
    spr_walk_frame_duration_ms_metric: 100,
    spr_attack_frame_duration_ms_metric: 100,
    spr_palette_tint_hex: "#000000",
    spr_image_source_data_uri: "",
    spr_created_utc_timestamp: nowIso
  };

  for (const [fname, colIdx] of Object.entries(fm)) {
    if (fname === "record_uuid") continue;
    if (fname === "spr_created_utc_timestamp") {
      row[colIdx] = recordDict[fname] || nowIso;
    } else if (fname in recordDict) {
      row[colIdx] = recordDict[fname];
    } else {
      row[colIdx] = defaults[fname] || "";
    }
  }

  if (existingIdx !== -1) {
    values[existingIdx] = row;
  } else {
    values.push(row);
  }

  gaming_editors_core_write_validated_doc(resolved, doc);
  return true;
}

module.exports = {
  MIME_MAP,
  gaming_editors_core_get_mime_type,
  gaming_editors_core_bytes_to_data_uri,
  gaming_editors_core_file_to_data_uri,
  gaming_editors_core_write_validated_doc,
  gaming_editors_core_export_asset_dual,
  gaming_editors_core_build_sprites_manifest_105a,
  gaming_editors_core_build_base64_manifest_105a,
  gaming_editors_core_upsert_sprite_record
};
