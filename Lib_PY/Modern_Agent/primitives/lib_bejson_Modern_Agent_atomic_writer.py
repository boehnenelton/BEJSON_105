"""
Release_Version: 350
atomic_file_writer.py | Atomic replace: temp file in same dir, fsync, os.replace, directory fsync, mode preserved | 10102 | 2026-11-10 | Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton | e56e2ad2-b2ed-454f-ba2a-3517ea8bd850
Library:        lib_bejson_Modern_Agent_atomic_writer.py
Family:         Modern_Agent
Module Purpose: lib_bejson_Modern_Agent_atomic_writer module in Modern_Agent family.
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Date:           2026-12-30
Author:         Elton Boehnen
Format_Creator: Elton Boehnen
RELATIONAL_ID:  1ce986cf-6ff2-4f00-840d-ac41147ce9ff
"""
import contextlib
import json
import os
import shutil
import tempfile
from pathlib import Path

from Lib_PY.Modern_Agent.lib_bejson_Modern_Agent_errors import AgentError  # noqa: F401  (re-exported error type for callers)
from Lib_PY.Modern_Agent.primitives.lib_bejson_Modern_Agent_core_bootstrap import BEJSONCoreError, core_serialize
import lib_bejson_Core_bejson_errors as core_errors

VERSION = 10102


def atomic_replace_file_content(destination_file_path: Path, serialized_document_bytes: bytes) -> None:
    destination_file_path = Path(destination_file_path)
    parent_directory_path = destination_file_path.parent
    parent_directory_path.mkdir(parents=True, exist_ok=True)
    file_descriptor, stage_name = tempfile.mkstemp(
        dir=parent_directory_path, prefix=f".{destination_file_path.name}.tmp_"
    )
    stage_file_path = Path(stage_name)
    try:
        with os.fdopen(file_descriptor, "wb") as stage_file:
            stage_file.write(serialized_document_bytes)
            stage_file.flush()
            os.fsync(stage_file.fileno())
        if destination_file_path.exists():
            shutil.copymode(destination_file_path, stage_file_path)
        os.replace(stage_file_path, destination_file_path)
        directory_descriptor = os.open(parent_directory_path, os.O_RDONLY)
        try:
            os.fsync(directory_descriptor)
        finally:
            os.close(directory_descriptor)
    except BaseException as caught_error:
        with contextlib.suppress(FileNotFoundError):
            stage_file_path.unlink()
        if isinstance(caught_error, OSError):
            raise BEJSONCoreError(
                f"E_ATOMIC_WRITE_FAILED: {caught_error}", code=core_errors.E_ATOMIC_WRITE_FAILED
            ) from caught_error
        raise


def serialize_document_bytes(document: dict) -> bytes:
    """Strip runtime keys (field-map cache) and encode as UTF-8 JSON."""
    return json.dumps(core_serialize(document), indent=2, ensure_ascii=False).encode("utf-8")


def write_document_atomically(destination_file_path: Path, document: dict) -> None:
    atomic_replace_file_content(destination_file_path, serialize_document_bytes(document))
