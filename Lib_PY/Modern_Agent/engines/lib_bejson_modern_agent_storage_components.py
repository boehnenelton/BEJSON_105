"""
Library:         lib_bejson_modern_agent_storage_components.py
Family:          Modern_Agent
Description:     Default implementations of the storage interfaces (selected via config, never imported directly by callers)
Version:         10104
Release_Version: 301
Date:            2026-11-24
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:   357edc4c-2590-4207-ba14-8a945be7a882
License:         PolyForm-Noncommercial-1.0.0
"""
import sys as _sys
from pathlib import Path as _Path
_MA_ROOT = str(_Path(__file__).resolve().parents[1])
if _MA_ROOT not in _sys.path:
    _sys.path.insert(0, _MA_ROOT)
from pathlib import Path
from typing import Any, Sequence

from primitives import lib_bejson_Modern_Agent_atomic_writer as atomic_writer_module
from primitives import lib_bejson_Modern_Agent_entity_documents as entity_documents_module
from primitives import lib_bejson_Modern_Agent_row_digest as row_digest_module
from primitives import lib_bejson_Modern_Agent_sanitizer as sanitizer_module
from primitives.lib_bejson_Modern_Agent_schema_registry import SchemaRegistry
from primitives.lib_bejson_Modern_Agent_shard_writer import ShardWriter
from primitives.lib_bejson_Modern_Agent_path_lock import TwoTierPathLock
from spi.lib_bejson_Modern_Agent_interfaces import (
    AtomicWriterInterface, EntityDocumentsInterface, PathLockInterface, RowDigestInterface,
    SanitizerInterface, SchemaRegistryInterface, ShardStoreInterface,
)

VERSION = 10102


class DefaultSanitizer(SanitizerInterface):
    def sanitize_value(self, raw_value: Any) -> Any:
        return sanitizer_module.sanitize_value(raw_value)

    def sanitize_row(self, row_values: list) -> list:
        return sanitizer_module.sanitize_row(row_values)


class DefaultRowDigest(RowDigestInterface):
    def compute_row_digest(self, record_uuid: str, row_values_excluding_digest: Sequence) -> str:
        return row_digest_module.compute_row_digest(record_uuid, row_values_excluding_digest)


class DefaultAtomicWriter(AtomicWriterInterface):
    def replace_content(self, destination_file_path: Path, serialized_document_bytes: bytes) -> None:
        atomic_writer_module.atomic_replace_file_content(destination_file_path, serialized_document_bytes)

    def write_document(self, destination_file_path: Path, document: dict) -> None:
        atomic_writer_module.write_document_atomically(destination_file_path, document)


class DefaultPathLock(PathLockInterface):
    def lock(self, target_resource_path: Path, timeout_seconds: int = 10):
        return TwoTierPathLock(target_resource_path, timeout_seconds)


class DefaultSchemaRegistry(SchemaRegistry, SchemaRegistryInterface):
    pass


class DefaultEntityDocuments(EntityDocumentsInterface):
    def build_entity_document(self, registry: SchemaRegistryInterface, entity_name: str, **custom_headers) -> dict:
        return entity_documents_module.build_entity_document(registry, entity_name, **custom_headers)

    def append_row(self, document: dict, values_without_uuid_and_digest: list) -> str:
        return entity_documents_module.append_row(document, values_without_uuid_and_digest)

    def refresh_row_digest(self, document: dict, row: list) -> None:
        entity_documents_module.refresh_row_digest(document, row)

    def verify_document(self, document: dict) -> None:
        entity_documents_module.verify_document(document)


class DefaultShardStore(ShardWriter, ShardStoreInterface):
    """ShardWriter with every collaborator injected through interfaces."""
