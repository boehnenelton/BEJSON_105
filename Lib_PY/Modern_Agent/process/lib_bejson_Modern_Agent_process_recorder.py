"""
Release_Version: 350
lib_bejson_Modern_Agent_process_recorder.py | Records process lifecycle transitions (null recorder and PROCESS-shard recorder) | 10102 | 2026-11-10 | Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton | e56e2ad2-b2ed-454f-ba2a-3517ea8bd850
Single concern: persistence of lifecycle rows. Knows nothing about spawning or signals.
Library:        lib_bejson_Modern_Agent_process_recorder.py
Family:         Modern_Agent
Module Purpose: lib_bejson_Modern_Agent_process_recorder module in Modern_Agent family.
Architecture:   BEJSON Integrity Era (105/105a/105SF + Legacy 104/104a, MFDB 1.40/1.31)
Date:           2026-12-30
Author:         Elton Boehnen
Format_Creator: Elton Boehnen
RELATIONAL_ID:  b8b213e9-713c-45c2-968b-f8ab2a9e77bd
"""
from datetime import datetime, timezone
from typing import Optional

from Lib_PY.Modern_Agent.spi.lib_bejson_Modern_Agent_interfaces import (
    ProcessIdentity, ProcessRecorderInterface, ProcessRequest, SchemaRegistryInterface, ShardStoreInterface,
)

VERSION = 10102
PROCESS_SHARD_ENTITY = "process_shard"
PROCESS_SHARD_KIND = "PROCESS"
COMMAND_LINE_RECORD_LIMIT = 256


class NullProcessRecorder(ProcessRecorderInterface):
    async def record(self, request: ProcessRequest, lifecycle_state: str,
                     process_group_id: int, identity: Optional[ProcessIdentity]) -> None:
        return None


class ShardProcessRecorder(ProcessRecorderInterface):
    def __init__(self, shard_store: Optional[ShardStoreInterface] = None,
                 registry: Optional[SchemaRegistryInterface] = None):
        self.shard_store = shard_store
        self.registry = registry
        if registry is not None:
            self._column_names = [field_entry["name"] for field_entry in registry.fields(PROCESS_SHARD_ENTITY)][:-1]
            self._prefix = registry.entity_prefix(PROCESS_SHARD_ENTITY) + "_"
        else:
            self._column_names = []
            self._prefix = ""

    async def record(self, request: ProcessRequest, lifecycle_state: str,
                     process_group_id: int, identity: Optional[ProcessIdentity]) -> None:
        if not request.session_uuid or self.shard_store is None or not self.registry:
            return
        value_by_suffix = {
            "intent_uuid": request.intent_uuid, "pgid": process_group_id,
            "root_pid": identity.process_id if identity else 0,
            "root_start_ticks": identity.start_ticks if identity else 0,
            "command_line_truncated": request.command_text[:COMMAND_LINE_RECORD_LIMIT],
            "lifecycle_state_enum": lifecycle_state,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        row_values = [value_by_suffix[column_name[len(self._prefix):]] for column_name in self._column_names]
        await self.shard_store.append(request.session_uuid, PROCESS_SHARD_KIND, row_values)
