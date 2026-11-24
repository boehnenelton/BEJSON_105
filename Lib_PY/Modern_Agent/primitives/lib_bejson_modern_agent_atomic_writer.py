"""
Library:         lib_bejson_modern_agent_atomic_writer.py
Family:          Modern_Agent
Description:     Atomic replace: temp file in same dir, fsync, os.replace, directory fsync, mode preserved
Version:         10104
Release_Version: 301
Date:            2026-11-24
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:   7834628a-27b0-4171-8f61-00e40dd8a3cf
License:         PolyForm-Noncommercial-1.0.0
"""
import sys as _sys
from pathlib import Path as _Path
_MA_ROOT = str(_Path(__file__).resolve().parents[1])
if _MA_ROOT not in _sys.path:
    _sys.path.insert(0, _MA_ROOT)
import contextlib
import json
import os
import shutil
import tempfile
from pathlib import Path

from lib_bejson_Modern_Agent_errors import AgentError  # noqa: F401  (re-exported error type for callers)
from primitives.lib_bejson_Modern_Agent_core_bootstrap import BEJSONCoreError, core_atomic_write, core_serialize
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
    """Delegates atomic BEJSON persistence directly to Lib_PY/Core bejson_core_atomic_write."""
    if not core_atomic_write(str(destination_file_path), core_serialize(document)):
        atomic_replace_file_content(destination_file_path, serialize_document_bytes(document))
