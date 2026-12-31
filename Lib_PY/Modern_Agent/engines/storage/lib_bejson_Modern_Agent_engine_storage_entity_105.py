"""
Release_Version: 350
lib_bejson_Modern_Agent_engine_storage_entity_105.py | Canonical Tier 1 BEJSON 105 entity document engine | 10108 | 2026-11-29 | Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton | e56e2ad2-b2ed-454f-ba2a-3517ea8bd850
Library:        lib_bejson_Modern_Agent_engine_storage_entity_105.py
Family:         Modern_Agent
Module Purpose: lib_bejson_Modern_Agent_engine_storage_entity_105 module in Modern_Agent family.
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Date:           2026-12-30
Author:         Elton Boehnen
Format_Creator: Elton Boehnen
RELATIONAL_ID:  555e75f9-5aa4-4ace-b196-1879f8086b15
"""
from typing import Any
from Lib_PY.Modern_Agent.primitives import lib_bejson_Modern_Agent_entity_documents as entity_documents_module
from Lib_PY.Modern_Agent.spi.lib_bejson_Modern_Agent_interfaces import (
    EngineLifecycleMixin, EntityDocumentsInterface, SchemaRegistryInterface,
)

VERSION = 10108


class Bejson105EntityDocumentEngine(EngineLifecycleMixin, EntityDocumentsInterface):
    def __init__(self, **_ignored_options: Any):
        pass

    def build_entity_document(self, registry: SchemaRegistryInterface, entity_name: str, **custom_headers) -> dict:
        return entity_documents_module.build_entity_document(registry, entity_name, **custom_headers)

    def append_row(self, document: dict, values_without_uuid_and_digest: list) -> str:
        return entity_documents_module.append_row(document, values_without_uuid_and_digest)

    def refresh_row_digest(self, document: dict, row: list) -> None:
        entity_documents_module.refresh_row_digest(document, row)

    def verify_document(self, document: dict) -> None:
        entity_documents_module.verify_document(document)
