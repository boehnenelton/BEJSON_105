#!/usr/bin/env python3
"""
Test Suite:     test_gaming_core_validator.py
Family:         Gaming_Editors (libraries_105)
Description:    Unit tests for Gaming_Editors Core Engine and Two-Tier Validator Parity Pair (Python).
                Tests dual-export, Base64 conversion, 105a manifest building, normalizer, and barrier validator.
Version:        1.1.0
Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
License:        PolyForm-Noncommercial-1.0.0
"""

import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

_HERE = os.path.dirname(os.path.abspath(__file__))
_PARENT = os.path.normpath(os.path.join(_HERE, ".."))
_LIB105 = os.path.normpath(os.path.join(_HERE, "..", ".."))

for _fam in ("Core", "Standards", "Taxonomies", "Graphics", "Gaming_Editors"):
    _p = os.path.normpath(os.path.join(_LIB105, _fam))
    if os.path.isdir(_p) and _p not in sys.path:
        sys.path.insert(0, _p)

from lib_bejson_Core_bejson_validator import validate_bejson
from lib_bejson_Gaming_Editors_core import (
    gaming_editors_core_build_base64_manifest_105a,
    gaming_editors_core_build_sprites_manifest_105a,
    gaming_editors_core_bytes_to_data_uri,
    gaming_editors_core_encode_base64,
    gaming_editors_core_export_asset_dual,
    gaming_editors_core_get_mime_type,
    gaming_editors_core_upsert_sprite_record,
    gaming_editors_core_write_validated_doc,
)
from lib_bejson_Gaming_Editors_errors import GamingEditorsValidationError
from lib_bejson_Gaming_Editors_validator import (
    gaming_editors_validator_normalize_105a_doc,
    validate_gaming_editors_barrier,
)


class TestGamingCoreValidatorPY(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp(prefix="test_gaming_core_py_")

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_01_mime_type_and_base64_encoding(self):
        self.assertEqual(gaming_editors_core_get_mime_type("hero.png"), "image/png")
        self.assertEqual(gaming_editors_core_get_mime_type("stage.svg"), "image/svg+xml")
        self.assertEqual(gaming_editors_core_get_mime_type("anim.gif"), "image/gif")

        raw_bytes = b"TEST_IMAGE_PIXELS_12345"
        b64 = gaming_editors_core_encode_base64(raw_bytes)
        uri = gaming_editors_core_bytes_to_data_uri(raw_bytes, "image/png")
        self.assertTrue(uri.startswith("data:image/png;base64,"))
        self.assertEqual(uri.split(",")[1], b64)

    def test_02_export_asset_dual(self):
        raw_dir = os.path.join(self.test_dir, "raw")
        b64_dir = os.path.join(self.test_dir, "b64")
        raw_bytes = b"<svg>test</svg>"

        res = gaming_editors_core_export_asset_dual(
            source_file_or_bytes=raw_bytes,
            file_name="icon.svg",
            raw_images_dir=raw_dir,
            base64_data_dir=b64_dir,
            asset_slug="spr_icon",
            metadata={"category": "ui"}
        )
        self.assertTrue(os.path.isfile(res["raw_file"]))
        self.assertTrue(os.path.isfile(res["b64_file"]))
        self.assertTrue(os.path.isfile(res["meta_file"]))
        self.assertTrue(res["data_uri"].startswith("data:image/svg+xml;base64,"))

        # Check sidecar meta
        with open(res["meta_file"], "r", encoding="utf-8") as f:
            meta = json.load(f)
        self.assertEqual(meta["slug"], "spr_icon")
        self.assertEqual(meta["category"], "ui")

    def test_03_build_sprites_manifest_105a(self):
        raw_bytes = b"PNG_MOCK_DATA"
        uri = gaming_editors_core_bytes_to_data_uri(raw_bytes, "image/png")
        records = [
            {
                "slug": "spr_player_walk",
                "frame_width": 32,
                "frame_height": 32,
                "total_frames": 16,
                "walk_duration_ms": 120,
                "attack_duration_ms": 80,
                "palette_tint": "#FFFFFF",
                "data_uri": uri
            }
        ]
        out_path = os.path.join(self.test_dir, "sprites_manifest.105a.bejson")
        doc = gaming_editors_core_build_sprites_manifest_105a(records, output_path=out_path)

        # Validate through Core validator
        core_res = validate_bejson(doc)
        self.assertTrue(core_res.valid, f"Core errors: {core_res.errors}")

        # Validate through Gaming barrier
        barrier_res = validate_gaming_editors_barrier(out_path, is_file=True)
        self.assertTrue(barrier_res.valid, f"Barrier errors: {barrier_res.errors}")

    def test_04_build_base64_manifest_105a(self):
        records = [
            {
                "slug": "vfx_slash",
                "filename": "vfx_slash.png",
                "category": "vfx",
                "mime_type": "image/png",
                "raw_bytes_len": 512,
                "b64_len": 684,
                "sha256_digest": "abcdef1234567890",
                "data_uri": "data:image/png;base64,QUJDRA=="
            }
        ]
        out_path = os.path.join(self.test_dir, "base64_manifest.105a.bejson")
        doc = gaming_editors_core_build_base64_manifest_105a(records, output_path=out_path)

        core_res = validate_bejson(doc)
        self.assertTrue(core_res.valid, f"Core errors: {core_res.errors}")

        barrier_res = validate_gaming_editors_barrier(out_path, is_file=True)
        self.assertTrue(barrier_res.valid, f"Barrier errors: {barrier_res.errors}")

    def test_05_normalize_legacy_105a_document(self):
        # A legacy doc with spr_uuid declared in Fields and only 12 cells per row
        legacy_doc = {
            "Format": "BEJSON",
            "Format_Version": "105a",
            "Format_Creator": "Elton Boehnen",
            "Records_Type": ["SpriteAssetManifest"],
            "Fields": [
                {"name": "spr_uuid", "type": "string"},
                {"name": "spr_record_type", "type": "string"},
                {"name": "spr_slug_code", "type": "string"},
                {"name": "spr_image_source_data_uri", "type": "string"}
            ],
            "Values": [
                ["legacy-uuid-1", "SpriteAssetManifest", "hero", "data:image/png;base64,QUJD"]
            ]
        }
        normalized = gaming_editors_validator_normalize_105a_doc(legacy_doc)

        # In normalized doc, spr_uuid should be removed from Fields, and field_uuid should be stamped
        field_names = [f["name"] for f in normalized["Fields"]]
        self.assertNotIn("spr_uuid", field_names)
        for f in normalized["Fields"]:
            self.assertIn("field_uuid", f)

        # Row length should be len(Fields) + 1
        self.assertEqual(len(normalized["Values"][0]), len(normalized["Fields"]) + 1)

        core_res = validate_bejson(normalized)
        self.assertTrue(core_res.valid, f"Normalized Core errors: {core_res.errors}")

    def test_06_upsert_sprite_record(self):
        out_path = os.path.join(self.test_dir, "sprites.105a.bejson")
        gaming_editors_core_build_sprites_manifest_105a([], output_path=out_path)

        # Upsert 1
        ok = gaming_editors_core_upsert_sprite_record(out_path, {
            "spr_slug_code": "spr_arrow",
            "spr_frame_width_px": 32,
            "spr_frame_height_px": 32,
            "spr_image_source_data_uri": "data:image/png;base64,AAAA"
        })
        self.assertTrue(ok)

        # Upsert 2 (update existing spr_arrow)
        ok = gaming_editors_core_upsert_sprite_record(out_path, {
            "spr_slug_code": "spr_arrow",
            "spr_frame_width_px": 48,
            "spr_frame_height_px": 48,
            "spr_image_source_data_uri": "data:image/png;base64,BBBB"
        })
        self.assertTrue(ok)

        doc = json.loads(Path(out_path).read_text(encoding="utf-8"))
        self.assertEqual(len(doc["Values"]), 1)
        self.assertEqual(doc["Values"][0][4], 48)  # frame width updated

        res = validate_gaming_editors_barrier(out_path, is_file=True)
        self.assertTrue(res.valid, f"Upserted doc errors: {res.errors}")


if __name__ == "__main__":
    unittest.main()
