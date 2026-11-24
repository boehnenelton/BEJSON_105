/**
 * Test Suite:     test_gaming_core_validator.js
 * Family:         Gaming_Editors (libraries_105)
 * Description:    Unit tests for Gaming_Editors Core Engine and Two-Tier Validator Parity Pair (Node.js).
 *                 Tests dual-export, Base64 conversion, 105a manifest building, normalizer, and barrier validator.
 * Version:        1.1.0
 * Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
 * License:        PolyForm-Noncommercial-1.0.0
 */
"use strict";

const assert = require("assert");
const fs = require("fs");
const path = require("path");
const os = require("os");

const { validate_bejson } = require("../../Core/lib_bejson_Core_bejson_validator");
const {
  gaming_editors_core_get_mime_type,
  gaming_editors_core_bytes_to_data_uri,
  gaming_editors_core_export_asset_dual,
  gaming_editors_core_build_sprites_manifest_105a,
  gaming_editors_core_build_base64_manifest_105a,
  gaming_editors_core_upsert_sprite_record
} = require("../lib_bejson_Gaming_Editors_core");
const {
  gaming_editors_validator_normalize_105a_doc,
  validate_gaming_editors_barrier
} = require("../lib_bejson_Gaming_Editors_validator");

const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "test_gaming_core_js_"));

try {
  console.log("Running JS Gaming_Editors Core & Validator Unit Tests...");

  // Test 1: MIME Type & Data URI
  assert.strictEqual(gaming_editors_core_get_mime_type("hero.png"), "image/png");
  assert.strictEqual(gaming_editors_core_get_mime_type("stage.svg"), "image/svg+xml");
  assert.strictEqual(gaming_editors_core_get_mime_type("anim.gif"), "image/gif");

  const buf = Buffer.from("TEST_IMAGE_PIXELS_12345");
  const uri = gaming_editors_core_bytes_to_data_uri(buf, "image/png");
  assert(uri.startsWith("data:image/png;base64,"));
  assert.strictEqual(uri.split(",")[1], buf.toString("base64"));
  console.log("  [PASS] 01: MIME type and Base64 Data URI conversion");

  // Test 2: Dual Export
  const rawDir = path.join(tmpDir, "raw");
  const b64Dir = path.join(tmpDir, "b64");
  const rawSvg = Buffer.from("<svg>test</svg>");

  const expRes = gaming_editors_core_export_asset_dual(
    rawSvg,
    "icon.svg",
    rawDir,
    b64Dir,
    "spr_icon",
    { category: "ui" }
  );
  assert(fs.existsSync(expRes.raw_file));
  assert(fs.existsSync(expRes.b64_file));
  assert(fs.existsSync(expRes.meta_file));
  assert(expRes.data_uri.startsWith("data:image/svg+xml;base64,"));

  const metaContent = JSON.parse(fs.readFileSync(expRes.meta_file, "utf8"));
  assert.strictEqual(metaContent.slug, "spr_icon");
  assert.strictEqual(metaContent.category, "ui");
  console.log("  [PASS] 02: Dual Export (raw image + .b64.txt + .meta.json)");

  // Test 3: Build Sprites Manifest 105a
  const mockPng = Buffer.from("PNG_MOCK_DATA");
  const sprUri = gaming_editors_core_bytes_to_data_uri(mockPng, "image/png");
  const sprRecords = [
    {
      slug: "spr_player_walk",
      frame_width: 32,
      frame_height: 32,
      total_frames: 16,
      walk_duration_ms: 120,
      attack_duration_ms: 80,
      palette_tint: "#FFFFFF",
      data_uri: sprUri
    }
  ];
  const sprOutPath = path.join(tmpDir, "sprites_manifest.105a.bejson");
  const sprDoc = gaming_editors_core_build_sprites_manifest_105a(sprRecords, sprOutPath);

  const coreRes = validate_bejson(sprDoc);
  assert(coreRes.valid, `Core validation failed: ${coreRes.errors.join("; ")}`);

  const barrierRes = validate_gaming_editors_barrier(sprOutPath, true);
  assert(barrierRes.valid, `Barrier validation failed: ${barrierRes.errors.join("; ")}`);
  console.log("  [PASS] 03: Build Sprites Manifest Format 105a & Barrier Validation");

  // Test 4: Build Base64 Manifest 105a
  const b64Records = [
    {
      slug: "vfx_slash",
      filename: "vfx_slash.png",
      category: "vfx",
      mime_type: "image/png",
      raw_bytes_len: 512,
      b64_len: 684,
      sha256_digest: "abcdef1234567890",
      data_uri: "data:image/png;base64,QUJDRA=="
    }
  ];
  const b64OutPath = path.join(tmpDir, "base64_manifest.105a.bejson");
  const b64Doc = gaming_editors_core_build_base64_manifest_105a(b64Records, b64OutPath);

  const b64CoreRes = validate_bejson(b64Doc);
  assert(b64CoreRes.valid, `Core validation failed: ${b64CoreRes.errors.join("; ")}`);

  const b64BarrierRes = validate_gaming_editors_barrier(b64OutPath, true);
  assert(b64BarrierRes.valid, `Barrier validation failed: ${b64BarrierRes.errors.join("; ")}`);
  console.log("  [PASS] 04: Build Base64 Manifest Format 105a & Barrier Validation");

  // Test 5: Normalize Legacy 105a Document
  const legacyDoc = {
    Format: "BEJSON",
    Format_Version: "105a",
    Format_Creator: "Elton Boehnen",
    Records_Type: ["SpriteAssetManifest"],
    Fields: [
      { name: "spr_uuid", type: "string" },
      { name: "spr_record_type", type: "string" },
      { name: "spr_slug_code", type: "string" },
      { name: "spr_image_source_data_uri", type: "string" }
    ],
    Values: [
      ["legacy-uuid-1", "SpriteAssetManifest", "hero", "data:image/png;base64,QUJD"]
    ]
  };
  const normalized = gaming_editors_validator_normalize_105a_doc(legacyDoc);
  const fieldNames = normalized.Fields.map(f => f.name);
  assert(!fieldNames.includes("spr_uuid"), "spr_uuid should be stripped from Fields");
  for (const f of normalized.Fields) {
    assert(f.field_uuid, `Field ${f.name} missing field_uuid`);
  }
  assert.strictEqual(normalized.Values[0].length, normalized.Fields.length + 1);

  const normCoreRes = validate_bejson(normalized);
  assert(normCoreRes.valid, `Normalized Core validation failed: ${normCoreRes.errors.join("; ")}`);
  console.log("  [PASS] 05: Normalize legacy 105a document");

  // Test 6: Upsert Sprite Record
  const upsertPath = path.join(tmpDir, "sprites.105a.bejson");
  gaming_editors_core_build_sprites_manifest_105a([], upsertPath);

  const ok1 = gaming_editors_core_upsert_sprite_record(upsertPath, {
    spr_slug_code: "spr_arrow",
    spr_frame_width_px: 32,
    spr_frame_height_px: 32,
    spr_image_source_data_uri: "data:image/png;base64,AAAA"
  });
  assert(ok1);

  const ok2 = gaming_editors_core_upsert_sprite_record(upsertPath, {
    spr_slug_code: "spr_arrow",
    spr_frame_width_px: 48,
    spr_frame_height_px: 48,
    spr_image_source_data_uri: "data:image/png;base64,BBBB"
  });
  assert(ok2);

  const loaded = JSON.parse(fs.readFileSync(upsertPath, "utf8"));
  assert.strictEqual(loaded.Values.length, 1);
  assert.strictEqual(loaded.Values[0][4], 48); // width updated

  const upBarrier = validate_gaming_editors_barrier(upsertPath, true);
  assert(upBarrier.valid, `Upserted validation failed: ${upBarrier.errors.join("; ")}`);
  console.log("  [PASS] 06: Upsert sprite record with O(1) field map cache");

  console.log("\nALL 6 JS GAMING_EDITORS CORE & VALIDATOR TESTS PASSED!");
} finally {
  fs.rmSync(tmpDir, { recursive: true, force: true });
}
