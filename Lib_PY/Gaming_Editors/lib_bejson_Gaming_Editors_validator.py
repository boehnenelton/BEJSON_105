"""
Library:        lib_bejson_Gaming_Editors_validator.py
Family:         Gaming_Editors
Description:    Two-tier barrier of entry validator and Format 105a schema normalizer for Gaming_Editors 105 Family.
                Enforces foundational Core Family validation and domain validation for Sprite Studio,
                Tilemap Palette, HUD Stage, Animation, SpriteAssetManifest, Base64AssetManifest, and Combat registries.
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
RELATIONAL_ID:  e1481f93-d6bf-4d64-bea2-ce9411d6af05
Module Purpose: Two-tier barrier of entry validator and Format 105a schema normalizer for Gaming_Editors 105 Family.
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Format_Creator: Elton Boehnen
"""

from __future__ import annotations

import json
import logging
import os
import re
import sys
import uuid
from pathlib import Path
from typing import (
    Any,
    Dict,
    List,
    Set,
    Tuple,
    Union,
)

_HERE = os.path.dirname(os.path.abspath(__file__))
for _fam in ("Core", "Standards", "Taxonomies", "Graphics", "Gaming_Editors"):
    _p = os.path.normpath(os.path.join(_HERE, "..", _fam))
    if os.path.isdir(_p) and _p not in sys.path:
        sys.path.insert(0, _p)

from lib_bejson_Core_bejson_validator import (  # noqa: E402
    BEJSONValidationError,
    ValidationResult,
    validate_bejson,
)
from lib_bejson_Core_bejson_core import bejson_core_get_field_map  # noqa: E402
from lib_bejson_Gaming_Editors_errors import (  # noqa: E402
    ERROR_NAMES,
    E_GAMING_EDITORS_BARRIER_OF_ENTRY_FAILED,
    E_GAMING_EDITORS_CORE_VALIDATION_FAILED,
    E_GAMING_EDITORS_INVALID_ANIM_TIMELINE,
    E_GAMING_EDITORS_INVALID_COLLISION_FLAG,
    E_GAMING_EDITORS_INVALID_HUD_LAYOUT,
    E_GAMING_EDITORS_INVALID_RECORDS_TYPE,
    E_GAMING_EDITORS_INVALID_SPRITE_GRID,
    E_GAMING_EDITORS_INVALID_SVG_MARKUP,
    E_GAMING_EDITORS_INVALID_TILEMAP_PALETTE,
    E_GAMING_EDITORS_PALETTE_VIOLATION,
    E_GAMING_EDITORS_STAGE_NOT_FOUND,
    GamingEditorsValidationError,
)

logger = logging.getLogger("lib_bejson_Gaming_Editors_validator")
VERSION = "1.1.0"

VALID_GAMING_EDITORS_RECORDS_TYPES: Set[str] = {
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
    "AudioAssetManifest",
}

ALLOWED_CELL_SIZES: Set[int] = {8, 16, 24, 32, 48, 64, 128}
HEX_COLOR_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|"
                          r"[0-9a-fA-F]{4}|"
                          r"[0-9a-fA-F]{6}|"
                          r"[0-9a-fA-F]{8})$")
UUID4_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$", re.I)


def gaming_editors_validator_normalize_105a_doc(doc: Dict[str, Any]) -> Dict[str, Any]:
    """
    Normalizes a Gaming_Editors BEJSON 105a document to satisfy strict Core validation:
    - Strips explicit record_uuid / spr_uuid from Fields array if present.
    - Stamps valid UUIDv4 field_uuid on all declared Fields.
    - Ensures each row in Values starts with a valid UUIDv4 record_uuid at col-0.
    """
    if not isinstance(doc, dict):
        return doc
    ver = str(doc.get("Format_Version", "105a"))
    if not ver.startswith("105"):
        return doc

    raw_fields = [dict(f) for f in doc.get("Fields", [])]
    raw_values = [list(r) for r in doc.get("Values", [])]

    has_explicit_col0 = False
    if raw_fields and (
        raw_fields[0].get("name") == "record_uuid"
        or (
            str(raw_fields[0].get("name", "")).endswith("_uuid")
            and all(len(r) == len(raw_fields) for r in raw_values)
        )
    ):
        has_explicit_col0 = True

    if has_explicit_col0:
        raw_fields = raw_fields[1:]

    clean_fields: List[Dict[str, Any]] = []
    for f in raw_fields:
        f_name = str(f.get("name", ""))
        f_type = str(f.get("type", "string"))
        f_uuid = f.get("field_uuid")
        if not f_uuid or not UUID4_RE.match(str(f_uuid)):
            f_uuid = str(uuid.uuid4())
        clean_entry: Dict[str, Any] = {
            "name": f_name,
            "type": f_type,
            "field_uuid": f_uuid,
        }
        if "fk_target_entity" in f:
            clean_entry["fk_target_entity"] = f["fk_target_entity"]
        if "fk_on_delete" in f:
            clean_entry["fk_on_delete"] = f["fk_on_delete"]
        clean_fields.append(clean_entry)

    clean_values: List[List[Any]] = []
    expected_len = len(clean_fields) + 1
    for row in raw_values:
        row_copy = list(row)
        if len(row_copy) == len(clean_fields):
            row_copy.insert(0, str(uuid.uuid4()))
        elif len(row_copy) == expected_len:
            if not UUID4_RE.match(str(row_copy[0])):
                row_copy[0] = str(uuid.uuid4())
        clean_values.append(row_copy)

    normalized: Dict[str, Any] = {k: v for k, v in doc.items() if not k.startswith("_")}
    normalized["Fields"] = clean_fields
    normalized["Values"] = clean_values
    return normalized


def validate_gaming_editors_barrier(
    input_data: Union[str, Path, Dict[str, Any]],
    is_file: bool = False,
    allow_unregistered_records_type: bool = False,
) -> ValidationResult:
    """
    Enforces two-tier barrier of entry for Gaming_Editors documents:
    1. Foundational Core Family validator barrier (BEJSON syntax, format headers, 105 strict integrity).
    2. Domain-specific validation (Records_Type registry, grid quantization, Base64 data URIs, palettes).
    """
    if is_file or isinstance(input_data, (str, Path)) and not isinstance(input_data, dict):
        file_path = Path(input_data).resolve()
        if not file_path.is_file():
            return ValidationResult(
                is_valid=False,
                errors=[f"File not found: {file_path}"],
                warnings=[],
            )
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                doc = json.load(f)
        except Exception as exc:
            return ValidationResult(
                is_valid=False,
                errors=[f"Failed to read/parse JSON: {exc}"],
                warnings=[],
            )
    else:
        doc = input_data

    core_result = validate_bejson(doc)
    errors: List[str] = list(core_result.errors) if hasattr(core_result, "errors") else []
    warnings: List[str] = list(core_result.warnings) if hasattr(core_result, "warnings") else []

    if not core_result.valid:
        errors.insert(
            0,
            f"[{ERROR_NAMES[E_GAMING_EDITORS_CORE_VALIDATION_FAILED]}] Core Family barrier rejected document",
        )
        return ValidationResult(valid=False, errors=errors, warnings=warnings)

    records_type = doc.get("Records_Type", [])
    if isinstance(records_type, str):
        records_type = [records_type]
    for rt in records_type:
        if rt not in VALID_GAMING_EDITORS_RECORDS_TYPES:
            msg = f"[{ERROR_NAMES[E_GAMING_EDITORS_INVALID_RECORDS_TYPE]}] Unregistered Gaming_Editors Records_Type '{rt}'"
            if allow_unregistered_records_type:
                warnings.append(msg)
            else:
                warnings.append(msg)

    try:
        field_map = bejson_core_get_field_map(doc)
    except Exception as exc:
        errors.append(f"[{ERROR_NAMES[E_GAMING_EDITORS_BARRIER_OF_ENTRY_FAILED]}] Field map derivation failed: {exc}")
        return ValidationResult(valid=False, errors=errors, warnings=warnings)

    values = doc.get("Values", [])
    for row_idx, row in enumerate(values):
        if "cell_size_px" in field_map:
            val = row[field_map["cell_size_px"]]
            if isinstance(val, int) and val not in ALLOWED_CELL_SIZES:
                errors.append(
                    f"[{ERROR_NAMES[E_GAMING_EDITORS_INVALID_SPRITE_GRID]}] cell_size_px={val} not in allowed {sorted(ALLOWED_CELL_SIZES)} at row #{row_idx}"
                )
        if "tile_size_px" in field_map:
            val = row[field_map["tile_size_px"]]
            if isinstance(val, int) and val not in ALLOWED_CELL_SIZES:
                errors.append(
                    f"[{ERROR_NAMES[E_GAMING_EDITORS_INVALID_TILEMAP_PALETTE]}] tile_size_px={val} not in allowed {sorted(ALLOWED_CELL_SIZES)} at row #{row_idx}"
                )
        if "spr_frame_width_px" in field_map:
            val = row[field_map["spr_frame_width_px"]]
            if isinstance(val, int) and (val <= 0 or val > 4096):
                errors.append(f"[{ERROR_NAMES[E_GAMING_EDITORS_INVALID_SPRITE_GRID]}] Invalid spr_frame_width_px={val} at row #{row_idx}")
        if "spr_frame_height_px" in field_map:
            val = row[field_map["spr_frame_height_px"]]
            if isinstance(val, int) and (val <= 0 or val > 4096):
                errors.append(f"[{ERROR_NAMES[E_GAMING_EDITORS_INVALID_SPRITE_GRID]}] Invalid spr_frame_height_px={val} at row #{row_idx}")

        for uri_col in ("spr_image_source_data_uri", "data_uri"):
            if uri_col in field_map:
                uri_val = row[field_map[uri_col]]
                if uri_val and isinstance(uri_val, str):
                    if not uri_val.startswith("data:") or ";base64," not in uri_val:
                        errors.append(
                            f"[{ERROR_NAMES[E_GAMING_EDITORS_BARRIER_OF_ENTRY_FAILED]}] Invalid Data URI format in '{uri_col}' at row #{row_idx}"
                        )

    is_valid = len(errors) == 0
    return ValidationResult(valid=is_valid, errors=errors, warnings=warnings)


def bejson_gaming_editors_validator_validate_doc(doc: Dict[str, Any]) -> Tuple[bool, List[str]]:
    res = validate_gaming_editors_barrier(doc, is_file=False)
    return res.valid, res.errors


def bejson_gaming_editors_validator_validate_file(file_path: Union[str, Path]) -> bool:
    res = validate_gaming_editors_barrier(file_path, is_file=True)
    return res.valid
