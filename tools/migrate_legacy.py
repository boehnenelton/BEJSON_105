#!/usr/bin/env python3
"""
Tool:           migrate_legacy.py
Family:         Core / Legacy Migration Bridge (AUD-04 Remediation)
Description:    Standalone one-way migration utility for converting:
                1. Legacy BEJSON 104db documents -> BEJSON 105SF (stamping UUIDv4
                   field_uuid and col-0 record_uuid, validated via validate_sf_document).
                2. Pre-convergence legacy MFDB entity chunks
                   (BEJSON_CORE_CHUNKING_MFDB_SCHEMA_ENTITY_LEGACY) -> valid MFDB 1.40
                   directory (105a.mfdb.bejson + 105 entity files) and optional mfdb140
                   Chunked-105a archive, validated via validate_mfdb_database(strict_fk=True).
Version:        1.0.0
Release_Version: 320
Date:           2026-12-10
Author:         Elton Boehnen
Format_Creator: Elton Boehnen
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

_REPO_ROOT = Path(__file__).resolve().parent.parent
_PY_CORE = _REPO_ROOT / "Lib_PY" / "Core"
if str(_PY_CORE) not in sys.path:
    sys.path.insert(0, str(_PY_CORE))

import lib_bejson_Core_bejson_chunking as chunking
import lib_bejson_Core_bejson_core as bcore
import lib_bejson_Core_bejson_validator as bval
import lib_bejson_Core_legacy_validator as lval
import lib_bejson_Core_mfdb_core as mcore
import lib_bejson_Core_mfdb_validator as mval


def migrate_104db_to_105sf(
    src: Union[Dict[str, Any], str, Path],
    out_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """
    Convert a legacy BEJSON 104db document into a validated BEJSON 105SF document
    with zero data loss.

    - Validates input via ``validate_legacy_104db``.
    - Splits positional ``Fields``/``Values`` by ``Record_Type_Parent`` into
      isolated ``Fields_<Entity>`` and ``Values_<Entity>`` arrays.
    - Stamps fresh UUIDv4 ``field_uuid`` on every field and col-0 ``record_uuid``
      on every row.
    - Validates output via Official Core ``validate_sf_document`` before returning
      or writing to disk.
    """
    if isinstance(src, (str, Path)):
        doc = json.loads(Path(src).read_text(encoding="utf-8"))
    else:
        doc = src

    v_in = lval.validate_104db(doc)
    is_valid_in = v_in.valid if hasattr(v_in, "valid") else bool(v_in.get("valid"))
    if not is_valid_in:
        errs = v_in.errors if hasattr(v_in, "errors") else v_in.get("errors", [])
        raise ValueError(f"Invalid legacy 104db input: {errs}")

    entities: List[str] = list(doc["Records_Type"])
    src_fields: List[Dict[str, Any]] = list(doc["Fields"])

    # Map each entity -> list of (source_col_index, field_def)
    entity_cols: Dict[str, List[Tuple[int, Dict[str, Any]]]] = {e: [] for e in entities}
    for idx, f in enumerate(src_fields):
        if idx == 0 and f.get("name") == "Record_Type_Parent":
            continue
        rtp = f.get("Record_Type_Parent")
        targets = entities if rtp in (None, "*") else (rtp if isinstance(rtp, list) else [rtp])
        for ent in targets:
            if ent in entity_cols:
                entity_cols[ent].append((idx, f))

    sf_entities: Dict[str, List[Dict[str, Any]]] = {}
    for ent in entities:
        fdefs = []
        for _, f in entity_cols[ent]:
            fdef: Dict[str, Any] = {
                "name": f["name"],
                "type": f["type"],
                "field_uuid": str(uuid.uuid4()),
            }
            fdefs.append(fdef)
        sf_entities[ent] = fdefs

    sf_doc = bcore.sf_core_create_document(sf_entities, format_version="105SF", validate=True)

    for row in doc.get("Values", []):
        if not row:
            continue
        ent = row[0]
        if ent not in entity_cols:
            raise ValueError(f"Unknown Record_Type_Parent '{ent}' in row")
        rec_dict = {f["name"]: (row[col_i] if col_i < len(row) else None) for col_i, f in entity_cols[ent]}
        bcore.sf_core_add_record(sf_doc, ent, rec_dict, record_uuid=str(uuid.uuid4()))

    v_out = bval.validate_sf_document(sf_doc)
    is_valid_out = v_out.valid if hasattr(v_out, "valid") else bool(v_out.get("valid"))
    if not is_valid_out:
        errs = v_out.errors if hasattr(v_out, "errors") else v_out.get("errors", [])
        raise ValueError(f"Migrated 105SF failed validation: {errs}")

    # Strip in-memory cache before returning/saving
    clean = {k: v for k, v in sf_doc.items() if not k.startswith("_")}
    if out_path is not None:
        out_p = Path(out_path)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(clean, indent=2) + "\n", encoding="utf-8")
    return clean


def _upgrade_entity_doc_to_105(doc: Dict[str, Any], parent_rel: str) -> Dict[str, Any]:
    """Upgrade a 104 or 105 entity dict in-place to valid BEJSON 105 with UUIDv4s."""
    fields = []
    for f in doc.get("Fields", []):
        nf = dict(f)
        if not nf.get("field_uuid"):
            nf["field_uuid"] = str(uuid.uuid4())
        fields.append(nf)

    n_fields = len(fields)
    values = []
    for row in doc.get("Values", []):
        if len(row) == n_fields + 1 and isinstance(row[0], str) and len(row[0]) == 36:
            values.append(list(row))
        else:
            values.append([str(uuid.uuid4()), *row])

    return {
        "Format": "BEJSON",
        "Format_Version": "105",
        "Format_Creator": "Elton Boehnen",
        "Parent_Hierarchy": parent_rel,
        "Records_Type": list(doc.get("Records_Type", ["Entity"])),
        "Fields": fields,
        "Values": values,
    }


def rechunk_legacy_mfdb(
    src: Union[Dict[str, Any], str, Path],
    output_dir: Union[str, Path],
    db_name: str = "Migrated_MFDB",
    chunk_out_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """
    Migrate a pre-convergence legacy MFDB entity chunk
    (``BEJSON_CORE_CHUNKING_MFDB_SCHEMA_ENTITY_LEGACY``) into a validated MFDB 1.40
    directory (``105a.mfdb.bejson`` + ``105`` entity files) and optionally repack
    it as a valid ``mfdb140`` Chunked-105a archive.
    """
    if isinstance(src, (str, Path)):
        doc = json.loads(Path(src).read_text(encoding="utf-8"))
    else:
        doc = src

    schema = chunking.bejson_core_chunking_mfdb_detect_schema(doc)
    if schema != chunking.BEJSON_CORE_CHUNKING_MFDB_SCHEMA_ENTITY_LEGACY:
        raise ValueError(
            f"Expected legacy MFDB entity chunk ({chunking.BEJSON_CORE_CHUNKING_MFDB_SCHEMA_ENTITY_LEGACY}), "
            f"got '{schema}'."
        )

    fmap = {f["name"]: i for i, f in enumerate(doc.get("Fields", []))}
    off = 1 if doc.get("Format_Version") in ("105", "105a") else 0

    out_root = Path(output_dir).resolve()
    out_root.mkdir(parents=True, exist_ok=True)
    manifest_path = Path(
        mcore.mfdb_core_create_database(
            str(out_root),
            db_name=db_name,
            entities=[],
            mfdb_version="1.40",
            network_role="Standalone",
        )
    )

    restored_files = 0
    registered_entities = 0
    for row in doc.get("Values", []):
        rel_path = str(row[fmap["file_path"] + off]).lstrip("/\\")
        if ".." in Path(rel_path).parts:
            raise ValueError(f"Unsafe path in legacy chunk: {rel_path}")
        raw_content = row[fmap["content"] + off]
        is_b64 = bool(row[fmap["is_base64"] + off])
        raw_bytes = base64.b64decode(raw_content) if is_b64 else str(raw_content).encode("utf-8")

        # Skip old manifest files — we generate a fresh 1.40 105a.mfdb.bejson
        if rel_path.endswith(".mfdb.bejson"):
            continue

        dest = (out_root / rel_path).resolve()
        if not str(dest).startswith(str(out_root)):
            raise ValueError(f"Path traversal blocked: {rel_path}")
        dest.parent.mkdir(parents=True, exist_ok=True)

        # If it is a BEJSON entity file, upgrade it to BEJSON 105 and register in manifest
        if rel_path.endswith(".bejson"):
            parsed = json.loads(raw_bytes.decode("utf-8"))
            if parsed.get("Format") == "BEJSON" and len(parsed.get("Records_Type", [])) == 1:
                parent_rel = os.path.relpath(manifest_path, dest.parent).replace("\\", "/")
                upgraded = _upgrade_entity_doc_to_105(parsed, parent_rel)
                ent_name = upgraded["Records_Type"][0]
                mcore.mfdb_core_create_entity_file(
                    str(manifest_path),
                    entity_name=ent_name,
                    fields=upgraded["Fields"],
                    description=f"Migrated from legacy MFDB chunk ({rel_path})",
                    file_path_rel=rel_path.replace("\\", "/"),
                    format_version="105",
                )
                dest.write_text(json.dumps(upgraded, indent=2) + "\n", encoding="utf-8")
                registered_entities += 1
                restored_files += 1
                continue

        dest.write_bytes(raw_bytes)
        restored_files += 1

    mcore.mfdb_core_sync_all_counts(str(manifest_path))
    vres = mval.validate_mfdb_database(str(manifest_path), strict_fk=True)
    if not vres.valid:
        raise ValueError(f"Migrated MFDB 1.40 failed validation: {vres.errors}")

    result: Dict[str, Any] = {
        "ok": True,
        "manifest_path": str(manifest_path),
        "restored_files": restored_files,
        "registered_entities": registered_entities,
        "mfdb_valid": True,
    }

    if chunk_out_path is not None:
        chunk_doc = chunking.bejson_core_chunking_create_mfdb140_package(str(out_root), db_name=db_name)
        cpath = Path(chunk_out_path)
        cpath.parent.mkdir(parents=True, exist_ok=True)
        cpath.write_text(json.dumps(chunk_doc, indent=2) + "\n", encoding="utf-8")
        result["chunk_out_path"] = str(cpath)

    return result


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="BEJSON 105 Legacy Migration Bridge CLI (AUD-04)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p1 = sub.add_parser("104db-to-105sf", help="Migrate a legacy 104db file to validated 105SF")
    p1.add_argument("input_file", help="Path to source 104db .bejson file")
    p1.add_argument("output_file", help="Path to output 105SF .bejson file")

    p2 = sub.add_parser("rechunk-legacy-mfdb", help="Migrate a legacy MFDB entity chunk to MFDB 1.40")
    p2.add_argument("input_chunk", help="Path to legacy MFDB entity chunk .bejson")
    p2.add_argument("output_dir", help="Target directory for validated MFDB 1.40 database")
    p2.add_argument("--db-name", default="Migrated_MFDB", help="DB_Name for new 105a.mfdb.bejson")
    p2.add_argument("--chunk-out", default=None, help="Optional output path for repacked mfdb140 chunk")

    args = parser.parse_args(argv)
    if args.cmd == "104db-to-105sf":
        sf = migrate_104db_to_105sf(args.input_file, args.output_file)
        print(f"[OK] Migrated 104db -> 105SF ({len(sf['Records_Type'])} entities) -> {args.output_file}")
        return 0
    if args.cmd == "rechunk-legacy-mfdb":
        res = rechunk_legacy_mfdb(args.input_chunk, args.output_dir, db_name=args.db_name, chunk_out_path=args.chunk_out)
        print(f"[OK] Migrated legacy MFDB chunk -> {res['manifest_path']} ({res['registered_entities']} entities)")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
