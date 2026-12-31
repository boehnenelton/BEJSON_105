"""
Library:         lib_bejson_Standardized_Entities_errors.py
Family:          Standardized_Entities
Description:     Canonical error-code registry (770-779) for the Standardized_Entities 105 library family.
Version:         1.0.0
Release_Version: 350
Date:            2026-11-24
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:   70adad89-87dd-4972-a60e-1c0322da9f04
License:         PolyForm-Noncommercial-1.0.0
Module Purpose: Canonical error-code registry (770-779) for the Standardized_Entities 105 library family.
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Format_Creator: Elton Boehnen
"""
from __future__ import annotations
from typing import Dict

VERSION = "1.0.0"

E_SE_SCHEMA_INVALID = 770  # Entity failed 15-field STANDARDIZED_ENTITY_FIELDS validation
E_SE_DOMAIN_GRAMMAR_INVALID = 771  # Entity name violates (Domain)_(Category) naming grammar
E_SE_ENUM_INVALID = 772  # value_type or context_mode outside permitted enumeration
E_SE_RECORD_NOT_FOUND = 773  # Target key or record_uuid not found in entity
E_SE_WRITE_FAILED = 774  # Atomic write of Standardized_Entities table failed

ERROR_NAMES: Dict[int, str] = {
    770: "E_SE_SCHEMA_INVALID",
    771: "E_SE_DOMAIN_GRAMMAR_INVALID",
    772: "E_SE_ENUM_INVALID",
    773: "E_SE_RECORD_NOT_FOUND",
    774: "E_SE_WRITE_FAILED",
}
