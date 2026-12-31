"""
Release_Version: 350
lib_bejson_Modern_Agent_engine_storage_writer_posix.py | Canonical Tier 1 POSIX atomic writer engine | 10108 | 2026-11-29 | Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton | e56e2ad2-b2ed-454f-ba2a-3517ea8bd850
Library:        lib_bejson_Modern_Agent_engine_storage_writer_posix.py
Family:         Modern_Agent
Module Purpose: lib_bejson_Modern_Agent_engine_storage_writer_posix module in Modern_Agent family.
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Date:           2026-12-30
Author:         Elton Boehnen
Format_Creator: Elton Boehnen
RELATIONAL_ID:  6683f229-1d91-4d53-90c1-c7eb09e5e49e
"""
from pathlib import Path
from typing import Any
from Lib_PY.Modern_Agent.primitives import lib_bejson_Modern_Agent_atomic_writer as atomic_writer_module
from Lib_PY.Modern_Agent.spi.lib_bejson_Modern_Agent_interfaces import AtomicWriterInterface, EngineLifecycleMixin

VERSION = 10108


class PosixAtomicWriterEngine(EngineLifecycleMixin, AtomicWriterInterface):
    def __init__(self, **_ignored_options: Any):
        pass

    def replace_content(self, destination_file_path: Path, serialized_document_bytes: bytes) -> None:
        atomic_writer_module.atomic_replace_file_content(destination_file_path, serialized_document_bytes)

    def write_document(self, destination_file_path: Path, document: dict) -> None:
        atomic_writer_module.write_document_atomically(destination_file_path, document)
