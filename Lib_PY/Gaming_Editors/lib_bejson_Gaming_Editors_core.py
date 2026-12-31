"""
Library:        lib_bejson_Gaming_Editors_core.py
Family:         Gaming_Editors
Description:    Authoritative Gaming_Editors Core Engine for verifying, converting, dual-exporting
                (raw image + Base64 converted data files), and atomically writing all game assets
                and BEJSON 105a manifests (SpriteAssetManifest, Base64AssetManifest, Combat & Studio docs).
BEJSON:         BEJSON stands for BOEHNEN ELTON JSON. Authoritative definition;
                do not restate or reinterpret this acronym elsewhere.
                (Pronounced Bee-Jay-Son / Bay-nin Elton JSON)
MFDB:           MFDB stands for Multi File Database. Authoritative definition;
                do not restate or reinterpret this acronym elsewhere.
Version:        1.1.0
Release_Version: 350
Date:           2026-11-24
Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
License:        PolyForm-Noncommercial-1.0.0
RELATIONAL_ID:  44d8b44c-dc4e-4853-96e9-d38b5d1c3846
Module Purpose: Authoritative Gaming_Editors Core Engine for verifying, converting, dual-exporting
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Format_Creator: Elton Boehnen
"""

from __future__ import annotations

import base64
from datetime import datetime, timezone
import hashlib
import json
import logging
import os
from pathlib import Path
import re
import shutil
import sys
from typing import Any, Dict, List, Optional, Tuple, Union
import uuid

_HERE = os.path.dirname(os.path.abspath(__file__))
for _fam in ("Core", "Standards", "Taxonomies", "Graphics", "Gaming_Editors"):
    _p = os.path.normpath(os.path.join(_HERE, "..", _fam))
    if os.path.isdir(_p) and _p not in sys.path:
        sys.path.insert(0, _p)

from lib_bejson_Core_bejson_core import (  # noqa: E402
    bejson_core_atomic_write,
    bejson_core_get_field_map,
    bejson_core_load_file,
    bejson_core_serialize,
)
from lib_bejson_Gaming_Editors_errors import (  # noqa: E402
    E_GAMING_EDITORS_BARRIER_OF_ENTRY_FAILED,
    GamingEditorsValidationError,
)
from lib_bejson_Gaming_Editors_schemas import (  # noqa: E402
    GAMING_BASE64_ASSET_MANIFEST_FIELDS,
    GAMING_SPRITES_MANIFEST_FIELDS,
)
from lib_bejson_Gaming_Editors_validator import (  # noqa: E402
    gaming_editors_validator_normalize_105a_doc,
    validate_gaming_editors_barrier,
)

logger = logging.getLogger("lib_bejson_Gaming_Editors_core")
VERSION = "1.1.0"

MIME_MAP: Dict[str, str] = {
    ".png": "image/png",
    ".svg": "image/svg+xml",
    ".gif": "image/gif",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}
SUPPORTED_ASSET_EXTENSIONS = set(MIME_MAP.keys())


def gaming_editors_core_get_mime_type(file_path_or_ext: Union[str, Path]) -> str:
    ext = file_path_or_ext.suffix.lower() if isinstance(file_path_or_ext, Path) else os.path.splitext(str(file_path_or_ext))[1].lower()
    return MIME_MAP.get(ext, "application/octet-stream")


def gaming_editors_core_encode_base64(raw_bytes: bytes) -> str:
    return base64.b64encode(raw_bytes).decode("ascii")


def gaming_editors_core_bytes_to_data_uri(raw_bytes: bytes, mime_type: str) -> str:
    return f"data:{mime_type};base64,{gaming_editors_core_encode_base64(raw_bytes)}"


def gaming_editors_core_file_to_data_uri(file_path: Union[str, Path]) -> Tuple[str, str, int, str]:
    path_obj = Path(file_path).resolve()
    raw_bytes = path_obj.read_bytes()
    mime_type = gaming_editors_core_get_mime_type(path_obj)
    data_uri = gaming_editors_core_bytes_to_data_uri(raw_bytes, mime_type)
    sha256 = hashlib.sha256(raw_bytes).hexdigest()
    return data_uri, mime_type, len(raw_bytes), sha256


def gaming_editors_core_write_validated_doc(target_path: Union[str, Path], doc: Dict[str, Any]) -> Dict[str, Any]:
    """
    Normalizes a doc to strict 105a, validates through validate_gaming_editors_barrier,
    and atomically commits with fsync. Refuses to write invalid documents.
    """
    normalized = gaming_editors_validator_normalize_105a_doc(doc)
    verdict = validate_gaming_editors_barrier(normalized, is_file=False)
    if not verdict.valid:
        err = verdict.errors[0] if verdict.errors else "Unknown barrier failure"
        raise GamingEditorsValidationError(
            f"Gaming_Editors barrier rejected write to {target_path}: {err}",
            E_GAMING_EDITORS_BARRIER_OF_ENTRY_FAILED,
        )
    out_path = Path(target_path).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    clean_doc = {k: v for k, v in normalized.items() if not k.startswith("_")}
    payload = json.dumps(clean_doc, indent=2) + "\n"
    tmp_path = out_path.with_name(f".{out_path.name}.tmp_{os.getpid()}")
    with open(tmp_path, "w", encoding="utf-8") as f:
        f.write(payload)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp_path, out_path)
    return clean_doc


def gaming_editors_core_export_asset_dual(
    source_file_or_bytes: Union[str, Path, bytes],
    file_name: str,
    raw_images_dir: Union[str, Path],
    base64_data_dir: Union[str, Path],
    asset_slug: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Performs dual-export of an asset into separated raw image and Base64 data files:
    1. Writes raw image file to raw_images_dir/<file_name>.
    2. Writes Base64 Data URI file to base64_data_dir/<file_name>.b64.txt.
    3. Writes raw Base64 payload to base64_data_dir/<file_name>.b64.
    4. Writes sidecar metadata to base64_data_dir/<file_name>.meta.json.
    """
    raw_dir = Path(raw_images_dir).resolve()
    b64_dir = Path(base64_data_dir).resolve()
    raw_dir.mkdir(parents=True, exist_ok=True)
    b64_dir.mkdir(parents=True, exist_ok=True)

    if isinstance(source_file_or_bytes, bytes):
        raw_bytes = source_file_or_bytes
    else:
        raw_bytes = Path(source_file_or_bytes).resolve().read_bytes()

    target_raw_file = raw_dir / file_name
    target_raw_file.write_bytes(raw_bytes)

    mime_type = gaming_editors_core_get_mime_type(file_name)
    b64_encoded = gaming_editors_core_encode_base64(raw_bytes)
    data_uri = f"data:{mime_type};base64,{b64_encoded}"
    sha256_digest = hashlib.sha256(raw_bytes).hexdigest()

    target_b64_file = b64_dir / f"{file_name}.b64.txt"
    target_b64_file.write_text(data_uri, encoding="utf-8")

    target_raw_b64_file = b64_dir / f"{file_name}.b64"
    target_raw_b64_file.write_text(b64_encoded, encoding="utf-8")

    slug = asset_slug or Path(file_name).stem
    meta_payload: Dict[str, Any] = {
        "slug": slug,
        "filename": file_name,
        "mime_type": mime_type,
        "raw_byte_size": len(raw_bytes),
        "base64_char_length": len(b64_encoded),
        "data_uri_char_length": len(data_uri),
        "sha256_digest": sha256_digest,
        "raw_relative_path": file_name,
        "b64_data_file": f"{file_name}.b64.txt",
        "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    if metadata:
        meta_payload.update(metadata)

    target_meta_file = b64_dir / f"{file_name}.meta.json"
    target_meta_file.write_text(json.dumps(meta_payload, indent=2) + "\n", encoding="utf-8")

    return {
        "slug": slug,
        "filename": file_name,
        "mime_type": mime_type,
        "sha256_digest": sha256_digest,
        "raw_file": str(target_raw_file),
        "b64_file": str(target_b64_file),
        "meta_file": str(target_meta_file),
        "data_uri": data_uri,
        "raw_bytes_len": len(raw_bytes),
        "b64_len": len(b64_encoded),
        "meta": meta_payload,
    }


def gaming_editors_core_build_sprites_manifest_105a(
    asset_records: List[Dict[str, Any]],
    output_path: Optional[Union[str, Path]] = None,
    parent_hierarchy: str = "../manifest/105a.mfdb.bejson",
) -> Dict[str, Any]:
    """
    Builds a strict Format 105a SpriteAssetManifest document (implicit col-0 record_uuid +
    11 field_uuid-stamped fields), validates it through validate_gaming_editors_barrier,
    and writes it atomically if output_path is supplied.
    """
    now_ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    values: List[List[Any]] = []
    for item in asset_records:
        rec_uuid = str(item.get("spr_uuid") or item.get("record_uuid") or uuid.uuid4())
        if not re.match(r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$", rec_uuid, re.I):
            rec_uuid = str(uuid.uuid4())
        values.append([
            rec_uuid,
            "SpriteAssetManifest",
            str(item.get("spr_animation_sheet_type", "DIRECTIONAL_4WAY")),
            str(item["slug"]),
            int(item.get("frame_width", 32)),
            int(item.get("frame_height", 32)),
            int(item.get("total_frames", 16)),
            int(item.get("walk_duration_ms", 120)),
            int(item.get("attack_duration_ms", 80)),
            str(item.get("palette_tint", "#DE2626")),
            str(item["data_uri"]),
            str(item.get("created_utc", now_ts)),
        ])

    doc: Dict[str, Any] = {
        "Format": "BEJSON",
        "Format_Version": "105a",
        "Format_Creator": "Elton Boehnen",
        "Parent_Hierarchy": parent_hierarchy,
        "Records_Type": ["SpriteAssetManifest"],
        "Fields": [dict(f) for f in GAMING_SPRITES_MANIFEST_FIELDS],
        "Values": values,
    }
    if output_path is not None:
        return gaming_editors_core_write_validated_doc(output_path, doc)
    verdict = validate_gaming_editors_barrier(doc, is_file=False)
    if not verdict.valid:
        raise GamingEditorsValidationError(verdict.errors[0], E_GAMING_EDITORS_BARRIER_OF_ENTRY_FAILED)
    return doc


def gaming_editors_core_build_base64_manifest_105a(
    asset_records: List[Dict[str, Any]],
    output_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """
    Builds a strict Format 105a Base64AssetManifest catalog linking raw image files
    and their Base64 converted data files, validated and written atomically.
    """
    now_ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    values: List[List[Any]] = []
    for item in asset_records:
        rec_uuid = str(item.get("record_uuid") or uuid.uuid4())
        meta = item.get("meta", {})
        values.append([
            rec_uuid,
            str(item.get("slug", meta.get("slug", "asset"))),
            str(item.get("filename", meta.get("filename", "asset.png"))),
            str(item.get("category", meta.get("category", "sprites"))),
            str(item.get("mime_type", meta.get("mime_type", "image/png"))),
            int(item.get("raw_bytes_len", meta.get("raw_byte_size", 0))),
            int(item.get("b64_len", meta.get("base64_char_length", 0))),
            str(item.get("sha256_digest", meta.get("sha256_digest", ""))),
            str(meta.get("raw_relative_path", item.get("filename", ""))),
            str(meta.get("b64_data_file", f"{item.get('filename', '')}.b64.txt")),
            str(item["data_uri"]),
            str(meta.get("created_utc", now_ts)),
        ])

    doc: Dict[str, Any] = {
        "Format": "BEJSON",
        "Format_Version": "105a",
        "Format_Creator": "Elton Boehnen",
        "Records_Type": ["Base64AssetManifest"],
        "Fields": [dict(f) for f in GAMING_BASE64_ASSET_MANIFEST_FIELDS],
        "Values": values,
    }
    if output_path is not None:
        return gaming_editors_core_write_validated_doc(output_path, doc)
    verdict = validate_gaming_editors_barrier(doc, is_file=False)
    if not verdict.valid:
        raise GamingEditorsValidationError(verdict.errors[0], E_GAMING_EDITORS_BARRIER_OF_ENTRY_FAILED)
    return doc


def gaming_editors_core_upsert_sprite_record(
    manifest_path: Union[str, Path],
    record_dict: Dict[str, Any],
    backup: bool = True,
) -> bool:
    """
    Loads a SpriteAssetManifest on disk, normalizes it to strict Format 105a,
    upserts a sprite record by spr_slug_code using O(1) field-map caching,
    validates through validate_gaming_editors_barrier, and writes atomically.
    """
    m_path = Path(manifest_path).resolve()
    if not m_path.is_file():
        return False

    if backup:
        bak = m_path.with_name(f"{m_path.name}.{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}.bak")
        shutil.copy2(m_path, bak)

    raw_doc = json.loads(m_path.read_text(encoding="utf-8"))
    doc = gaming_editors_validator_normalize_105a_doc(raw_doc)
    fm = bejson_core_get_field_map(doc)
    slug = str(record_dict.get("spr_slug_code", ""))
    if not slug or "spr_slug_code" not in fm:
        return False

    slug_idx = fm["spr_slug_code"]
    values = doc.get("Values", [])
    existing_idx = next((i for i, r in enumerate(values) if slug_idx < len(r) and r[slug_idx] == slug), None)

    row_len = len(doc["Fields"]) + 1
    row: List[Any] = [None] * row_len
    row[0] = values[existing_idx][0] if existing_idx is not None else str(uuid.uuid4())
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    defaults: Dict[str, Any] = {
        "spr_record_type": "SpriteAssetManifest",
        "spr_animation_sheet_type": "DIRECTIONAL_4WAY",
        "spr_slug_code": slug,
        "spr_frame_width_px": 16,
        "spr_frame_height_px": 16,
        "spr_total_frames_count": 1,
        "spr_walk_frame_duration_ms_metric": 100,
        "spr_attack_frame_duration_ms_metric": 100,
        "spr_palette_tint_hex": "#000000",
        "spr_image_source_data_uri": "",
        "spr_created_utc_timestamp": now_iso,
    }
    for fname, col_idx in fm.items():
        if fname == "record_uuid":
            continue
        if fname == "spr_created_utc_timestamp":
            row[col_idx] = record_dict.get(fname, now_iso)
        elif fname in record_dict:
            row[col_idx] = record_dict[fname]
        else:
            row[col_idx] = defaults.get(fname, "")

    if existing_idx is not None:
        values[existing_idx] = row
    else:
        values.append(row)

    gaming_editors_core_write_validated_doc(m_path, doc)
    return True
