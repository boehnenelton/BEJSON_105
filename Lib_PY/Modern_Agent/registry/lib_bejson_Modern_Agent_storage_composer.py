"""
Library:         lib_bejson_modern_agent_storage_composer.py
Family:          Modern_Agent
Description:     Builds the storage stack by resolving every component through the config-gated router
Version:         10104
Release_Version: 301
Date:            2026-11-24
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:   6400e414-82f6-443c-9570-51dbfb84d2ac
License:         PolyForm-Noncommercial-1.0.0
"""
import sys as _sys
from pathlib import Path as _Path
_MA_ROOT = str(_Path(__file__).resolve().parents[1])
if _MA_ROOT not in _sys.path:
    _sys.path.insert(0, _MA_ROOT)
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from registry.lib_bejson_Modern_Agent_component_router import ComponentRouter
from spi.lib_bejson_Modern_Agent_interfaces import (
    AtomicWriterInterface, EntityDocumentsInterface, PathLockInterface, RowDigestInterface,
    SanitizerInterface, SchemaRegistryInterface, ShardStoreInterface,
)

VERSION = 10102
STORAGE_SUBSYSTEM = "storage"


@dataclass
class StorageStack:
    sanitizer: SanitizerInterface
    row_digest: RowDigestInterface
    atomic_writer: AtomicWriterInterface
    path_lock: PathLockInterface
    schema_registry: SchemaRegistryInterface
    entity_documents: EntityDocumentsInterface
    shard_store: ShardStoreInterface


def compose_storage_stack(router: ComponentRouter, database_root_path: Path,
                          registry_path: Optional[Path] = None) -> StorageStack:
    """Every piece is resolved through the router; a disabled gate raises its typed error."""
    resolve = lambda component, interface, **arguments: router.resolve(  # noqa: E731
        STORAGE_SUBSYSTEM, component, interface, **arguments)
    sanitizer = resolve("sanitizer", SanitizerInterface)
    row_digest = resolve("row_digest", RowDigestInterface)
    atomic_writer = resolve("atomic_writer", AtomicWriterInterface)
    path_lock = resolve("path_lock", PathLockInterface)
    registry_arguments = {"registry_path": registry_path} if registry_path else {}
    schema_registry = resolve("schema_registry", SchemaRegistryInterface, **registry_arguments)
    entity_documents = resolve("entity_documents", EntityDocumentsInterface)
    shard_store = resolve(
        "shard_store", ShardStoreInterface,
        registry=schema_registry, database_root_path=database_root_path,
        entity_documents=entity_documents, atomic_writer=atomic_writer, path_lock=path_lock,
        shard_row_cap=int(router.config.get("shard_row_cap", 256)),
    )
    return StorageStack(sanitizer, row_digest, atomic_writer, path_lock,
                        schema_registry, entity_documents, shard_store)
