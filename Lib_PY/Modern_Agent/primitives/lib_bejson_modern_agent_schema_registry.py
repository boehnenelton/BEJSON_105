"""
Library:         lib_bejson_modern_agent_schema_registry.py
Family:          Modern_Agent
Description:     Loader for config/schema_registry.104a.bejson (single canonical entity/field registry)
Version:         10104
Release_Version: 301
Date:            2026-11-24
Author:          Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
RELATIONAL_ID:   bd2fb38f-802e-472c-b4cd-c382c2f5418f
License:         PolyForm-Noncommercial-1.0.0
"""
import sys as _sys
from pathlib import Path as _Path
_MA_ROOT = str(_Path(__file__).resolve().parents[1])
if _MA_ROOT not in _sys.path:
    _sys.path.insert(0, _MA_ROOT)
from pathlib import Path
from typing import Dict, List

from lib_bejson_Modern_Agent_errors import E_AGENT_MIGRATION_FAILED, AgentError
from primitives.lib_bejson_Modern_Agent_core_bootstrap import (
    PROJECT_ROOT_PATH, core_get_field_map, core_load_file,
)

VERSION = 10102
DEFAULT_REGISTRY_PATH = PROJECT_ROOT_PATH / "config" / "schema_registry.104a.bejson"


class SchemaRegistry:
    def __init__(self, registry_path: Path = DEFAULT_REGISTRY_PATH):
        document = core_load_file(str(registry_path))
        if document is None:
            raise AgentError(f"schema registry unreadable: {registry_path}", E_AGENT_MIGRATION_FAILED)
        field_map = core_get_field_map(document)
        self.schema_version: str = str(document.get("Schema_Version", ""))
        self._field_rows_by_entity: Dict[str, List[dict]] = {}
        self._entity_kind: Dict[str, str] = {}
        self._entity_prefix: Dict[str, str] = {}
        self._entity_shard_kind: Dict[str, str] = {}
        for row in document["Values"]:
            entity_name = row[field_map["entity_name"]]
            self._entity_kind[entity_name] = row[field_map["entity_kind"]]
            self._entity_prefix[entity_name] = row[field_map["entity_prefix"]]
            self._entity_shard_kind[entity_name] = row[field_map["shard_kind"]]
            self._field_rows_by_entity.setdefault(entity_name, []).append({
                "name": row[field_map["field_name"]],
                "type": row[field_map["field_type"]],
                "fk_target_entity": row[field_map["fk_target_entity"]] or None,
                "fk_on_delete": row[field_map["fk_on_delete"]] or None,
                "write_owner": row[field_map["write_owner"]],
            })

    def entity_names(self) -> List[str]:
        return list(self._field_rows_by_entity)

    def entity_kind(self, entity_name: str) -> str:
        return self._entity_kind[entity_name]

    def entity_prefix(self, entity_name: str) -> str:
        return self._entity_prefix[entity_name]

    def shard_kind(self, entity_name: str) -> str:
        return self._entity_shard_kind[entity_name]

    def entity_for_shard_kind(self, shard_kind: str) -> str:
        for entity_name, declared_kind in self._entity_shard_kind.items():
            if declared_kind == shard_kind:
                return entity_name
        raise KeyError(shard_kind)

    def fields(self, entity_name: str) -> List[dict]:
        return list(self._field_rows_by_entity[entity_name])

    def column(self, entity_name: str, name_suffix: str) -> str:
        """Resolve '<prefix>_<suffix>' and confirm it is declared; no raw field literals in callers."""
        column_name = f"{self._entity_prefix[entity_name]}_{name_suffix}"
        if column_name not in {field_entry["name"] for field_entry in self._field_rows_by_entity[entity_name]}:
            raise KeyError(f"{entity_name} has no column {column_name}")
        return column_name
