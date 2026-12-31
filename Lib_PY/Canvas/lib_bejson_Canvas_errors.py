"""
Library:        lib_bejson_Canvas_errors.py
Family:         Canvas
Description:    Unified error registry for Canvas 105 Family (630-649).
                Defines numeric error codes for Canvas Studio configurations,
                frame sequences, spatial bounds, MTV collision overlap, and mfdb140 packaging.
BEJSON:         BEJSON stands for BOEHNEN ELTON JSON. Authoritative definition;
                do not restate or reinterpret this acronym elsewhere.
                (Pronounced Bee-Jay-Son / Bay-nin Elton JSON)
MFDB:           MFDB stands for Multi File Database. Authoritative definition;
                do not restate or reinterpret this acronym elsewhere.
Version:        1.0.0
Date:           2026-11-22
Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
License:        PolyForm-Noncommercial-1.0.0
RELATIONAL_ID:  8c3e1a90-4b72-4d19-9a55-2e6f0c11b3d4
Release_Version: 350

Range claim: 630-649 (open range >= 630 claimed for Canvas family; 650-669 claimed for Canvas_Flow).
Module Purpose: Unified error registry for Canvas 105 Family (630-649).
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Format_Creator: Elton Boehnen
"""

from __future__ import annotations

VERSION = "1.0.0"

# ---------------------------------------------------------------------------
# Canvas Domain Error Codes (630-649)
# ---------------------------------------------------------------------------
E_CANVAS_CORE_VALIDATION_FAILED   = 630  # Core Family validator failed; barrier of entry rejected canvas document
E_CANVAS_INVALID_RECORDS_TYPE     = 631  # Records_Type is not a recognized Canvas record type
E_CANVAS_INVALID_STAGE_DIMENSIONS = 632  # Stage width or height is non-positive or malformed
E_CANVAS_INVALID_OBJECT_BOUNDS    = 633  # Object position (cx, cy) or size falls outside valid stage bounds
E_CANVAS_COLLISION_OVERLAP        = 634  # Unresolved MTV bounding-box overlap between placed objects
E_CANVAS_INVALID_FRAME_SEQUENCE   = 635  # Frame sequence duration, fps, or seek progress invalid
E_CANVAS_TEMPLATE_NOT_FOUND       = 636  # Target HTML stage template file not found in template catalog
E_CANVAS_MFDB140_PACKAGE_INVALID  = 637  # Chunked mfdb140 canvas package failed structural or hash verification
E_CANVAS_OBJECT_NOT_FOUND         = 638  # Referenced canvas object ID or entity does not exist
E_CANVAS_BARRIER_OF_ENTRY_FAILED  = 639  # Compound barrier failure: document failed either Core or Canvas gate
# 640-649 reserved, unassigned.

ERROR_NAMES = {
    630: "E_CANVAS_CORE_VALIDATION_FAILED",
    631: "E_CANVAS_INVALID_RECORDS_TYPE",
    632: "E_CANVAS_INVALID_STAGE_DIMENSIONS",
    633: "E_CANVAS_INVALID_OBJECT_BOUNDS",
    634: "E_CANVAS_COLLISION_OVERLAP",
    635: "E_CANVAS_INVALID_FRAME_SEQUENCE",
    636: "E_CANVAS_TEMPLATE_NOT_FOUND",
    637: "E_CANVAS_MFDB140_PACKAGE_INVALID",
    638: "E_CANVAS_OBJECT_NOT_FOUND",
    639: "E_CANVAS_BARRIER_OF_ENTRY_FAILED",
}


class CanvasValidationError(Exception):
    """Raised when a canvas document fails Canvas validation or Core barrier of entry."""

    def __init__(self, message: str, code: int = E_CANVAS_BARRIER_OF_ENTRY_FAILED):
        error_name = ERROR_NAMES.get(code, f"E_CANVAS_{code}")
        super().__init__(f"[{error_name}] {message}")
        self.code = code
        self.message = message
