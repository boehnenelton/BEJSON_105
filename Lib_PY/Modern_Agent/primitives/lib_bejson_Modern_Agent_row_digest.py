"""
Library:         lib_bejson_modern_agent_row_digest.py
Family:          Modern_Agent
Description:     Canonical SHA-256 row digest (agent-layer tamper check; Core neither computes nor validates it)
Version:         10104
Release_Version: 301
Date:            2026-11-24
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:   eaaf3248-7d48-4b5d-be2f-9bfafda5a92e
License:         PolyForm-Noncommercial-1.0.0
"""
import sys as _sys
from pathlib import Path as _Path
_MA_ROOT = str(_Path(__file__).resolve().parents[1])
if _MA_ROOT not in _sys.path:
    _sys.path.insert(0, _MA_ROOT)
import hashlib
import json
from typing import Sequence

from primitives.lib_bejson_Modern_Agent_core_bootstrap import core_get_field_map
from primitives.lib_bejson_Modern_Agent_sanitizer import sanitize_value

VERSION = 10102
DIGEST_FIELD_SUFFIX = "_row_sha256_digest"


def canonical_json(value_sequence: Sequence) -> str:
    return json.dumps(value_sequence, separators=(",", ":"), ensure_ascii=False)


def compute_row_digest(record_uuid: str, row_values_excluding_digest: Sequence) -> str:
    """digest = sha256(canonical_json([record_uuid] + values_without_uuid_and_digest))."""
    payload = [record_uuid] + [sanitize_value(cell_value) for cell_value in row_values_excluding_digest]
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


def digest_field_name(document: dict) -> str:
    """Locate the digest column by name suffix; it must be the last declared field."""
    declared_names = [field_entry["name"] for field_entry in document.get("Fields", [])]
    if not declared_names or not declared_names[-1].endswith(DIGEST_FIELD_SUFFIX):
        raise ValueError("document has no trailing row digest field")
    return declared_names[-1]


def row_values_excluding_digest(document: dict, row: list) -> list:
    """Row cells excluding record_uuid (index 0) and the digest cell, located via the field map."""
    digest_row_index = core_get_field_map(document)[digest_field_name(document)]
    return [cell_value for position, cell_value in enumerate(row) if position not in (0, digest_row_index)]
